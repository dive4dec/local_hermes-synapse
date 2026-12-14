---
name: moodle-attempt-report-pdf
description: "Generate a per-ATTEMPT grade-report PDF for a Moodle quiz: per-question scores + exactly how each mark was lost (per-test pass/fail by re-running the student's submitted code), student code + author's solution. Instructor deliverable; extends the hub moodle-pdf-generation pipeline with attempt-forensics."
---

# Moodle Attempt Report PDF (per-question grades + mark-deduction detail)

Instructor deliverable for **one quiz attempt**: header (student, attempt times, total),
per-question summary table, then per question: stem (LaTeX→Unicode), a **Grade
breakdown** (per-test pass/fail + why the mark was lost), the student's submitted
code, and the author's solution. Banner: "INSTRUCTOR COPY — ATTEMPT, GRADE
BREAKDOWN + AUTHOR SOLUTIONS". Use when the user asks for a PDF of a student's
attempt, "how did they lose marks / where were marks deducted", or an attempt
"including the author's solution".

**Relationship to the hub skill:** the base HTML→dompdf pipeline, `format_text()`
Markdown handling, and the LaTeX→Unicode converter live in the hub-installed
`moodle-pdf-generation` skill (hub → NOT editable). Read it first; this skill adds
the attempt-forensics layer on top. The full working generator is
`references/attempt-report-template.md`; the test re-runner is
`scripts/cr_runtests.py`.

## Parameters

`$quizid` + `$attemptid` (that's all). Derive the rest:
- `$usageid = $att->uniqueid` — questionusageid == **`uniqueid`, NOT quiz_attempts.id** (they differ in this build; using `id` hits a ghost usage).
- `$uid = $att->userid`; name from `mdl_user` (firstname/lastname — no fullname).
- Max grade = `mdl_quiz.grade` (NO `maxgrade` on quiz_attempts); per-question max = `question_attempts.maxmark`.

## Data sources (this stripped build)

| what | where |
|---|---|
| attempt meta (timestart/timefinish/sumgrades) | `mdl_quiz_attempts` |
| per-question state + fraction | LAST row of `mdl_question_attempt_steps` for the questionattemptid (`ORDER BY sequencenumber DESC`) — `state` + `fraction` |
| student's submitted code (CodeRunner) | `mdl_question_attempts.responsesummary` (`rightanswer` is the MODEL, not the student) |
| author's solution | `mdl_question_coderunner_options.answer` |
| test cases | `mdl_question_coderunner_tests` in `id` order: `testcode, stdin, expected, mark` |
| per-test pass/fail | **NOT PERSISTED** (no `data` column on steps, no per-test table) — re-run via `scripts/cr_runtests.py` |

## Critical pitfalls (each cost a full re-run of the delivered PDF)

1. **`$last[0]` → silent all-zero report.** `get_records_sql("SELECT state, fraction …")`
   keys the result by the FIRST column (`state`), so `$last[0]` is null and every
   fraction reads 0.0 — PDF said 0/20, real score 3/20, exit 0, code blocks rendered
   fine so it was invisible. Use `$row = end($last)`. (Same class as the
   `moodle-php-cli-pitfalls` §3 first-column-keying pitfall, worst expression yet.)
2. **VERIFY before rendering:** `if (abs($got - (float)$att->sumgrades) > 0.001) abort`.
   Sum of per-question `fraction * maxmark` must equal `sumgrades`. This check is what
   catches pitfall 1.
3. **No field lists** on `get_record('question_attempts', ['id'=>N])` — 3-arg with a
   field list dies bare in this build. Full row, then read `responsesummary`.
4. **Slot 1 is usually a 0-mark "Information" slot** — skip it (`maxmark == 0`), and
   number questions from 1 over the scored set.
5. **Per-test detail = re-run, not DB.** Append each test's `testcode` after
   `responsesummary`, run under the venv python (`/var/www/moodledata/.hermes/venv/bin/python`
   — no system python3). 25 s timeout per test; the reason strings (`SyntaxError: …`,
   `got '30', expected '20'`, `timeout`) go straight into the "why the mark was lost"
   column. The RE-RUN explains; the DB fraction still determines the SCORE.
6. **States:** `gradedright` / `gradedpartial` / `notright` / `gaveup`. `gaveup` with
   empty `responsesummary` → "no code submitted — full marks lost with no tests run"
   (do NOT re-run).
7. **Verify the PDF without poppler** (pdftoppm/pdftotext/gs absent):
   `venv/bin/pip install pypdf`, then `PdfReader(path).pages[i].extract_text()` —
   check the totals line and one code block per page.
8. dompdf config: `isRemoteEnabled=false, isHtml5ParserEnabled=true,
   defaultFont='DejaVu Sans' (LaTeX Unicode glyphs), dpi=96, defaultMediaType='print'`;
   A4. Output to `/var/www/moodledata/.hermes/cron/output/<name>_<quiz>_attempt.pdf`,
   deliver via `MEDIA:`.

## Workflow

1. Read hub skill `moodle-pdf-generation` (format_text + LaTeX→Unicode + dompdf pipeline).
2. Pull attempt → `uniqueid` → per-slot `question_attempts` rows → last step per row.
3. Build per-question blocks: stem (`fmt()`), breakdown, student code, model answer.
   Re-run tests via `scripts/cr_runtests.py` only where code was submitted.
4. sumgrades check → render → pypdf verify → deliver.
5. If the attempt belongs to a real student (not a test account), keep the header
   factual (name, times, scores) — no judgement words; deduction reasons are
   mechanically generated test failures, which is exactly the neutral tone wanted.
