# Attempt-review generator (full working PHP CLI)

Verified working (2026-11-21, <test-user> LTITEST <uid>, <coursecode> midterm quiz <quizid>).
Set the 4 values at the top and run:
`cd /var/www/html/public && php -d display_errors=1 /tmp/attempt_review.php`
(replace `$RUNNER` with the absolute path to this skill's `scripts/cr_runtests.py`).

```php
<?php
define('CLI_SCRIPT', true);
$_SERVER['REQUEST_URI'] = '/edb/';
$_SERVER['SCRIPT_NAME'] = '/edb/admin/cli/attempt_review.php';
require_once('/var/www/html/public/config.php');
global $CFG, $DB;
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/weblib.php');
require_once('/var/www/moodledata/.hermes/lib/dompdf/vendor/autoload.php');

$quizid    = 47;     // target quiz instance id
$attemptid = 19625;  // mdl_quiz_attempts.id
$usageid   = 19853;  // attempt.uniqueid (== questionusageid)
$uid       = 750;    // student userid
$PY        = '/var/www/moodledata/.hermes/venv/bin/python';
$RUNNER    = '/var/www/moodledata/.hermes/skills/moodle/moodle-attempt-review-pdf/scripts/cr_runtests.py';

function esc($s){ return htmlspecialchars((string)$s, ENT_QUOTES|ENT_HTML5, 'UTF-8'); }
function fmt($raw,$f){ return latex_to_html(format_text($raw,$f,['noclean'=>true,'filter'=>false])); }
function latex_to_unicode($l){
  $l = trim($l);
  $R = [
    '/\\\\frac\{([^{}]+)\}\{([^{}]+)\}/'=>'$1/$2',
    '/\\\\left\(/'=>'(','/\\\\right\)/'=>')',
    '/\\\\cdots/'=>'⋯','/\\\\ldots/'=>'…','/\\\\dots/'=>'…',
    '/\\\\leq/'=>'≤','/\\\\geq/'=>'≥','/\\\\neq/'=>'≠','/\\\\approx/'=>'≈',
    '/\\\\pi/'=>'π','/\\\\alpha/'=>'α','/\\\\beta/'=>'β','/\\\\gamma/'=>'γ','/\\\\delta/'=>'δ',
    '/\\\\lambda/'=>'λ','/\\\\mu/'=>'μ','/\\\\sigma/'=>'σ','/\\\\omega/'=>'ω','/\\\\Sigma/'=>'Σ',
    '/\\\\rightarrow/'=>'→','/\\\\leftarrow/'=>'←','/\\\\in/'=>'∈','/\\\\times/'=>'×','/\\\\div/'=>'÷',
    '/\\\\pm/'=>'±','/\\\\cdot/'=>'·','/\\\\sum/'=>'∑','/\\\\infty/'=>'∞',
    '/\\\\sqrt\{([^{}]+)\}/'=>'√($1)',
    '/\\\\begin\{cases\}/'=>'\n','/\\\\end\{cases\}/'=>'',
    '/\\\\text\{([^{}]+)\}/'=>'$1',
    '/\\\\qquad/'=>'    ','/\\\\quad/'=>'  ',
  ];
  foreach($R as $p=>$r)$l=preg_replace($p,$r,$l);
  $l=preg_replace('/\\\\([a-zA-Z]+)/','$1',$l);
  $l=str_replace(['\\\\*','\\\\\\\\'],['*','\\'],$l);
  return $l;
}
function latex_to_html($h){
  $h=str_replace(['&#92;','&#42;'],['\\','*'],$h);
  $h=preg_replace_callback('/\$\$(.*?)\$\$/s',fn($m)=>'<div style="text-align:center;margin:6px 0">'.latex_to_unicode($m[1]).'</div>',$h);
  $h=preg_replace_callback('/\\\\\((.*?)\\\\\)/s',fn($m)=>'<span style="font-style:italic">'.latex_to_unicode($m[1]).'</span>',$h);
  return $h;
}

// Re-run a submission against its tests via scripts/cr_runtests.py; decoded array or null.
function rerun_tests($code, $tests){
  global $PY, $RUNNER;
  $payload = json_encode(['code'=>$code,'tests'=>$tests]);
  $spec = [0=>['pipe','r'],1=>['pipe','w'],2=>['pipe','w']];
  $proc = proc_open($PY.' '.$RUNNER, $spec, $pipes);
  if (!is_resource($proc)) return null;
  fwrite($pipes[0], $payload); fclose($pipes[0]);
  $out = stream_get_contents($pipes[1]); fclose($pipes[1]); fclose($pipes[2]);
  proc_close($proc);
  return json_decode($out, true);
}

$tz = new DateTimeZone('Asia/Hong_Kong');
$ts = function($t) use ($tz){ return $t ? (new DateTime('@'.$t))->setTimezone($tz)->format('d M Y H:i:s') : '—'; };

$att = $DB->get_record('quiz_attempts', ['id'=>$attemptid]);
$uname = $DB->get_record('user', ['id'=>$uid], 'lastname,firstname');
$qrec = $DB->get_record('quiz', ['id'=>$quizid], 'name,course');
$course = $DB->get_record('course', ['id'=>$qrec->course], 'fullname');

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

$stateLabel = ['gradedright'=>'Solved','gradedpartial'=>'Partially correct','notright'=>'Incorrect','gaveup'=>'Gave up / not answered','unknown'=>'—'];
$stateClass = ['gradedright'=>'full','gradedpartial'=>'part','notright'=>'part','gaveup'=>'none','unknown'=>'none'];

$tot=0.0; $got=0.0; $blocks=[]; $n=0;
foreach ($map as $m) {
  $a = null;
  foreach ($boba as $b) if ((int)$b->slot === (int)$m->slot) { $a = $b; break; }
  $qa = null; $state='unknown'; $frac=0.0; $code='';
  if ($a) {
    $qa = $DB->get_record('question_attempts', ['id'=>(int)$a->id]);
    $code = (string)$qa->responsesummary;
    $last = $DB->get_records_sql("SELECT state, fraction FROM mdl_question_attempt_steps WHERE questionattemptid=".((int)$qa->id)." ORDER BY sequencenumber DESC", [], 0, 1);
    if ($last) { $row=end($last); $state=$row->state; $frac=(float)$row->fraction; }  // end(), NOT $last[0]
  }
  $maxmark = $a ? (float)$a->maxmark : 0.0;
  if ($maxmark == 0) continue;   // info/generic slot
  $n++;
  $mark = $frac * $maxmark;
  $tot += $maxmark; $got += $mark;
  $opts = $DB->get_record('question_coderunner_options', ['questionid'=>(int)$m->qid], 'answer');
  $model = $opts ? (string)$opts->answer : '(no model)';
  $tests = $DB->get_records('question_coderunner_tests', ['questionid'=>(int)$m->qid], 'id');
  $testlist = [];
  foreach ($tests as $t) $testlist[] = ['test'=>(string)$t->testcode,'stdin'=>(string)$t->stdin,'expected'=>(string)$t->expected,'mark'=>(float)$t->mark];
  $rerun = (trim($code) !== '') ? rerun_tests($code, $testlist) : null;
  $blocks[] = ['n'=>$n,'name'=>esc($m->name),'maxmark'=>$maxmark,'mark'=>$mark,'state'=>$state,'frac'=>$frac,
    'stateLabel'=>esc($stateLabel[$state]??ucfirst($state)),'stateClass'=>$stateClass[$state]??'none',
    'stem'=>fmt($m->questiontext,(int)$m->questiontextformat),'code'=>$code,'model'=>$model,
    'tests'=>$testlist,'rerun'=>$rerun];
}

$start=$ts($att->timestart); $finish=$ts($att->timefinish); $mins=intdiv($att->timefinish-$att->timestart,60);
$pct=number_format($got/$tot*100,1);
$coursefull=esc($course->fullname); $student=esc($uname->lastname.' '.$uname->firstname);
$gotstr=number_format($got,2); $totstr=number_format($tot,2);

$sum='';
foreach($blocks as $b){
  $spct = number_format($b['frac']*100,0);
  $sum.='<tr><td>'.$b['n'].'</td><td>'.$b['name'].'</td><td>'.$b['maxmark'].'</td><td>'.$b['mark'].'</td><td>'.$spct.'%</td><td><span class="tag '.$b['stateClass'].'">'.$b['stateLabel'].'</span></td></tr>';
}

$qq='';
foreach($blocks as $b){
  $deduct = '';
  if ($b['state'] === 'gaveup') {
    $deduct .= '<div class="deduct"><b>0 / '.$b['maxmark'].'</b> — no code was submitted; the question was left unanswered (gave up). Full marks lost with no tests run.</div>';
  } else if ($b['state'] === 'gradedright') {
    $deduct .= '<div class="deduct good"><b>'.$b['maxmark'].' / '.$b['maxmark'].'</b> — all '.count($b['tests']).' test cases passed. No marks deducted.</div>';
  } else if ($b['rerun']) {
    $deduct .= '<div class="deduct"><b>'.$b['mark'].' / '.$b['maxmark'].'</b> — '.$b['rerun']['npass'].' of '.$b['rerun']['ntest'].' test cases passed; '.($b['rerun']['ntest']-$b['rerun']['npass']).' failed. Per-test detail:</div>';
    $deduct .= '<table class="tests"><thead><tr><th>Test</th><th>Result</th><th>Why the mark was lost</th><th>Mark</th></tr></thead><tbody>';
    foreach ($b['tests'] as $i=>$t) {
      $r = $b['rerun']['per'][$i] ?? null;
      if ($r && $r['pass']) {
        $deduct .= '<tr class="tpass"><td>'.($i+1).'</td><td>PASS</td><td>—</td><td>'.number_format((float)$t['mark'],3).'</td></tr>';
      } else {
        $why = $r ? esc($r['err']) : 'failed';
        $deduct .= '<tr class="tfail"><td>'.($i+1).'</td><td>FAIL</td><td>'.$why.'</td><td>'.number_format((float)$t['mark'],3).' (lost)</td></tr>';
      }
    }
    $deduct .= '</tbody></table>';
  } else {
    $deduct .= '<div class="deduct"><b>'.$b['mark'].' / '.$b['maxmark'].'</b> — recorded state '.$b['stateLabel'].'.</div>';
  }
  $codeh = (trim($b['code']) !== '')
    ? '<pre class="code student">'.esc($b['code']).'</pre>'
    : '<pre class="code empty">(no code submitted — question given up)</pre>';
  $qq.='<div class="q">
    <div class="qhead"><span class="ql">Question '.$b['n'].' — '.$b['name'].' <span class="tag '.$b['stateClass'].'">'.$b['stateLabel'].'</span></span><span class="qr">'.$b['mark'].' / '.$b['maxmark'].'</span></div>
    <div class="stem">'.$b['stem'].'</div>
    <div class="lab">Grade breakdown</div>'.$deduct.'
    <div class="lab">Student&rsquo;s code</div>'.$codeh.'
    <div class="lab">Author&rsquo;s solution</div><pre class="code model">'.esc($b['model']).'</pre>
  </div>';
}

$html = <<<HTML
<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
@page{size:A4;margin:16mm 14mm;}
*{box-sizing:border-box;}
body{font-family:"DejaVu Sans",sans-serif;color:#1a1a1a;margin:0;font-size:10pt;line-height:1.45;}
.banner{background:#7a1f1f;color:#fff;text-align:center;font-weight:700;padding:7px;border-radius:4px;letter-spacing:.5px;margin-bottom:12px;}
h1{font-size:15pt;margin:0 0 4px;}
.meta{font-size:9pt;color:#333;margin-bottom:2px;}
.totals{font-size:12pt;font-weight:700;margin:8px 0 4px;}
table.sum{border-collapse:collapse;width:100%;margin:6px 0 14px;font-size:8.5pt;}
table.sum th,table.sum td{border:1px solid #bbb;padding:3px 6px;text-align:left;}
table.sum th{background:#eef;}
.tag{display:inline-block;padding:1px 7px;border-radius:8px;font-size:8.5pt;color:#fff;font-weight:700;}
.tag.full{background:#1e7d32;}.tag.part{background:#b06f00;}.tag.none{background:#8a8a8a;}
.q{page-break-inside:auto;margin-bottom:14px;border:1px solid #ccc;border-radius:5px;padding:10px 12px;}
.qhead{display:table;width:100%;margin-bottom:6px;border-bottom:2px solid #0a58ca;padding-bottom:5px;}
.qhead .ql{display:table-cell;font-weight:700;font-size:11pt;}
.qhead .qr{display:table-cell;text-align:right;font-size:9pt;font-weight:700;}
.stem{margin:6px 0;font-size:9.5pt;}
.lab{font-size:8.5pt;font-weight:700;text-transform:uppercase;letter-spacing:.4px;color:#444;margin:8px 0 3px;}
pre.code{background:#f5f5f5;border:1px solid #d0d0d0;border-radius:4px;padding:8px;font-family:"DejaVu Sans Mono",monospace;font-size:8.5pt;white-space:pre-wrap;word-break:break-word;margin:0;line-height:1.4;}
pre.code.model{background:#eaf6ec;border-color:#9fd3a9;}
pre.code.student{background:#fffbe8;border-color:#e6d8a0;}
pre.empty{color:#999;font-style:italic;}
.deduct{font-size:9pt;background:#fbeaea;border:1px solid #e3b9b9;border-radius:4px;padding:6px 9px;margin-bottom:4px;}
.deduct.good{background:#eaf6ec;border-color:#9fd3a9;}
table.tests{width:100%;border-collapse:collapse;font-size:8pt;margin:4px 0 6px;}
table.tests th,table.tests td{border:1px solid #ccc;padding:3px 5px;text-align:left;vertical-align:top;font-family:"DejaVu Sans Mono",monospace;}
table.tests th{background:#f0f0f0;font-family:"DejaVu Sans",sans-serif;font-size:8pt;}
table.tests tr.tpass td:nth-child(2){color:#1e7d32;font-weight:700;}
table.tests tr.tfail td:nth-child(2){color:#c0392b;font-weight:700;}
</style></head><body>
<div class="banner">INSTRUCTOR COPY &mdash; ATTEMPT, GRADE BREAKDOWN + AUTHOR SOLUTIONS</div>
<h1>{$coursefull} &mdash; {$qrec->name}</h1>
<div class="meta">Student: <b>{$student}</b> (user #{$uid})</div>
<div class="meta">Attempt #{$attemptid} &middot; started {$start} &middot; finished {$finish} &middot; {$mins} min</div>
<div class="totals">Result: {$gotstr} / {$totstr} ({$pct}%)</div>
<table class="sum"><tr><th>#</th><th>Question</th><th>Max</th><th>Score</th><th>%</th><th>Status</th></tr>{$sum}</table>
{$qq}
</body></html>
HTML;

$opt = new \Dompdf\Options();
$opt->set('isRemoteEnabled', false);
$opt->set('isHtml5ParserEnabled', true);
$opt->set('defaultFont', 'DejaVu Sans');
$opt->set('dpi', 96);
$opt->set('defaultMediaType', 'print');
$dompdf = new \Dompdf\Dompdf($opt);
$dompdf->loadHtml($html, 'UTF-8');
$dompdf->setPaper('A4','portrait');
$dompdf->render();
$out = '/var/www/moodledata/.hermes/cron/output/attempt_review.pdf';
file_put_contents($out, $dompdf->output());
echo "PDF: $out (".filesize($out)." bytes)\n";
```

## Verify after generating

```
/var/www/moodledata/.hermes/venv/bin/pip install pypdf   # once
/var/www/moodledata/.hermes/venv/bin/python -c "from pypdf import PdfReader; r=PdfReader('OUT.pdf'); print(len(r.pages)); print(r.pages[0].extract_text()[:800])"
```
Confirm: Result line == `quiz_attempts.sumgrades`; every question with code shows a
per-test table; LaTeX shows as Unicode, not raw `$$`.
