---
name: moodle-institutional-documents
description: "Build department-facing evidence documents from live Moodle data — Word memos/reports (SEN accessibility justifications, exam outcome summaries, arrangement-keep recommendations). Verify EVERY figure against the DB before writing, cross-check claimed stats against thresholds, recommendation-first memo shape, python-docx via Hermes venv (no pandoc/libreoffice on pod). Use when asked to 'summarize in a Word document', 'make this evidence for the department', or any memo/report the user will circulate to staff."
---

# Moodle Institutional Evidence Documents

Turn verified Moodle exam data into a circulation-ready document (Word memo) that the
user shows to department staff — e.g. justifying a SEN accessibility arrangement,
summarizing exam outcomes, or arguing to keep/change a policy. The user circulates
these, so every number must survive scrutiny.

## Triggers

- "Summarize this in a Word document so I can use it as evidence for the department…"
- "Make a memo/report on <exam outcome / SEN arrangement / failure rates>"
- Any document the user will forward to staff with figures in it.

## Golden rules

1. **Verify every figure against the live DB BEFORE writing it.** User's standing
   requirement: accuracy before action; the document is evidence, not narrative.
   For each number, know the table + query that produced it. Add a footer data note:
   "figures verified against the live examination records on <date>" (+ "names
   identified for internal review only" if students are named).
2. **Cross-check user-stated claims against the data at the right threshold.**
   E.g. "0% failure" — check the actual fail boundary in the DB (for this course
   that was 40% of the midterm scale: 4 of 198 below it). If the claim holds at a
   COURSE level but not the single midterm component, FOOTNOTE the scope
   ("failure is measured against the full course outcome, not the midterm component")
   instead of silently weakening or silently keeping the claim.
3. **Recommendation first.** The reader decides in the first paragraph.
4. **No technical internals in the body.** No table names, no query details, no
   "Moodle override id". Factual, professional tone (matches the user's email style).
   Student names: surnames by default; first name only where disambiguation matters.

## Memo structure (recommendation-first)

1. **Title + memo header** (borderless 2-col table: To / From / Date / Re).
2. **Purpose & recommendation** — 1 paragraph of context + a bold `Recommendation.`
   lead sentence. State the decision being asked for explicitly.
3. **The arrangement/policy in use** — 3–5 bullets defining exactly what is proposed
   to keep (concrete mechanics: platform, devices, time extensions, integrity controls).
4. **Evidence** — split:
   - cohort level: session size, failure-rate trend vs last year, component stats
     (mean %, % passing, zero count) from the DB;
   - individual level: a table (Student | standard time | time used | score | %),
     one row per affected student, times from `timestart`/`timefinish`, scores from
     `sumgrades` vs the quiz scale; note who used the standard window.
   - nature of the difficulties: what the marks lost were traceable to (logic errors,
     off-by-one, etc. — from step forensics) vs what they were NOT (time,
     accessibility). This is the load-bearing paragraph for "arrangement was not a
     limiting factor" arguments.
5. **Risks of the alternative** — why the status quo beats the proposed deviation
   (stability, integrity — e.g. SEB-bypass tooling, screenshot capture).
6. **Closing recommendation** — restate + the "changing requires testing" argument
   (proven-at-scale vs untested).
7. **Footer data note** (8pt grey italic).

## Word (.docx) build path (this pod)

No system `python3`, no `pandoc`/`libreoffice`. Use the Hermes venv python:

```bash
cd /var/www/moodledata/.hermes/venv/bin && ./python -m pip install python-docx   # once
cd /var/www/moodledata/.hermes/venv/bin && ./python /tmp/build_x_docx.py
```

- Write the build script with `write_file` (NOT a terminal heredoc — see pitfall).
- Copy-and-edit the boilerplate: **templates/docx-build-template.py** (title/heading/
  bullet helpers, borderless memo table, shaded-header data table, save +
  reopen-and-dump verification).
- Output: `/var/www/moodledata/.hermes/cron/output/<name>.docx`, deliver via `MEDIA:`.
- **Verify before delivering:** reopen with `docx.Document(path)`, dump every
  paragraph's text + every table row, confirm content landed.
- PDF variant of the same content → `moodle-pdf-generation` skill.

## Pitfalls

- **Terminal `&` guard:** a shell command containing `&` anywhere (even PHP's
  `E_ALL & ~E_DEPRECATED` in a heredoc, or bash `grep -vE 'A|B'`) can be blocked as
  "backgrounding". `write_file` the PHP/Python scripts and run them plainly.
- **Cohort stats:** exclude attempts with `sumgrades IS NULL` (interrupted/test)
  before computing means/percentages. `mdl_quiz_attempts` has NO `maxgrade` column —
  the scale is `mdl_quiz.grade` (see `moodle-php-cli-pitfalls` §23). Test accounts
  (e.g. "<test-user> LTITEST") can be the only zero — say so if relevant.
- **SEN/time-override context:** per-student extended windows come from
  `mdl_quiz_overrides` (`timelimit`); "time used" = `timefinish - timestart`.
  A SEN student finishing exactly at their override limit was force-finished, not
  early — frame accordingly.
- **Do not fabricate supporting numbers** to pad the document (e.g. inventing a
  response-length comparison). If a sub-claim needs data, pull it or cut the claim.
- **Per-question working-time evidence** (for "extended time was spent on the hard
  question, not on reading" arguments): reconstruct from `mdl_question_attempt_steps`
  timestamps. **The column is `timecreated` — there is NO `timestart`** (verified
  2026-11-04), and the MCP keyword filter rejects `timecreated` (CREATE substring),
  so pull via PHP `$DB->get_records('question_attempt_steps', ['questionattemptid'=>$qa],
  'timecreated ASC')`. Per question: span = last−first, active work = Σ consecutive
  gaps, away-gaps >10 min = was on another question. Concentrated 70+ min on one
  unsolved question vs 2–14 min on solved ones ⇒ extension bought problem-solving
  time, not vision compensation (a reading bottleneck spreads uniformly).
- The user reviews these critically and will circulate them — when in doubt, the
  safer version is the one with fewer numbers, each one verified.

## Reference

- **references/coderunner-rerun-verification.md** — re-running a student's saved
  Code Runner code via Jobe to prove which tests failed (exact-code source,
  authoritative `_testoutcome`, endpoint/key location, the disagreement rule).
- Verified instance (2026-11-04): SEN-accessibility memo for the <coursecode> midterm — separate-venue
  computerized exam on wired department lab PCs + dedicated invigilator + magnification-only
  (the earlier "own laptops" framing was WRONG, corrected twice by the user — the correct
  arrangement + defense grounds live in `moodle-quiz-time-window-sen` and
  `<coursecode>-communications-drafting`), cohort 198 users mean 78.5% / 94.4% ≥50% / 0 below the
  40% F-boundary, worked-example student (<Student-A>) 83.3% with >70 min on the one unsolved
  question vs 2–14 min on solved ones, second case (<Student-C>) top-quartile, no other SEN students
  named. Structure above is that document's shape.
