---
name: moodle-troubleshooting
description: "Diagnose Moodle access failures and user issues via mdl_logstore_standard_log, enrollment checks, and quiz access rules (SEB, passwords, time windows)."
---

# Moodle Troubleshooting

Diagnose why a user can't access a quiz, why an LTI launch fails, or why access is blocked.

## Triggers

- "user can't access quiz"
- "quiz failed", "access denied", "prevented"
- "There are no users enrolled in this course or no users can access the quiz" (usersnone) when adding an override
- SEB / Safe Exam Browser issues
- "why was the user blocked"
- Any quiz access or enrollment mystery
- "copy quiz settings", "make this quiz match that one"
- "fix quiz settings", "rename quizzes", "update course content"

## Step 1: Find the RIGHT user record

**Pitfall: Duplicate usernames.** A name like "<test-user> LTITEST" may exist as multiple user records. Always disambiguate:

```php
$users = $DB->get_records_select('user', "firstname = '<test-user>' AND lastname = 'LTITEST'", [], 0, 'id, lastaccess, auth');
```

Pick the one with the **most recent `lastaccess`** — that's the active account. The stale one may have no enrollment and misleads diagnosis.

## Step 2: Check the activity log

The `mdl_logstore_standard_log` table is the single most useful source. The `other` column contains **JSON** with event-specific details — including the exact reason access was denied:

```php
$logs = $DB->get_records('logstore_standard_log', ['userid' => $userid, 'courseid' => $courseid], 'id DESC', '*', 0, 20);
foreach ($logs as $log) {
    echo "{$log->eventname} | action={$log->action} | objectid={$log->objectid} | other={$log->other}\n";
}
```

Key fields:
- `eventname` — fully qualified event class, e.g. `\quizaccess_seb\event\access_prevented`
- `action` — `prevented`, `attempted`, `submitted`, etc.
- `objecttable` / `objectid` — identifies the quiz, assignment, etc.
- `other` — **JSON blob** with the real reason (config key mismatch, password wrong, time not open)
- `contextinstanceid` — the `cmid` (course module instance) for the activity
- `ip` — **populated** in this installation (Moodle 5.x event log). Use it for IP-based checks (e.g. campus vs external) — no HTTP access-log report needed. Filter quiz events by `component = 'mod_quiz'`.

**Pitfalls:**
- **Filter by `component`, NOT `module`** — this table has a `component` column and no `module` column. `['module'=>'quiz']` in `get_records()` throws `Error reading from database`.
- **`$DB->get_table_columns()` does not exist** in this environment — use `$DB->get_columns('logstore_standard_log')` (returns objects with `->name`).
- **`timecreated`, not `timecreate`** — the timestamp column is named `timecreated`.

## Common access failure patterns

### SEB (Safe Exam Browser) — "Invalid SEB config key"

- Event: `\quizaccess_seb\event\access_prevented`
- `other` JSON contains: `{"reason":"Invalid SEB config key","savedconfigkey":"...","receivedconfigkey":null,...}`
- **Cause**: Student's SEB client has stale config that doesn't match Moodle's stored hash
- **Fix**: Student must re-download the `.seb` config file from the quiz page

### SEB — blank page after login, ZERO quiz events (2026-12-07: <test-user> LTITEST <uid>, Exam_<test> quiz <quizid>)

Signature in `mdl_logstore_standard_log`: repeated `core/loggedin` rows (user re-logging in because they see nothing) and then **no `mod_quiz/viewed` and no `quizaccess_seb/prevented` at all**. The quiz page is denied/failed at the SEB layer before Moodle logs any quiz event; inside Safe Exam Browser the error surface is a *blank* browser (SEB has no chrome to show it).

Diagnosis order:
1. **Quiz in SEB mode 3 (upload config) with no file** — the classic cause. `SELECT * FROM mdl_quizaccess_seb_quizsettings WHERE quizid=N` → mode=3 + `templateid=0`; then `SELECT filename,filesize FROM mdl_files WHERE contextid=<quiz cm context> AND component='core'` — **0 rows = broken**. `allowedbrowserexamkeys` may still hold STALE hashes from a .seb that was uploaded then deleted — misleading evidence that "a config exists". Fix: mode 2 + a working template (copy mode/template from the sibling live quiz — on course <cid>, Exam quiz <quizid> = mode 2 template 4 'urlfilter' works), or actually re-upload the .seb; then `moosh -n cache-clear`.
2. **Disambiguate the user first** — duplicate LTI test accounts exist (two "<test-user> LTITEST": <uid> vs <uid>). Pick the one with recent `core/loggedin` rows; check `auth`, `confirmed`, `suspended`, and enrolment (join via `mdl_enrol.courseid`).
3. **Compare with earlier attempts on the same quiz** — previous `quizaccess_seb/prevented` rows (here 3× from campus 175.159.x two weeks prior) prove the quiz has been failing key validation for a while, not a one-off client glitch.
4. **Rule out TLS** (macOS SEB is cert-picky): `echo | openssl s_client -connect <moodle-host>:443 -servername <moodle-host>` — a 3-cert Let's Encrypt chain + "Verify return code: 0" = not a cert problem.
5. **No web-server logs are readable inside this pod** (k8s sidecar captures them; /var/log only has apk.log) — you cannot read the failing URL or a PHP fatal from here; logstore + quiz SEB config state are the evidence.

### Quiz password
- Event: `\mod_quiz\event\access_prevented`
- `other` JSON: `{"reason":"Quiz password required",...}`
- **Fix**: Student needs the quiz password

### Time open/close
- Event: `\mod_quiz\event\access_prevented`
- `other` JSON: `{"reason":"Quiz has not opened yet",...}`
- **Fix**: Wait for `timeopen` or check group overrides

### "There are no users enrolled in this course or no users can access the quiz" when ADDING a quiz user override (2026-12-07: Exam_<test>, quiz <quizid>, course <cid>)

The message is misleading — the course has plenty of enrolments. Source: `mod/quiz/classes/form/edit_override_form.php`. When creating a **user** override the form builds the user dropdown from: enrolled users holding `mod/quiz:attempt`, **EXCLUDING anyone who already has an override on this quiz** (`LEFT JOIN quiz_overrides ... WHERE existingoverride.id IS NULL`), then **filtered through the CM's availability conditions** (`core_availability\info_module::filter_user_list`). If that yields an empty list it throws `usersnone`.

Worked diagnosis (fast, all read-only):
1. `SELECT id, name, course FROM mdl_quiz WHERE name = '<quiz>'` → quiz id.
2. Find the CM: `SELECT cm.id, cm.availability FROM mdl_course_modules cm WHERE cm.instance = <quizid> AND cm.module = 17` (17 = quiz module id) — read the availability JSON. Here it was a **profile condition** `{"type":"profile","sf":"email","op":"isequalto","v":"<staff-email>"}` (a leftover ELTI test restriction).
3. `SELECT id, userid, groupid FROM mdl_quiz_overrides WHERE quiz = <quizid>` — the single user matching the profile condition **already had a user override**, so the filtered candidate list was empty → error.
4. Verify that user is enrolled + unsuspended + has the student role (join `mdl_user_enrolments` → `mdl_enrol.courseid`, level-50 role assignment).

Fix / workarounds:
- **Editing** an existing override is unaffected (the user is frozen in the form, no re-query) — point the user to the Edit link for that row.
- To **add** another user override: temporarily remove/loosen the CM availability condition (Edit quiz → Restrict access), add the override, restore it. Or add via direct `quiz_overrides` insert (house workflow: list changes → confirm → `moosh -n cache-clear`).
- Always **flag a leftover profile/restrict-access test condition** on a live exam quiz — it locks out every other enrolled student (here all but the one ELTI test account).
- Same `usersnone`-style check exists in assign/lesson override forms — the availability + existing-override interaction is the same class.

### "User X changed their email / profile" when it should be locked
- **LTI-provisioned users bypass the Prohibit.** The LTI 1.3 auth plugin (`auth/lti/auth.php` `update_user_account()`, called on **every launch**) force-writes email from the launch JWT as **system actor 0** (`user_updated` with `userid=<uid>`), no capability check. A `moodle/user:editownprofile` Prohibit does NOT stop this.
- Diagnosis order: (1) verify the Prohibit via `has_capability('moodle/user:editownprofile', \context_user::instance($uid), $user, false)` in the PHP bootstrap — do NOT conclude "lock missing" from an empty `mdl_role_capabilities` row for bare `user/editownprofile` (the stored string has the `moodle/user:` prefix; bare string matches 0 rows); (2) confirm no `user_updated` with the student as **actor** (proves no self-edit); (3) a system-actor (`userid=<uid>`) `user_updated` right after an LTI launch = the sync, not a person.
- **Fix is platform-side** (correct the email on the LTI tool) or patching `auth/lti` to stop overwriting email on existing accounts. Full worked case: `moodle-mcp-db-query` → `references/logstore-user-field-audit.md`.

## Step 3: Check activity-level access restrictions

Three layers can block access to a quiz (check ALL before concluding):

1. **`groupmode`/`groupingid`** on `mdl_course_modules` — `groupmode=1` + non-zero `groupingid` means only group members can access
2. **`availability` JSON** on `mdl_course_modules` — a value like `{"op":"&","c":[{"type":"grouping","id":5}]}` restricts access to members of that grouping, EVEN IF `groupmode=0`. This is independent of groupmode. Clear with `SET availability=NULL`.
3. **Quiz-level settings** — `timeopen`/`timeclose`, `password`, SEB config, overrides

```php
$cm = $DB->get_record('course_modules', ['id' => $cmid]);
echo "groupmode={$cm->groupmode}, groupingid={$cm->groupingid}\n";
echo "availability=" . ($cm->availability ?? 'NULL') . "\n";
```

## Step 4: Verify enrollment

```php
$enrols = $DB->get_records('enrol', ['courseid' => $courseid]);
foreach ($enrols as $en) {
    $ues = $DB->get_records('user_enrolments', ['enrolid' => $en->id, 'userid' => $userid, 'status' => 0]);
    if ($ues) { echo "ENROLLED via {$en->enrol}\n"; }
}
```

No enrollment → no access, regardless of quiz settings.

**Pitfall (hit 2026-12-07):** `mdl_user_enrolments` has **NO `courseid` column** here (`id,status,enrolid,userid,timestart,timeend,modifierid,timecreated,timemodified`) — the course lives on `mdl_enrol.courseid`; always join `ue.enrolid = e.id`. Also `core_course\modinfo::is_uservisible()` does NOT exist in this build — don't use it for visibility checks in a bare bootstrap.

## Common quiz settings pitfalls

- **Compare ALL `review*` fields** — there are more than the commonly-checked `reviewattempt`/`reviewcorrectness`/`reviewgeneralfeedback`. Fields like `reviewmaxmarks`, `reviewmarks`, `reviewrightanswer`, and `reviewspecificfeedback` are often missed.
- **Never copy `timeopen`/`timeclose` timestamps blindly** from old quizzes — they will be stale dates from a previous semester. Set to `0` (always open) unless specific times are needed.
- **Always purge cache** after any DB change before telling the user it's done: `cd /var/www/html/public && moosh -n cache-clear`.
- **`$DB->get_records('quiz_overrides', ...)` can fail** with "Error reading from database" in CLI bootstrap. Workaround: fetch all with `get_records('quiz_overrides')` (no filter) and filter in PHP.

## Course content management

When bulk-renaming or updating course content (labels, quiz titles, contact info):

1. Find the records first (iterate `course_modules` + the specific mod table).
2. Apply changes via `$DB->set_field()` or `$DB->update_record()`.
3. **Always purge cache** afterward — applies to ALL DB changes, not just structural ones.
4. Use `trim(strip_tags($label->intro))` to inspect label content without formatting noise.

## Lab/lecture schedule reference

Lab and lecture section assignments are stored in the Obsidian vault at `/var/www/moodledata/.hermes/obsidian-vault/<coursecode>.Weekly.Lab.Schedule.md`. Always consult this file when updating course Contact labels or CE-Quiz group overrides — it is the source of truth for section-to-lecturer mapping.

## Audit what an admin changed around a remembered date (e.g. "I tested SEB config ~Oct 12")

1. Resolve the admin's uid (this deployment: <staff-email> = <uid>; their LTI logins show `username: enrol_lti…` in the event's `other` JSON — same person).
2. **The recalled date is often off by days** — search a ±3–4 day window and report the date actually found ("the 12th was read-only; the SEB template testing is logged 14 Oct").
3. Isolate admin writes: `WHERE userid=<uid> AND crud IN ('c','u','d')`. Without the crud filter, `%seb%`/`%access%` eventname filters return 1000+ student-side `access_prevented` rows that bury the real actions.
4. Known admin event names: SEB template toggles/deletes = `\quizaccess_seb\event\template_enabled|template_disabled|template_deleted`; quiz/CM saves = `mod_quiz` `course_module_updated`; settings = `\core\event\config_*`.
5. **A day of all `*_viewed` events (crud 'r') = read-only inspection — say so explicitly.**
6. **Verify end state, don't just report events:** list current `mdl_quizaccess_seb_template` rows (stock = main/demo/urlfilter) and current `mdl_quiz_overrides` rows to confirm test artifacts were cleaned up and no test override survived.

## PHP bootstrap

```php
<?php
define('CLI_SCRIPT', TRUE);
$_SERVER['REQUEST_URI'] = '/';
$_SERVER['SCRIPT_NAME'] = '/admin/cli/check.php';
require_once('/var/www/html/config.php');
// $DB is now available
?>
```

Write to `/tmp/<name>.php` and run `php /tmp/<name>.php 2>&1`.

## Wiki group visibility / "page looks empty" (2026-11-23, Project Presentation Page)

- **`groupmode=2` (visible groups) = EVERY student can view EVERY group's wiki** (only `mod/wiki:viewpage` required, per `mod/wiki/locallib.php::wiki_user_can_view`). "Students can't see other groups' work" under visible groups is NEVER a permission problem — the wiki UI only ever shows the *selected* group's subwiki; students must switch group in the top Group dropdown and reopen the activity (no "list all groups" screen exists). `groupmode=1` (separate) = subwiki-group members only (or `mod/wiki:managewiki` / `moodle/site:accessallgroups`).
- **The Group dropdown lists only groups the student is a member of AND that are in the activity's grouping** — a single-entry dropdown for a student with one project group in the grouping is correct behaviour, not a bug. (Seeing other groups like m1/C01 means a different activity without the grouping, or stale cache.)
- **After changing groupmode/groupingid, `moosh -n cache-clear` is mandatory** — students keep the old behaviour until Moodle cache AND their browser refresh.
- **"Page looks empty" ≠ data loss.** The landing page = wiki's `firstpagetitle` matched against page titles in the subwiki (`wiki_get_first_page`) — a group whose work lives on a differently-titled page (e.g. '项目' vs 'Project') lands on an empty page while the content sits right next to it. Full recipe (this build's wiki schema, per-group landing-page scan, admin-vs-student render byte-compare, where wiki files live): `references/wiki-empty-page-diagnosis.md`.

## See also

- `moodle-db-access` — general DB query patterns and table reference
- `moodle-cequiz-management` — CE-Quiz timing and group overrides
