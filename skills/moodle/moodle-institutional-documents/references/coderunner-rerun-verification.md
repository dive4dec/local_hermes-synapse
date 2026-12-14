# Verifying a student's Code Runner grading by re-running the saved code

When a "why did the student lose marks" analysis needs more than reading the
recorded outcome (or the user wants proof), re-run the student's exact submitted
code against the question's test set via Jobe and diff the per-test results.

## Where the pieces live

- **Student's exact code** = `mdl_question_attempts.responsesummary` for the
  question attempt. Verified 2026-11-02 to be byte-identical (md5 match) to the
  last stored `answer` step in `mdl_question_attempt_step_data`. Use
  responsesummary directly; it is the code that was graded.
- **Recorded outcome (AUTHORITATIVE)** = the `_testoutcome` step_data value on the
  final `gradedpartial`/`gradedright` step: PHP-serialized
  `qtype_coderunner_testing_outcome` with `maxpossmark`, `actualmark`, and
  `testresults[]` (per test: `testcode`, `stdin`, `expected`, `got`, `mark`,
  `awarded`, `iscorrect`). Deserialise with `@unserialize($value)` — nested
  test-result objects print via `get_object_vars()`/var_export.
- **Jobe endpoint + credentials** = two places, no config hunting:
  - embedded in every attempt's serialized `_testoutcome`, `sandboxinfo` field:
    `['jobeserver' => 'jobe', 'jobeapikey' => '<key>']`;
  - `question/type/coderunner/classes/jobesandbox.php` —
    `get_jobe_connection_info()` gives the server URL
    (`http://jobe/jobe/index.php/restapi/runs` on this box) and `submit($job)`
    shows the exact request shape. Mirror that protocol.
- **Test set** = `mdl_question_coderunner_tests` for the question
  (`testcode`, `stdin`, `expected`, `display`, `useasexample`, `mark`).

## Procedure

1. Pull responsesummary + the question's tests (PHP bootstrap; MCP works too).
2. Build the Jobe payload from `jobesandbox.php::submit()`: python3 run, student
   code as the program, then each test's `testcode` appended (for stdin/expected
   style, feed `stdin` and compare `expected`).
3. POST to the Jobe endpoint with the `jobeapikey` from `sandboxinfo`.
4. Diff your per-test pass/fail against the recorded `_testoutcome`.

## Disagreement rule (important)

If your re-run disagrees with the recorded outcome, **the recorded outcome wins**
for what was actually graded. A mismatch means a data-handling bug on your side
— most commonly: wrong code snapshot (use the last `answer` step, not an earlier
precheck), wrong test order, or missing stdin wiring. Do NOT conclude "grading
error" from a re-run mismatch without eliminating these first.

## Known worked example (<coursecode> midterm 2026-11-02)

<Student-A> CHEN slot 7 `nearest_multiple`: recorded rawfraction 0.333 (1 of 3 tests).
Re-run of responsesummary had test2 passing → the stored final step's
`_testoutcome` testresults showed the authoritative split (example test pass;
assert test fail at `nearest_multiple(-24,10)`; hidden test fail) — read
`_testoutcome` per-test, don't trust a coarse re-run for the record.
