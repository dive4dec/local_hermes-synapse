#!/usr/bin/env python3
"""Static CodeRunner hardcode detector + PURE/HYBRID classifier.

USAGE:
  python3 hc_detect.py --code /tmp/exam_code.json \
      --data /tmp/exam_data.json \
      [--extra-questions /tmp/exam_q_new.json] \
      [--out /tmp/exam_smokEGUN.json]

INPUTS (all JSON):
  --code  list of {name, userid, atk, slot, qid, frac, grade, code}
          (one row per student x slot; code = responsesummary)
  --data  extract_quiz.php output: {questions:[{qid, qtype, tests:[{display, testcode, expected}]}]}
  --extra-questions (optional) {qid: {testcases:[{display, testcode, expected}]}} for qids
          that were re-saved after the data extract (e.g. a question re-saved pre-exam)
  --out   where to write the flagged candidates (default /tmp/exam_smokEGUN.json)

METHOD (do NOT use a naive "code contains a visible literal" scan — it flags
nearly every student):
  1. Per qid, extract VISIBLE test INPUTS = literals inside the argument tuples
     of SHOW tests; VISIBLE OUTPUTS = literals in the expected output and in
     assert RHS of SHOW tests.
  2. Flag an If node whose condition references a SPECIFIC visible input
     (generic 0.0/1.0 excluded — boundary checks legitimately use them) and
     whose body returns a literal that is a visible output.
  3. Also flag Dict literals with >=2 values all among visible outputs.
  4. Classify the whole function:
       PURE   = >=2 literal-returning If branches and NO loops/arithmetic/
                else-with-computation  -> body IS the lookup table
       HYBRID = literal-return branches present AND real logic present
       real+minor = one or two literal branches, real algorithm dominates

The flagged set is CANDIDATES. Verify by re-reading the code and by
templates/hc_run.py (dynamic re-run). Single-question PURE cases MUST be
read by eye before they are listed as accusations.
"""
import json, re, ast, sys, argparse

ap = argparse.ArgumentParser()
ap.add_argument('--code', required=True)
ap.add_argument('--data', required=True)
ap.add_argument('--extra-questions')
ap.add_argument('--out', default='/tmp/exam_smokEGUN.json')
a = ap.parse_args()

recs = json.load(open(a.code))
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


def numset(s):
    return {float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', s or '')}


def strset(s):
    return {x for x in re.findall(r"['\"]([^'\"]+)['\"]", s or '') if x}


vin, vout = {}, {}
for qid, tests in qtests.items():
    in_n, in_s, out_n, out_s = set(), set(), set(), set()
    for t in tests:
        if str(t['display']).upper() in ('SHOW', '1'):
            tc = t['testcode'] or ''
            exp = t.get('expected', '') or ''
            for m in re.finditer(r'\(([^)]*)\)', tc):
                arg = m.group(1)
                in_n |= numset(arg)
                in_s |= strset(arg)
            out_n |= numset(exp)
            out_s |= strset(exp)
            for m in re.finditer(r'==\s*(.+)$', tc, re.M):
                rhs = m.group(1).strip().rstrip('\n')
                out_n |= numset(rhs)
                out_s |= strset(rhs)
    vin[qid] = (in_n, in_s)
    vout[qid] = (out_n, out_s)


def detect(code, qid):
    """Return list of signal strings."""
    in_n, in_s = vin.get(qid, (set(), set()))
    out_n, out_s = vout.get(qid, (set(), set()))
    sig = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return sig
    for n in ast.walk(tree):
        if isinstance(n, ast.If):
            cond_n, cond_s = set(), set()
            for c in ast.walk(n.test):
                if isinstance(c, ast.Constant):
                    if isinstance(c.value, (int, float)) and not isinstance(c.value, bool):
                        cond_n.add(float(c.value))
                    elif isinstance(c.value, str):
                        cond_s.add(c.value)
            spec_in = ((cond_n & in_n) - {0.0, 1.0}) or (cond_s & in_s)
            body_n, body_s = set(), set()
            for st in n.body:
                if isinstance(st, ast.Return) and isinstance(st.value, ast.Constant):
                    if isinstance(st.value.value, (int, float)) and not isinstance(st.value.value, bool):
                        body_n.add(float(st.value.value))
                    elif isinstance(st.value.value, str):
                        body_s.add(st.value.value)
            out_hit = (body_n & out_n) or (body_s & out_s)
            if spec_in and out_hit:
                sig.append(f"if[{spec_in}] -> return {out_hit}")
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict) and len(n.keys) >= 2:
            valnums = set()
            for v in n.values:
                if isinstance(v, ast.Constant) and isinstance(v.value, (int, float)) \
                        and not isinstance(v.value, bool):
                    valnums.add(float(v.value))
            if len(valnums) >= 2 and (valnums & out_n):
                sig.append(f"dict returns visible outputs {sorted(valnums & out_n)}")
    return sig


def classify(code):
    """Return (kind, n_literal_branches, has_real_logic)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ('?', 0, False)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef)), None)
    if not fn:
        return ('no-func', 0, False)
    branchret, real = 0, False
    for n in ast.walk(fn):
        if isinstance(n, (ast.For, ast.While, ast.BinOp)):
            real = True
        if isinstance(n, ast.If):
            for st in n.body:
                if isinstance(st, ast.Return) and isinstance(st.value, ast.Constant):
                    branchret += 1
            if n.orelse:
                for st in n.orelse:
                    if isinstance(st, ast.Return) and not isinstance(st.value, ast.Constant):
                        real = True
    if branchret >= 2 and not real:
        kind = 'PURE'
    elif branchret >= 1 and real:
        kind = 'HYBRID'
    elif branchret >= 1 and not real:
        kind = 'PURE-lite'
    else:
        kind = 'real+minor'
    return (kind, branchret, real)


res = []
for r in recs:
    qid = str(r['qid'])
    code = r.get('code') or ''
    if len(code.strip()) < 10 or qid not in qtests:
        continue
    sig = detect(code, qid)
    kind, branchret, real = classify(code)
    if sig:
        res.append({'name': r['name'], 'uid': r.get('userid'), 'atk': r.get('atk'),
                    'slot': r['slot'], 'qid': qid, 'frac': r.get('frac'),
                    'grade': r.get('grade'), 'sig': sig, 'kind': kind,
                    'code': code})

print("flagged:", len(res))
from collections import Counter
c = Counter(x['name'] for x in res)
for name, n in c.most_common(50):
    print(f"  {n}x {name}")
json.dump(res, open(a.out, 'w'))
print("saved", a.out)
