---
name: coderunner-hardcode-audit
description: "Audit CodeRunner quiz submissions for test-case hardcoding (lookup-table answers that only implement the visible test cases). Static AST scan + dynamic re-run vs hidden tests, then build a per-student zero-mark change list. Use when the user asks whether students are engineering answers to test cases, hardcoding inputs/outputs, or passing visible but failing hidden tests."
---

# CodeRunner hardcode (answer-engineering) audit

Detects students whose submitted function body is a lookup table of *visible* test inputs → *visible* test outputs instead of a real algorithm. Two stages: static AST scan, then dynamic re-run of their code against the **hidden** tests. The grader usually catches lookups at 2/3 (hidden test fails), so recorded scores look fine — only code inspection exposes the pattern.

## When to use
- "Check if students are engineering for the test cases" / "hardcoding answers" / "writing conditionally to just return the answer for the test-case inputs".
- Post-exam integrity pass where CodeRunner questions carry the marks.
- Distinct from: `quiz-ai-misuse-audit` (step-timing/behaviour signals, curation-locked) and `moodle_quiz_audit` (fast attempts / IPs / SEB). This skill is **code-inspection** based.

## Pipeline
1. **Deployed question data** — slot → qid → tests (display SHOW/HIDE, mark, testcode, expected). Reuse `moodle-quiz-question-review`'s extract_quiz.php.
   Pitfall: a question re-saved before the exam gets a NEW qid — the majority qid per slot is the deployed one; a staff pre-exam test run may hold the old qid. Exclude non-students (teacher/LTI/test accounts, instructor test runs).
2. **Pull all submitted code** (PHP + raw mysqli; the $DB wrapper is flaky for these pulls) — linkage and snippets in `references/records-and-comments.md`. Code lives in `question_attempts.responsesummary`.
3. **Static scan + classify** — `templates/hc_detect.py` (run with the venv python3). Extracts per-qid visible inputs (call args) and outputs (expected/assert RHS); flags If nodes whose condition references a SPECIFIC visible input (generic 0/1 excluded) and whose body returns a visible output, plus Dict literals whose values are visible outputs. Classifies PURE (body entirely literal-return branches, no loops/arithmetic) vs HYBRID vs real.
4. **Dynamic verification** — `templates/hc_run.py` re-runs each candidate's code + each test in a subprocess with CodeRunner grader semantics (per-line rstrip, trailing blank lines stripped, empty expected ⇒ rc==0 && no stderr). Expect PURE lookups to fail the hidden test (typically 2/3) — that's the confirmation the code only implements visible cases.
5. **Change list, then WAIT** — recorded marks = last non-NULL `fraction` in `question_attempt_steps` per questionattemptid × `quiz_slots.maxmark`. Per student × question: now → 0, new exam total; save JSON; present the list; **wait for explicit confirmation before any write** (list-then-confirm is a standing rule). Zeroing mechanics + comment text in `references/records-and-comments.md`.

## Pitfalls
- **Naive "code contains a visible literal" scan flags nearly everyone** (501/198 in one exam) — boundary checks legitimately use visible literals, and formula questions (e.g. parking fee `if hours==0: return 0; elif hours<=2: return 10; else: return 10+4*(h-2)`) are correct implementations. Require the specific-input→specific-output pairing, then judge by function-body shape.
- **Recorded grade is authoritative**; re-running responsesummary can differ from what was graded (preloads/rendering).
- Schema traps (this build): steps grade column is `fraction` (NOT rawfraction); `quiz_slots` keyed by `quizid` (not `quiz`, not `cmid`); `mdl_question_coderunner_testcase` does not exist (it's `mdl_question_coderunner_tests`); `question_attempts` has NO userid; `$DB->get_records(..., order, limitfields)` can fail opaquely — use raw mysqli and check `$db->error` on every query.
- **Evidence framing**: state "the code only implements the visible cases" + show the per-test pass/fail; do not assert authorship (could be AI-generated lookups). User decides zeroing + comment.

## Support files
- `templates/hc_detect.py` — static AST detector + PURE/HYBRID classifier (parameterized: --code/--data/--extra-questions/--out)
- `templates/hc_run.py` — dynamic re-run harness with CodeRunner grader semantics
- `references/records-and-comments.md` — DB linkage, recorded-marks extraction, schema traps, classification criteria, zeroing notes, comment text
