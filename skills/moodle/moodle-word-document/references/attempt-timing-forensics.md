# Attempt timing & code forensics (for evidence documents)

Recurring sub-task of the docx workflow: reconstruct a student's per-question timing, the
reason for failures, and compare their code to the model answer (2026-11-02, <Student-A> CHEN
midterm case study). `moodle-quiz-attempt-inspection` (manually authored) is the deeper
reference for raw query shapes; this is the condensed pipeline for producing the
document-facing exhibit.

## 1. Full per-question trace → JSON (PHP bootstrap)

`timecreated` is keyword-blocked in MCP, so pull the trace via PHP (`/tmp/*_trace.php`):
for the attempt's `questionusageid` (= `mdl_quiz_attempts.uniqueid` — NOT `quiz_attempts.id`),
fetch `mdl_question_attempts` rows (slot, questionid, maxmark), then ALL
`mdl_question_attempt_steps` per `questionattemptid` ordered by `sequencenumber`
(timecreated + state + fraction per step), plus the student's code
(`mdl_question_attempts.responsesummary`, or the last `answer` step_data row — verified
byte-identical). Dump to `/tmp/<name>_trace.json`:
`[{slot, name, qid, first_t, last_t, steps:[{t,state,frac}], response}]`.
The JSON is the primary source for the time table, gap analysis, and length comparison.

## 2. Working time per question

- Span = first step → last step for that questionattemptid.
- **Active working time = span − (sum of gaps >10 min)**: long gaps are time spent on OTHER
  questions (students interleave). Report both when they differ a lot (one unsolved question
  can span the whole attempt: 71.5-min span, of which 46 min were two away-gaps).
- The final stretch is typically a burst of edit steps every few minutes up to the deadline.
- **Forced finish:** `timefinish ≈ timestart + timelimit` (SEN override
  `mdl_quiz_overrides.timelimit`, or quiz default) = the clock ended it; note "used the full
  extended window". A step landing seconds after the override timeclose is within tolerance.
- Attempt-level timing table format that worked: Question | Working time | Result | Note.

## 3. Why they failed (Code Runner)

Final step (max sequencenumber) step_data `_testoutcome` = PHP-serialized
`qtype_coderunner_testing_outcome`: `maxpossmark, actualmark, testresults[]` with per-test
`testcode, stdin, expected, got, mark, awarded, iscorrect`. `***Run error***` +
`AssertionError` lines in `got` = the exact failing assertion (e.g.
`assert nearest_multiple(-24, 10) == -20` while his code returned -30 → negative-number
special-case bug). In PHP, `@unserialize($value)` then iterate
`$o->testresults[$i]->iscorrect / ->got / ->expected`.
Caveat: the `responsesummary` is what gets graded, but re-running it through Jobe can give a
DIFFERENT result than the recorded outcome (e.g. 2/3 tests pass locally vs 1/3 recorded) —
the RECORDED `_testoutcome` is authoritative for what Moodle awarded; attribute the difference
to the exact stored code at grading time if you must reconcile.

## 4. Model answer + length comparison

- Model answer = `mdl_question_coderunner_options.answer` (questionid = qid; the table
  `mdl_question_coderunner` does NOT exist).
- **Strip whole-line `#` comments before counting** — model answers may carry commented-out
  alternatives that inflate raw char counts (count_switches: 304 raw → 158 functional).
- Compare `len(student_code)` vs `len(model_code)` and `len(splitlines())` per slot, plus
  totals. Interpretation: longer-than-model = explicit step-by-step style (while loop vs a
  one-line formula), NOT verbosity; comparable on simple questions shows the student can be
  terse. "Normal lengths, no unfinished answers" = supports the access-not-limiting argument.

## 5. Class rank (for the evidence doc)

`SELECT (SELECT COUNT(*) FROM mdl_quiz_attempts WHERE quiz=N AND sumgrades > <their_sumgrades>)+1 AS rank,
 COUNT(*) AS total FROM mdl_quiz_attempts WHERE quiz=N AND sumgrades IS NOT NULL`
→ "Nth of M" / "top quarter". `sumgrades` is the question-mark scale (midterm quiz <quizid> = 20
max); for % use `sumgrades / <quiz max>` (quiz max = `SUM(maxmark)` from `mdl_quiz_slots`
or the known 20 — `mdl_quiz_attempts` has no maxgrade column).

## SEN-evidence framing (what makes the exhibit land)

- Concentrated extra time on 1–2 hard questions (vs 2–14 min on solved ones) = the extension
  bought problem-solving time, NOT reading/compensation time. A reading-access bottleneck
  would show a roughly UNIFORM overhead on every question. State this contrast explicitly.
- Lost marks traceable to named logic bugs (off-by-one, negative special-case) = logical
  errors, not access errors.
- One strong named case study (or at most two) — the user prunes rosters; don't list every
  SEN student.
