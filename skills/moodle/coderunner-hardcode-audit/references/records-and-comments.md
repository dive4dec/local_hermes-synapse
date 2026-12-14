# CodeRunner hardcode audit — DB linkage, recorded marks, zeroing, comments

## PHP pull pattern (use raw mysqli; the $DB wrapper fails opaquely on some queries)
```php
<?php
define('CLI_SCRIPT', true); define('MOODLE_INTERNAL', true);
$_SERVER['REQUEST_URI'] = '/'; $_SERVER['SCRIPT_NAME']='/admin/cli/exam_pullcode.php';
require '/var/www/html/public/config.php';
global $CFG;
$db = new mysqli($CFG->dbhost, $CFG->dbuser, $CFG->dbpass, $CFG->dbname);
if ($db->connect_error) die("conn fail\n");
$p = $CFG->prefix;
// Check $db->error after EVERY query: if (!$r) die("fail: ".$db->error."\n");
$db->close();
```
Run: `cd /var/www/html/public && php -d display_errors=1 /tmp/<script>.php`

## Attempt → question linkage (verified)
- `quiz_attempts.quiz` = quiz FK (NOT `quizid`); columns: id, userid, **uniqueid**, timestart, timefinish, sumgrades.
- `question_usages.id == quiz_attempts.uniqueid` (the link).
- `question_attempts`: questionusageid, slot, questionid, maxmark, maxfraction, responsesummary (=student code). NO userid.
- Student code for one attempt = `SELECT a.responsesummary FROM question_attempts a WHERE a.questionusageid=<uniqueid> AND a.slot=<slot>`.
- For today's exam only: `WHERE a.quiz=230 AND timestart > time()-172800`.

## Recorded marks (authoritative)
- `question_attempt_steps`: id, questionattemptid, sequencenumber, state, **fraction** (NOT rawfraction), timecreated, userid. Grade = last row with non-NULL fraction (state 'gradedright'/'gradedwrong' at max sequencenumber).
- `quiz_slots`: id, slot, **quizid**, page, displaynumber, maxmark, quizgradeitemid. (Keyed by quizid — NOT `quiz`, NOT `cmid`.)
- Question marks = fraction × maxmark. `quiz_attempts.sumgrades` = current total.
- `question_attempt_steps` does NOT store `rawfraction` — older audit notes saying otherwise are wrong for this build.

## Per-test outcomes (for evidence)
- Each CodeRunner test runs as: `student_code + '\n' + testcode`, fresh process, compare stdout line-by-line (rstrip, strip trailing blanks); empty expected ⇒ pass iff rc==0 and no stderr.
- venv python: `/var/www/moodledata/.hermes/venv/bin/python3` (run with `-I` for isolated env, timeout ~20s).

## Classification criteria (defensible accusations)
- **PURE hardcode**: function body consists ENTIRELY of `if <literal input>: return <literal output>` branches (>=2 literal-returning branches) and NO loops, NO arithmetic expressions, NO else-with-computation. The code implements only the listed cases — any other input hits an implicit None/undefined branch.
- **HYBRID**: real logic present but one or more visible cases specially-cased before it. Weaker evidence; treat separately / escalate to user.
- **Not hardcode**: formulas that happen to reference visible values (e.g. `if hours==0: return 0; elif hours<=2: return 10; else: return 10+4*(h-2)` is the actual fee schedule).
- Dynamic check: re-run their code on ALL tests. PURE lookups pass visible (2/3) and fail the uncovered hidden test — that mismatch between "code has no algorithm" and "still scored 2/3" is the smoking gun. Also check: if a PURE hardcoder PASSED a hidden test they didn't list, re-examine (possible hidden-answer leakage — escalate).
- Verify single-question PURE cases by READING the code before listing them (AST classifier can mislabel short real code).

## Zeroing mechanics (VERIFIED 2026-12-10 — batch of 67 questions / 40 students, exam quiz <quizid>)
Apply ONLY after explicit user confirmation (list-then-confirm: show per-question now→0 marks + new exam total per student). Do NOT `grade_overwrite`/hand-edit `question_attempts` — the comment has nowhere to live and the audit trail desyncs. The verified path is the question-engine manual grade (same as the quiz "Edit comment or grade" popup); full cross-ref: `moodle-gradebook` → `references/quiz-manual-grade-override.md` § batch path.

Per (student, question) — `$usageid` = `quiz_attempts.uniqueid`:
```php
require '/var/www/html/public/config.php';
require_once($CFG->dirroot . '/question/engine/lib.php'); // question_engine is NOT autoloaded
require_once($CFG->dirroot . '/mod/quiz/locallib.php');   // quiz_rescale_grade() (called by recompute)
$quba = question_engine::load_questions_usage_by_activity($usageid);
$quba->manual_grade($slot, $comment, 0, FORMAT_HTML); // $mark is ABSOLUTE (0 of maxmark)
question_engine::save_questions_usage_by_activity($quba);
// manual_grade does NOT update sumgrades — fix it from PRE-FETCHED recorded marks:
$DB->set_field('quiz_attempts', 'sumgrades', $dbSumgrades - $recordedMarksLost, ['id' => $attemptId]);
(new mod_quiz\quiz_settings($quizRow, $cmRow, $courseRow)) // ctor takes all 3 args
   ->get_grade_calculator()
   ->recompute_final_grade($uid); // PUBLIC (unlike the protected quiz_attempt::recompute_final_grade)
```
- Multi-question students: one `manual_grade` per slot (ascending); recomputing after every slot is harmless, once-per-student at the end is enough.
- Each target question ends with a `mangrwrong` step (fraction 0) + step-data rows `-mark`, `-maxmark`, `-comment`, `-commentformat`; the question renders 0 with the comment in the student review.
- VERIFY through a SEPARATE mysqli/MCP connection: (a) mangr step exists with fraction=0; (b) step-data comment row — the name is **`-comment` with the leading dash** (checking `name='comment'` reads 0/67 and fakes a miss — bit here); (c) per student `sumgrades == quiz_grades.grade`.
- Finish: `cd /var/www/html/public && moosh -n cache-clear`. Report before/after totals.
- Comment wording actually used (user-confirmed, one per question with the function name):
  "This question is marked 0. The submitted code returns hard-coded results for the sample test cases only, instead of implementing a working solution to `<function_name>`. A general solution is required."
- 2026-12-10 the user said no emails needed for the zeroing (student sees 0 + comment in review); don't add one without asking.

## Exam 10 Dec 2026 (quiz <quizid>) outcome data
- 40/198 students had >=1 PURE lookup; 13 had multiple. Most-hit question: coin_change (35), then RLE (11), Earliest-repeated (8), Nested-sum (7), Initials (6).
- `count_passes` had ALL THREE tests visible, so lookups there scored full — the purest "engineering" case.
- `parking_fee` / `total_minutes` look-alikes were legitimate formulas, not flagged.
- Full code + per-test pass/fail for all 40: `/tmp/exam_code.json`, `/tmp/exam_hc_final.json` (if still on disk).
