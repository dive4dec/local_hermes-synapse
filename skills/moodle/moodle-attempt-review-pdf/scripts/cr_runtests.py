#!/usr/bin/env python3
# Re-run a student's Code Runner submission against its test cases.
# Why this exists: per-test pass/fail is not (reliably) persisted in this build's
# question_attempt_step_data, so to explain HOW marks were lost in an
# attempt-review PDF, re-run the code and show per-test pass/fail + exact failure.
#
# stdin:  JSON {"code": str, "tests": [{"test","stdin","expected","mark"}]}
# stdout: JSON {"per":[{"pass":bool,"err":str,"mark":float}...], "npass","ntest","summark"}
#
# Call from PHP with proc_open(PY.' <abs path to this file>', ...), or from shell:
#   echo '{"code":"...","tests":[...]}' | python3 cr_runtests.py
import json, subprocess, sys

PY = "/var/www/moodledata/.hermes/venv/bin/python"
req = json.load(sys.stdin)
code = req.get("code", "")
tests = req.get("tests", [])
per = []; npass = 0; summark = 0.0
for t in tests:
    snippet = (code or "") + "\n" + (t.get("test") or "")
    stdin_ = t.get("stdin") or ""
    expected = t.get("expected") or ""
    mark = float(t.get("mark", 0.0))
    try:
        p = subprocess.run([PY, "-c", snippet], input=stdin_,
                           capture_output=True, text=True, timeout=25)
        ok = (p.returncode == 0) and (p.stdout.strip() == expected.strip())
        err = ""
        if p.returncode != 0:
            lines = [l for l in p.stderr.splitlines() if l.strip()]
            err = lines[-1] if lines else "runtime error"
        elif p.stdout.strip() != expected.strip():
            err = "got %r, expected %r" % (p.stdout.strip(), expected.strip())
    except subprocess.TimeoutExpired:
        ok = False; err = "timeout (>25 s)"
    if ok:
        npass += 1; summark += mark
    per.append({"pass": ok, "err": err, "mark": mark})
json.dump({"per": per, "npass": npass, "ntest": len(per), "summark": summark}, sys.stdout)
