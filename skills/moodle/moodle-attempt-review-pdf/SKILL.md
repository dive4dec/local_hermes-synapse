---
name: moodle-attempt-review-pdf
description: "Generate an instructor PDF reviewing ONE student's quiz attempt: per-question state/grade, per-test pass-fail with the exact mark-deduction reason, student's submitted code, and the author's solution. For 'generate the PDF of <student>'s attempt / show how their marks got deducted'."
---

# Moodle attempt-review PDF (attempt + grade breakdown + author solutions)

Deliverable: **"INSTRUCTOR COPY — ATTEMPT, GRADE BREAKDOWN + AUTHOR SOLUTIONS"**. For each
question: stem, a **grade breakdown** (per-test pass/fail table + why each mark was lost), the
student's submitted code (or "no code submitted"), and the author's solution.

Home of this class would be `moodle-pdf-generation` (HTML → dompdf), but that skill is
hub-installed/protected on this instance — so this skill is self-contained and reuses only its
dompdf install (`/var/www/moodledata/.hermes/lib/dompdf/vendor/autoload.php`).

## Triggers

- "Generate the PDF for the [quiz] attempt by <student>"
- "Show how their marks got deducted" / "add the details of the grades earned for each question"
- Any per-student attempt review that must pair the student's code with the reference solution.

## Prerequisites

- dompdf already installed via the `moodle-pdf-generation` skill's `scripts/install_deps.sh`
  (autoload at `/var/www/moodledata/.hermes/lib/dompdf/vendor/autoload.php`).
- PHP CLI bootstrap pattern (CLI_SCRIPT=TRUE, REQUEST_URI/SCRIPT_NAME set, require config.php,
  require weblib.php) — same as `moodle-pdf-generation`.
- Output to `/var/www/moodledata/.hermes/cron/output/<name>.pdf`, deliver via `MEDIA:`.

## Data paths (verified on this Moodle 5.x build, 2026-11)

- Attempt meta: `mdl_quiz_attempts` (`id`, `timestart`, `timefinish`, `sumgrades`, `uniqueid`). **NO `maxgrade` column here** — reading `$att->maxgrade` returns empty (it rendered a bare "· max" in the header, 2026-11-21). Attempt max = `mdl_quiz.grade` (midterm quiz <quizid> = 20).
- Slot→question map: `mdl_quiz_slots` → `mdl_question_references` (component 'mod_quiz', questionarea 'slot')
  → `mdl_question_bank_entries` → `mdl_question_versions` (max version) → `mdl_question` (see
  `moodle-mcp-db-query` pitfall 29 for the exact join).
- Per question: `mdl_question_attempts` WHERE `questionusageid = <attempt.uniqueid>` AND `slot`
  → `id`, `maxmark`, **`responsesummary` = the student's submitted code**.
- Final state + fraction: `SELECT state, fraction FROM mdl_question_attempt_steps WHERE
  questionattemptid=<qat id> ORDER BY sequencenumber DESC` (limit 1) →
  **use `end($rows)`, NOT `$rows[0]`** (see pitfall 1).
- **Per-question mark = fraction × maxmark.** Sanity check: the sum must equal
  `quiz_attempts.sumgrades`.
- **Per-test results are NOT reliable from the DB here** — first check
  `mdl_question_attempt_step_data` for a `_testoutcome` row (PHP-serialized per-test results,
  `moodle-mcp-db-query` pitfall 27); if absent/empty (common on final steps of this build),
  **re-run the code**: feed `responsesummary` + each row of `mdl_question_coderunner_tests`
  (`testcode`, `stdin`, `expected`, `mark`) through `scripts/cr_runtests.py` (venv python).
- Author's solution: `mdl_question_coderunner_options.answer` (raw code — do NOT format_text it).
- Skip info/generic slots (`maxmark = 0`, question name "Information").
- Stem rendering: `format_text($questiontext, $questiontextformat, ['noclean'=>true,'filter'=>false])`
  + LaTeX→Unicode conversion (the `fmt()`/`latex_to_html()` from the `moodle-pdf-generation`
  templates) — dompdf cannot run MathJax.
- States: `gradedright`, `gradedpartial` (fraction can be 0.0 with broken-but-submitted code),
  `notright`, `gaveup` (no code).

## Pitfalls

1. **`$DB->get_records_sql()` keys result rows by the FIRST selected column** — not `0`.
   `SELECT state, fraction ... LIMIT 1` → `$rows[0]` is null → every fraction silently reads 0.
   Symptom: the PDF "looks fine" (student code renders from a different lookup) but every score
   says 0 while `sumgrades` is non-zero. Use `end($rows)` or `reset($rows)`. This bit 2026-11-21
   (<test-user> LTITEST: 3/20 attempt rendered as 0/20).
2. **`mdl_question_attempts` has NO `sumgrades` / `status` columns** here — selecting them gives
   a swallowed "Error reading from database". Per-question max = `maxmark`; attempt total =
   `mdl_quiz_attempts.sumgrades`.
3. **Moodle `$DB` swallows SQL errors.** Diagnose with raw mysqli using `$CFG` credentials:
   `new mysqli($CFG->dbhost, $CFG->dbuser, $CFG->dbpass, $CFG->dbname)` — the real
   "Unknown column 'x'" appears there. (`moodle-mcp-db-query` pitfall 31.)
4. **Re-run fidelity:** the recorded final fraction is authoritative; re-running
   `responsesummary` can disagree (responsesummary may differ from the exact graded submission,
   and penalty regimes adjust the stored fraction). Present re-run results as "per-test detail"
   of the stored final submission; if the re-run total conflicts with the stored fraction, trust
   the stored fraction for the headline mark and note the re-run as diagnostic.
5. **Verify the PDF by text extraction, not eyes:** `pdftoppm`/poppler is NOT installed;
   `pypdf` IS pip-installable in the venv:
   `/var/www/moodledata/.hermes/venv/bin/pip install pypdf`, then
   `PdfReader(path).pages[i].extract_text()`. Check the Result line equals `sumgrades`.
6. **dompdf:** `display:table/table-cell` (not flex) for the question header row;
   `white-space:pre-wrap` on `pre.code` so long code wraps.

## References

- `references/attempt-review-template.md` — full working PHP generator (set
  `$quizid/$attemptid/$usageid/$uid` at top), incl. CSS and the grade-breakdown renderer.
- `scripts/cr_runtests.py` — stdin/stdout JSON harness that re-runs a Code Runner submission
  against its test cases and reports per-test pass/fail + exact failure (SyntaxError line /
  wrong output / timeout).
