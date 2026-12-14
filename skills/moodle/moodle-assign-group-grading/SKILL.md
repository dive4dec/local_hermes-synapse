---
name: moodle-grade group submissions live via `mdl_assign_grades` (see gradebook SKILL.md)
description: "Batch-grade a Moodle assignment per group from a user-provided spreadsheet: scores via the real assign::save_grade() CLI path (rubric or simple grading) plus verbatim feedback comments, whole-group apply, no student notifications. Dry-run, per-group backups, hard-stop verification. Ask the user for all mapping/rule details — never assume."
---

# Moodle assign: batch per-group grading from a spreadsheet

## When to use
- Bulk-fill an assignment's group scores and/or feedback comments from an Excel / CSV / Google Sheet.
- Reconcile existing grades/comments against a spreadsheet (find mismatches).
- Verify or repair a teacher's manual group grading.

## Step 0 — Information to collect from the user (NEVER assume any of these)
Confirm ALL of the following before touching data; list them back to the user:
1. **Assignment**: course + activity (a `.../mod/assign/view.php?id=<N>` URL is best — `N` is the **course-module id**, not the assign id).
2. **Spreadsheet**: file path or public URL (Google Sheets: `curl -sL "https://docs.google.com/spreadsheets/d/<ID>/export?format=csv"`; requires "anyone with the link").
3. **Column mapping** — ask explicitly:
   - which column identifies the group, and how names are formatted (course prefix? `(Full)`-style suffixes?) → design a tolerant parser and REPORT every unparseable/ignored row,
   - which column(s) feed which grading criterion / grade component,
   - the **exact scoring rule per column** (e.g. "≥ 0.5 → 1", "> 0 → 1", letter → points). Each threshold must be stated by the user; different columns may have different rules,
   - criteria with a **fixed value not in the sheet** (and what the value is),
   - **which column is the feedback comment** (written verbatim; confirm other evaluation columns are NOT written).
4. **Grader identity**: which user id the entries should be saved under.
5. **UI options to replicate**: apply to entire group (yes/no); notify students (yes/no).
6. **Overwrite policy** for groups that already have grades/comments. Default: skip, report, and ask.
7. **Scope filters** (e.g. only rows for a given course prefix in a multi-course sheet).

## Step 1 — Read-only discovery (Moodle DB, prefix `mdl_`)
1. `mdl_assign` by id: `course`, `grademax`, `teamsubmission` (must be 1 for group grading), `grouping`.
2. Grading method: `mdl_grading_areas` where `contextid` = the CM's module context → `activemethod` is `rubric` or empty (simple).
   - Rubric: list `mdl_gradingform_rubric_criteria` (id, shortname/description) and `mdl_gradingform_rubric_levels` (id, `criterionid`, `score`) for the assignment's definition. **Build the criterion→level-id map at runtime; never hardcode ids** (they differ per assignment/definition).
3. Feedback plugin (usually `assignfeedback_comments`): one row per member, `grade` FK → that member's `mdl_assign_grades.id`.
4. Gradebook: `mdl_grade_items` where `itemmodule='assign' AND iteminstance=<assign id>` → item id (that is the `itemid` to check in `mdl_grade_grades`).
5. Groups: `mdl_groups` WHERE `courseid` = course AND `name LIKE 'group%'` (filter by course — group names collide across courses), members via `mdl_groups_members`.
6. Current state: per member `mdl_assign_grades.grade` (`-1` = ungraded), `grader`; existing `assignfeedback_comments`; active `grading_instances` (status 1) and filling sums.
7. Report to the user: expected grade per group (from sheet + rules) vs current state, before writing.

## Step 2 — Sheet → grades & comments
- Apply the user's per-column rules; group score = sum (≤ grademax).
- Comment text = the user-designated column **verbatim**.
- Plain text → HTML (matches the teacher's UI paste; verified byte-identical on Moodle 5.x):
  strip `\r`; split on blank line → one `<p>…</p>` per block; newlines inside a block → `<br />`; trim each line; `rtrim` the final newline.
- For comparisons, **normalize first**: strip tags, replace `<br />` with space, collapse whitespace, lowercase.

## Step 3 — Write via PHP CLI (drive the official code path; never hand-insert rows)
Bootstrap + shape (placeholders: `<ROOT>`, `$CM_ID`, `$COURSE_ID`, `$GRADER_UID`):
```php
define('CLI_SCRIPT', true); define('MOODLE_INTERNAL', true);
require('<ROOT>/config.php'); require_once('<ROOT>/lib/setup.php');
require_once($CFG->dirroot . '/mod/assign/locallib.php');

global $USER;
$USER = $DB->get_record('user', ['id' => $GRADER_UID], '*', MUST_EXIST);
$cm = get_coursemodule_from_id('assign', $CM_ID, $COURSE_ID, false, MUST_EXIST, true);
$assign = new assign(context_module::instance($cm->id), $cm, get_course($COURSE_ID));

$data = new stdClass();
$data->attemptnumber = 0;
$data->applytoall = 1;                  // whole group (per user)
$data->sendstudentnotifications = 0;    // no email (per user)

// RUBRIC — required shape (the #1 trap): criterionId => ['levelid' => N]
$data->advancedgrading = ['criteria' => [ /* $critId => ['levelid' => $levelId] */ ]];
// SIMPLE grading instead: $data->grade = <number>; omit advancedgrading.

// comment (assignfeedback_comments plugin)
$data->assignfeedbackcomments_editor = ['text' => $html, 'format' => FORMAT_HTML];
$data->assignfeedbackcomments = $html;
$data->assignfeedbackcommentsformat = FORMAT_HTML;

$assign->save_grade($firstMemberUid, $data);   // applytoall loops all members
```
Then `moosh -n cache-clear` (deployment equivalent) after the batch.

## Step 4 — Safety protocol (non-negotiable)
1. **Dry-run by default** (print per-group: score, comment length, member count); explicit `--commit` flag writes.
2. **Backup per group** before writing (JSON): `assign_grades`, `grade_grades` (item + course totals), `assignfeedback_comments` rows, `grading_instances` (raterid) + fillings. Store in a `/tmp/backups/` dir.
3. **Skip already-graded groups** unless the user said to overwrite.
4. **Per-group post-write verification** — abort the whole batch on any mismatch:
   `assign_grades.grade` == expected for every member; `grade_grades.rawgrade` synced; exactly ONE active (status=1) rubric instance per member with filling sum == expected; comment row count == member count.
5. **Idempotent resume**: after an interruption, re-running must safely skip completed groups.
6. **Final audit on an independent DB connection** (separate process/MCP), not the writer script: per group min==max (no mixed values), comments uniform.

## Step 5 — Reporting
List per group: expected vs written score, member count, backup path; plus the independent-audit result. Tell the user which group to spot-check in the UI (their eyes are the final check).

## Comment-only repair mode
If grades are right but comments are wrong: back up the `assignfeedback_comments` rows, then `UPDATE commenttext` (commentformat=1) on each row; no gradebook impact; cache-clear. Distinguish two kinds of "different":
- **Paraphrased/summarized text** (not from the sheet at all) → content error; confirm scope with user, then replace,
- **Editor artifacts** (UI doubles `"` to `""`, adds trailing `\r` per paragraph) → cosmetic; confirm with user before touching.

## Pitfalls (all hit live on a real multi-group batch)
- **Rubric formdata shape**: `['criteria' => [critId => ['levelid' => N]]]`. Passing `[critId => N]` makes validation fail **silently**: grade stays `-1`, comment still saves, an empty rubric instance is created. Symptom = N instances with NULL filling sums and all `-1.00000`.
- `get_coursemodule_from_id()` first numeric arg = **CM id** (the `id=` in the URL), not the assign instance id.
- This build has **no `set_current_user()`**; assign `global $USER` from `mdl_user` directly.
- **Re-running `save_grade` on already-graded members archives their instance (status 3) and creates a new active one.** After a botched run on a group that had NO pre-existing grading, you may delete the grader's `gradingform_rubric_fillings` + `grading_instances` rows (`itemid IN` the group's `assign_grades` ids) and re-run; never do this if other graders' data exists.
- `get_user_grade($uid, true, 0)` auto-creates `-1` rows for members lacking one (mirrors the UI — expected).
- **Sheet group names carry prefixes/suffixes** (course prefix, status suffixes like `(Full)`). Parse with an un-anchored regex like `/group(\d+)/` — an end-anchored pattern will silently drop many rows. Always print skipped rows.
- Read-only SQL proxies may reject column names containing blocked keywords (`timecreated`→CREATE, `needsupdate`→UPDATE); fall back to `SELECT *`.
- UI-saved HTML can legitimately differ from generated HTML by trailing `\r` and `""` vs `"` — normalize before declaring a mismatch.