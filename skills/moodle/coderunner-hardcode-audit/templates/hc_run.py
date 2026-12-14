#!/usr/bin/env python3
"""Dynamic re-run harness: run each candidate's submitted code against ALL
tests (visible + hidden) of its question, using CodeRunner grader semantics.

USAGE:
  python3 hc_run.py --candidates /tmp/exam_smokEGUN.json \
      --data /tmp/exam_data.json \
      [--extra-questions /tmp/exam_q_new.json] \
      [--py /var/www/moodledata/.hermes/venv/bin/python3] \
      [--out /tmp/exam_hc_run.json]

  --candidates: output of hc_detect.py (list of {name, uid, slot, qid, code, ...})

Grader semantics (match question/type/coderunner):
  - script = student_code + '\n' + testcode, run in a fresh subprocess
  - grader: per-line rstrip, strip trailing blank lines, exact compare to
    expected; empty expected => pass iff rc==0 and stderr empty
  - per-test marks matter: a lookup that fails the hidden test scores 2/3,
    NOT 0 — do not read "passed 2/3" as "solved it".

OUTPUT per (student, slot):
  {name, uid, slot, qid, per:[{i, disp, v, got}], vis:"2/2", hid:"0/1"}
hid="0/1" on a PURE lookup = confirmation the code implements only the
visible cases. If a PURE lookup shows hid="1/1", re-examine (they somehow
covered the hidden answer too — escalate).
"""
import json, subprocess, argparse

ap = argparse.ArgumentParser()
ap.add_argument('--candidates', required=True)
ap.add_argument('--data', required=True)
ap.add_argument('--extra-questions')
ap.add_argument('--py', default='/var/www/moodledata/.hermes/venv/bin/python3')
ap.add_argument('--out', default='/tmp/exam_hc_run.json')
a = ap.parse_args()


def load_tests():
    d = json.load(open(a.data))
    qtests = {}
    for q in d['questions']:
        if q.get('qtype') != 'coderunner':
            continue
        qtests[str(q['qid'])] = q['tests']
    if a.extra_questions:
        for qid, info in json.load(open(a.extra_questions)).items():
            qtests[str(qid)] = [{'display': t.get('display'),
                                 'testcode': t.get('testcode', ''),
                                 'expected': t.get('expected', '')}
                                for t in info['testcases']]
    return qtests


def clean(s):
    lines = [ln.rstrip() for ln in (s or '').split('\n')]
    while lines and lines[-1] == '':
        lines.pop()
    return '\n'.join(lines)


def run(script, stdin=''):
    try:
        p = subprocess.run([a.py, '-I', '-c', script], input=stdin,
                           capture_output=True, text=True, timeout=20)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, '', 'TIMEOUT'


qtests = load_tests()
out, seen = [], set()
for x in json.load(open(a.candidates)):
    key = (x['name'], x['slot'])
    if key in seen:
        continue
    seen.add(key)
    qid = str(x['qid'])
    code = x.get('code') or ''
    tests = qtests.get(qid, [])
    per = []
    for i, t in enumerate(tests):
        script = code + '\n' + (t.get('testcode') or '')
        rc, o, e = run(script, t.get('stdin') or '')
        exp = (t.get('expected') or '').strip()
        if exp != '':
            v = 'PASS' if clean(o) == clean(exp) else 'FAIL'
        else:
            v = 'PASS' if (rc == 0 and e.strip() == '') else 'FAIL'
        per.append({'i': i + 1, 'disp': t.get('display'), 'v': v,
                    'got': o.strip()[:80] if v == 'FAIL' else ''})
    vispass = sum(1 for p in per if str(p['disp']).upper() in ('SHOW', '1') and p['v'] == 'PASS')
    visn = sum(1 for p in per if str(p['disp']).upper() in ('SHOW', '1'))
    hidpass = sum(1 for p in per if str(p['disp']).upper() in ('HIDE', '0') and p['v'] == 'PASS')
    hidn = sum(1 for p in per if str(p['disp']).upper() in ('HIDE', '0'))
    out.append({'name': x['name'], 'uid': x.get('uid'), 'slot': x['slot'],
                'qid': qid, 'per': per, 'vis': f"{vispass}/{visn}",
                'hid': f"{hidpass}/{hidn}"})

json.dump(out, open(a.out, 'w'), indent=1)
n = len(out)
hf = sum(1 for o in out if o['hid'].split('/')[0] == '0' and o['hid'].split('/')[1] != '0')
print(f"ran {n} (student, question) pairs; {hf} failed the hidden test (lookup signature)")
print("saved", a.out)
