# Student attempt report generator (per-question grades + per-test deductions)

Instructor deliverable for a SINGLE quiz attempt: header with attempt meta + total,
a per-question summary table, then per question: stem (LaTeX→Unicode), **Grade
breakdown** (per-test pass/fail + why the mark was lost), student's code, author's
solution. Banner: "INSTRUCTOR COPY — ATTEMPT, GRADE BREAKDOWN + AUTHOR SOLUTIONS".

The base HTML→dompdf pipeline, `format_text()` Markdown handling, and the
LaTeX→Unicode converter live in the hub skill `moodle-pdf-generation` (read it
first). Parameters here: `$quizid` + `$attemptid`; everything else derived:
- `$usageid = $att->uniqueid` — NOT `$att->id` (they differ in this build; `id`
  hits a ghost usage).
- `$uid = $att->userid`; name = firstname/lastname (no `fullname` — CLI DB user
  can't read it). Max grade = `mdl_quiz.grade` (no `maxgrade` on quiz_attempts).

## Data sources (this stripped build)

| what | where |
|---|---|
| attempt meta (timestart/timefinish/sumgrades) | `mdl_quiz_attempts` |
| per-question state + fraction | LAST row of `mdl_question_attempt_steps` for the questionattemptid (`ORDER BY sequencenumber DESC`) |
| student's code (CodeRunner) | `mdl_question_attempts.responsesummary` — `rightanswer` is the MODEL, not the student |
| author's solution | `mdl_question_coderunner_options.answer` |
| test cases | `mdl_question_coderunner_tests` (id order): `testcode, stdin, expected, mark` |
| per-test pass/fail | **NOT PERSISTED** — no `data` column on steps, no per-test table. Re-run via `scripts/cr_runtests.py`. |

## Pitfalls (each cost a full re-run of the delivered PDF)

- Last-step row: `end($last)`, NEVER `$last[0]` — result is keyed by the first
  selected column (`state`), so `$last[0]` is null and every fraction silently
  reads 0 (report said 0/20, real 3/20, exit 0).
- **VERIFY `abs($got - sumgrades) <= 0.001` BEFORE rendering** — catches the keying
  bug above.
- No field lists: `get_record('question_attempts', ['id'=>N])` full row (3-arg
  field-list form dies bare in this build).
- Skip 0-mark slots (slot 1 "Information"); number scored questions from 1.
- `gaveup` + empty responsesummary → "no code submitted — full marks lost with no
  tests run" (do NOT re-run). Re-run only where code was submitted.
- State determines the SCORE (`frac * maxmark`); the re-run only EXPLAINS it.
- No system python3 — venv python for the re-runner.
- Verify output with `pypdf` text extraction (no poppler); check totals line + code.

```php
<?php
define('CLI_SCRIPT', true);
$_SERVER['REQUEST_URI'] = '/edb/';
$_SERVER['SCRIPT_NAME'] = '/edb/admin/cli/attempt_report.php';
require_once('/var/www/html/public/config.php');
global $CFG, $DB;
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/weblib.php');   // format_text()
require_once('/var/www/moodledata/.hermes/lib/dompdf/vendor/autoload.php');

$quizid = 47;        // PARAM
$attemptid = 19625;  // PARAM
$PY = '/var/www/moodledata/.hermes/venv/bin/python';
$RUNNER = '/var/www/moodledata/.hermes/skills/moodle/moodle-attempt-report-pdf/scripts/cr_runtests.py';

function esc($s){ return htmlspecialchars((string)$s, ENT_QUOTES|ENT_HTML5, 'UTF-8'); }
function fmt($raw,$f){ return latex_to_html(format_text($raw,$f,['noclean'=>true,'filter'=>false])); }
// latex_to_html / latex_to_unicode: copy from hub skill references/solutions-template.md
// (display $$…$$ + inline \(…\) → Unicode; CSS font-family MUST be "DejaVu Sans")

function rerun_tests($code, $tests){
  global $PY, $RUNNER;
  $spec = [0=>['pipe','r'],1=>['pipe','w'],2=>['pipe','w']];
  $proc = proc_open($PY.' '.$RUNNER, $spec, $pipes);
  if (!is_resource($proc)) return null;
  fwrite($pipes[0], json_encode(['code'=>$code,'tests'=>$tests]));
  fclose($pipes[0]);
  $out = stream_get_contents($pipes[1]);
  fclose($pipes[1]); fclose($pipes[2]); proc_close($proc);
  return json_decode($out, true);
}

$att = $DB->get_record('quiz_attempts', ['id'=>$attemptid]);
$usageid = $att->uniqueid;
$uid = $att->userid;
$uname = $DB->get_record('user', ['id'=>$uid], 'lastname,firstname');
$quiz = $DB->get_record('quiz', ['id'=>$quizid], 'name,course,grade');
$course = $DB->get_record('course', ['id'=>(int)$quiz->course], 'fullname');

$sql = "SELECT DISTINCT qv.questionid AS qid, q.name, q.questiontext, q.questiontextformat, s.slot
        FROM mdl_quiz_slots s
        JOIN mdl_question_references qr ON qr.itemid=s.id AND qr.component='mod_quiz' AND qr.questionarea='slot'
        JOIN mdl_question_bank_entries qbe ON qbe.id=qr.questionbankentryid
        JOIN mdl_question_versions qv ON qv.questionbankentryid=qbe.id
        JOIN mdl_question q ON q.id=qv.questionid
        WHERE s.quizid=$quizid
          AND qv.version=(SELECT MAX(v2.version) FROM mdl_question_versions v2 WHERE v2.questionbankentryid=qbe.id)
        ORDER BY s.slot";
$map = $DB->get_records_sql($sql, []);
$boba = $DB->get_records_sql("SELECT slot, questionid, maxmark, id FROM mdl_question_attempts WHERE questionusageid=$usageid ORDER BY slot", []);

$stateLabel = ['gradedright'=>'Solved','gradedpartial'=>'Partially correct','notright'=>'Incorrect','gaveup'=>'Gave up / not answered'];
$stateClass = ['gradedright'=>'full','gradedpartial'=>'part','notright'=>'part','gaveup'=>'none'];

$tot=0.0; $got=0.0; $blocks=[]; $n=0;
foreach ($map as $m) {
  $a = null;
  foreach ($boba as $b) if ((int)$b->slot === (int)$m->slot) { $a = $b; break; }
  $state='unknown'; $frac=0.0; $code='';
  if ($a) {
    $qa = $DB->get_record('question_attempts', ['id'=>(int)$a->id]);
    $code = (string)$qa->responsesummary;
    $last = $DB->get_records_sql("SELECT state, fraction FROM mdl_question_attempt_steps WHERE questionattemptid=".(int)$qa->id." ORDER BY sequencenumber DESC", [], 0, 1);
    if ($last) { $row = end($last); $state=$row->state; $frac=(float)$row->fraction; }  // end(), NOT $last[0]
  }
  $maxmark = $a ? (float)$a->maxmark : 0.0;
  if ($maxmark == 0.0) continue;          // skip Information slot
  $n++; $mark = $frac * $maxmark; $tot += $maxmark; $got += $mark;
  $opts = $DB->get_record('question_coderunner_options', ['questionid'=>(int)$m->qid], 'answer');
  $tests = $DB->get_records('question_coderunner_tests', ['questionid'=>(int)$m->qid], 'id');
  $testlist = [];
  foreach ($tests as $t) $testlist[] = ['test'=>(string)$t->testcode,'stdin'=>(string)$t->stdin,'expected'=>(string)$t->expected,'mark'=>(float)$t->mark];
  $blocks[] = ['n'=>$n,'name'=>esc($m->name),'maxmark'=>$maxmark,'mark'=>$mark,'state'=>$state,'frac'=>$frac,
    'stateLabel'=>esc($stateLabel[$state]??ucfirst($state)),'stateClass'=>$stateClass[$state]??'none',
    'stem'=>fmt($m->questiontext,(int)$m->questiontextformat),'code'=>$code,
    'model'=>$opts?(string)$opts->answer:'(no model)','tests'=>$testlist,
    'rerun'=>(trim($code)!=='') ? rerun_tests($code,$testlist) : null];
}

if (abs($got - (float)$att->sumgrades) > 0.001) {
  fwrite(STDERR, "ABORT: computed $got != sumgrades {$att->sumgrades} — check end(\$last) keying\n"); exit(1);
}

// HTML: .q cards (border, qhead table row, .stem), .lab section labels,
// .deduct callout (red; .good green), table.tests with tpass/tfail rows,
// pre.code.student (amber) / pre.code.model (green) / pre.empty (italic grey).
// dompdf: isRemoteEnabled=false, isHtml5ParserEnabled=true, defaultFont='DejaVu Sans',
// dpi=96, defaultMediaType='print'; A4.
// Output: /var/www/moodledata/.hermes/cron/output/<name>_<quiz>_attempt.pdf → MEDIA:
```

## Per-test breakdown rendering rules

- `gradedright` → green callout: "N/N test cases passed. No marks deducted."
- `gaveup` → "no code was submitted … full marks lost with no tests run."
- code submitted + rerun data → table `Test | PASS/FAIL | Why the mark was lost | Mark`:
  failed rows show the real reason (`SyntaxError: invalid syntax`,
  `got '30', expected '20'`, `timeout (>25 s)`), mark column says `(lost)`.
- Keep tone factual — mechanically generated test failures, no judgement words
  (this also matches the user's neutral student-communication preference).
