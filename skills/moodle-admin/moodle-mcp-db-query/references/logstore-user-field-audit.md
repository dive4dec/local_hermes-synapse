# Auditing "when did user X change profile field Y"

Use for questions like *"when did <Student-B> Rhys change his email"*, *"who edited user X and when"*,
*"trace the history of user Y's profile"*. This is a `mdl_logstore_standard_log` investigation,
run read-only via `mcp__moodle_db__query`.

## Core query

```sql
-- Full event history for a user (their own actions + others acting on their account).
-- objectid = the affected user; userid = the actor (may be 0 = system).
SELECT * FROM mdl_logstore_standard_log
WHERE objecttable = 'user' AND objectid = <uid>
ORDER BY id DESC;
```

`SELECT *` is deliberate: `timecreated` is blocked from an explicit SELECT list and
`ORDER BY timecreated` is blocked (see SKILL.md pitfall 1) — `SELECT *` returns the timestamp
column anyway and `ORDER BY id DESC` gives chronological order without naming the blocked column.

Key columns (verified 2026-09-10; **there is NO `area` column** — that guess errors "Unknown column 'area'"):
`id, eventname, component, action, target, objecttable, objectid, crud, edulevel, contextid,
contextlevel, contextinstanceid, userid, courseid, relateduserid, anonymous, other, timecreated,
origin, ip, realuserid`.
- Event type lives in `eventname` (e.g. `\core\event\user_updated`, `user_loggedin`, `user_profile_viewed`, `user_created`) or the derived `component`/`action` pair (`core`/`updated`).
- `userid` = who performed the action; `userid=<uid>` = system/cron. `relateduserid` = the affected user on `user_updated`.
- Convert `timecreated` (unix epoch) to **HKT** for this site: `TZ=Asia/Hong_Kong date -d @<ts> '+%a %Y-%m-%d %H:%M:%S HKT'`.

## PHP-bootstrap alternative (reliable for per-user / actor-centric pulls)

The MCP `SELECT * … WHERE objecttable='user' AND objectid=<uid>` above catches events **targeting** the user. For **"everything this user did"** (actor-centric — e.g. their logins, quiz attempts, self-edits) the PHP bootstrap is cleaner, because `$DB->get_records()` accepts `userid` / `relateduserid` directly and `$DB->get_records_sql()` on the logstore **fails** with "Error reading from database" in this environment (the keyword filter + `timecreated` column bite it; the hash form does not):

```php
$actor  = $DB->get_records('logstore_standard_log', ['userid' => $uid]);         // events the user PERFORMED
$target = $DB->get_records('logstore_standard_log', ['relateduserid' => $uid]); // events done TO the user
// filter to a window in PHP: $r->timecreated >= time() - 7*86400; then usort by timecreated.
foreach ($actor as $r) {
    printf("%s | %s | ip=%s | other=%s\n",
        userdate($r->timecreated), $r->eventname, $r->ip, $r->other ?: '');
}
```

Notes from the 2026-09-10 run:
- `eventname` holds the FQCN (`\core\event\user_updated`, `\core\event\user_loggedin`, `\mod_quiz\event\attempt_updated`, …). For a readable history, **filter out quiz noise** (`\mod_quiz\event\attempt_updated` / `attempt_autosaved` / `attempt_submitted`) — a single quiz attempt is dozens of `attempt_updated` rows.
- `other` is a JSON string (may be the literal `null` for `user_updated` — see caveat below); `json_decode` it and print only the fields you care about.
- "Did the user self-edit?" = `user_updated` in `$actor` (student is the actor). **Zero rows = no self-edit.** The writer of a profile change appears in `$target` with its `userid` (actor). This actor/target split is the fastest way to separate a self-edit from a staff/system edit.

## The critical caveat: `other = null` on `user_updated`

Moodle's `\core\event\user_updated` fires **without** recording which field changed or the
before/after value — `other` is the literal string `null`. So **you cannot prove the exact
old→new value from the log.** You can only say *"the profile was edited at <time> by <actor>,"*
and bound the field change to a window around those events. State this limitation to the user
explicitly rather than implying you saw the diff.

(`user_profile_viewed` and `user_loggedin` events also carry no profile data — useful only for
timestamping who looked at / used the account.)

## ⚠️ #1 cause of "student changed their email": the LTI launch force-syncs email (verified 2026-09-10)

Before concluding a student self-edited, **rule out the LTI launch sync**. On this site
students are LTI-provisioned (`mdl_user.auth = 'lti'`), and **every LTI launch force-writes the
account's email** from the launch's `lis_person_contact_email_primary`, **as system actor 0,
with NO capability check** — so a `moodle/user:editownprofile = Prohibit` role setting does
**NOT** stop it. This is the usual reason a "locked" email reverts: Moodle isn't broken, the
platform is the source of truth and the sync is overwriting your manual fix on the student's
next launch.

**There are TWO distinct code paths — pick the right one by the user's username / plugin
table (verified 2026-09-10):**

- **LTI 1.3 (auth plugin):** username `enrol_lti_13_<sha1(iss_sub)>`.
  `auth/lti/auth.php` → `update_user_account()` (~lines 396–408) reads `$userdata['email']`,
  compares to the stored user, calls `user_update_user()` on any diff. Invoked from
  `auth/lti/login.php:77` and the auth flow on each launch.
- **Legacy LTI 1.1 (consumer / tool_provider):** username `enrol_lti<hash>` (**no** `_13_`
  marker). The culprit is `enrol/lti/classes/tool_provider.php` (~lines 243–285): it builds
  `$user->email = clean_field($this->user->email)` straight from the LTI **consumer** (Canvas)
  launch, and when the incoming record doesn't `user_match()` the stored DB user it calls
  `\user_update_user($user)` — overwriting email, running as **system** → logs as
  `user_updated` with `userid=<uid>`.

> Both fire **`user_updated` with `userid=<uid>`** at launch time, so the log looks identical —
> the discriminator is the **username prefix** and which LTI plugin table the account sits in:
> `enrol_lti_users` (columns `userid, toolid, consumerkey, sourceid`) = legacy LTI 1.1
> (consumer); `auth_lti_*` / `enrol_lti_lti2_*` / `enrol_lti_user_resource_link` = LTI 1.3.
> When you reach the "system-actor `user_updated` at a launch" conclusion, **name the specific
> path** (1.1 vs 1.3) so the fix targets the right file — the two fixes are in different
> plugins. Fix is the same in spirit for both: correct the email **platform-side** (the
> launch payload is the source of truth) or patch the plugin to stop overwriting email on
> **existing** accounts (only set email at account-creation). This is **systemic** — any LTI
> student whose platform email ≠ institutional email is affected, not just the one reported.

**Diagnosis recipe (this is the actual sequence that resolved the "<Student-B> changed his email" case):**
1. Confirm the Prohibit IS in effect — do NOT trust absence of a DB row. Run
   `has_capability('moodle/user:editownprofile', \context_user::instance($uid), $user, false)`
   in the PHP bootstrap; it returned **DENY** for the affected student even though the
   prohibition is stored on the `user` role (id 7) at system context, not on `student`.
   (Recall the prefix trap, SKILL.md pitfall 25 — querying the bare `user/editownprofile`
   matches 0 rows and *looks* like the Prohibit was never set.)
2. Prove the student did NOT self-edit: query `user_updated` where the student is the ACTOR
   (`userid = $uid`). **Zero rows = no self-edit.** In this case there were none.
3. Find the writer: `user_updated` where the student is the TARGET. The tell is **`userid=<uid>`
   (system)** firing right after an LTI launch (cross-check `user_loggedin`/`mod_lti`
   `course_module_viewed` events from a lab IP in the same window). That system row is the
   LTI sync, not a person.
4. Report honestly: the email came from the **platform's** record of the student, pushed at
   launch. It will **revert on the next launch** until the platform-side email is fixed or the
   plugin is patched to stop overwriting email on existing accounts (patch = only set email at
   account-creation, not on later launches). This is **systemic** — any LTI student whose
   platform email ≠ institutional email is affected, not just the one reported.

> ⚠️ The manually-authored `moodle-lock-profile-editing` skill's premise ("role capability
> Prohibit blocks email changes / is the only way") is **incomplete for LTI-provisioned users**
> and could not be auto-patched (not agent-created). The role Prohibit works for the **self-serve
> profile-edit path** but does **not** stop the LTI launch-time sync. When "locking" email on
> this site, expect the LTI sync to override it and address the platform side.

## Triangulating the actual value change

Since the log has no field diff, reconstruct the before/after from independent sources:

1. **LTI roster `eid`** — `mdl_ltigroups_roster.eid` is the external-synced institutional email (source of
   truth for the *current* account email). If the roster `eid` already held the new address well
   before the account existed, the new address was always the "right" one and the old value was stale.
   `userid` NULL = not yet launched LTI. (`timesynced`/`timecreated` give sync timing.)
2. **Forum / post bodies quoting the old value** — students often write their own address in a
   post. Search `mdl_forum_posts` (text col **`message`**, NOT `content` — verified 2026-09-10; `created`/`deleted` cols are keyword-blocked in WHERE, pitfall 1) for the user's old address; the
   post timestamps give a "was using the old value at time T" data point.
3. **Narrow the window:** the field change landed somewhere between the last evidence of the old
   value and the first evidence of the new value, i.e. around the `user_updated` events in that gap.
   The *first* `user_updated` after the last "old value" sighting is the prime suspect; a `userid=<uid>`
   (system) `user_updated` immediately after is usually the LTI re-sync picking up the change.

### Worked example (condensed, verified 2026-09-10 — "when did <Student-B> Rhys change email")

User found via name search (name is stored `firstname="<Student-B> Rhys"`, `lastname="TAM"` — search BOTH
orderings / fuzzy: `firstname LIKE '%Rhys%' OR lastname LIKE '%TAM%'` etc.; current account = `<staff-email>`, uid 618).

- Roster `eid = <staff-id>@...` present since 2026-08-24 (before the account existed) → new addr was the sync value all along.
- Account `user_created` 2026-08-30.
- Forum posts on 2026-09-02 ~02:00 HKT read *"send me an email (<staff-email>)"* → last sighting of the OLD value.
- `user_updated` by Dr. <Instructor-Name> (actor uid 494) 2026-09-02 05:56:45 HKT, then **system `user_updated` (uid 0) 06:19:32 HKT.**
- **Corrected conclusion (2026-09-10 follow-up):** the email is driven by the **LTI launch sync**. Note this specific case is the **legacy LTI 1.1** path, not 1.3: uid 618's username is `enrol_lti8fce…` (**no** `_13_`) and the account has a row in `mdl_enrol_lti_users` (`consumerkey = <coursecode>-eq`) — i.e. Canvas drives it through `enrol/lti/classes/tool_provider.php`, which overwrites email from the consumer launch as system actor 0. The `user_updated userid=<uid>` row at 06:19:32 (2s before <Student-B>'s `user_loggedin` from the same lab IP) is that sync. The manual edits (uid 494 = <Instructor-Name>, uid 495 = Chao Zhao) were staff "changing it back," but the launch-time sync re-asserts the platform's value on the student's next launch. Do NOT attribute the change to the student — there was **no** `user_updated` where the student was the actor. **Honesty bound:** because `other = null` on `user_updated`, the log does NOT contain the proton value itself — you can prove it was the sync (system actor + launch timing + IP + the only code path that behaves that way) but not the literal email string; the value comes from the reporter's observation, and confirming the platform-side source requires a debug log of the launch payload. The fix is platform-side (correct the email on the LTI tool/Canvas) or patching the plugin to not overwrite email on existing accounts; the role Prohibit on `moodle/user:editownprofile` does not affect this path.

## Searching the site for a specific email / identifier ("did you see X@y?")

Different question class than the audit above: the user supplies an address and wants to know
whether it exists on the site and where. Sweep these four, in this order:

```sql
-- 1) account fields (note: `alternatename` is keyword-blocked as "ALTER" — fetch via SELECT * if needed)
SELECT id, firstname, lastname, email, idnumber FROM mdl_user WHERE email LIKE '%<frag>%';
-- 2) forum post bodies (text col `message`) + discussion titles
SELECT id, discussion, userid, subject, LEFT(message, 600) AS snippet
FROM mdl_forum_posts WHERE message LIKE '%<frag>%';
SELECT * FROM mdl_forum_discussions WHERE name LIKE '%<frag>%';
-- 3) LTI roster (external-synced <institution> emails)
SELECT * FROM mdl_ltigroups_roster WHERE eid LIKE '%<frag>%';
```

Pitfalls from the 2026-09-10 session:
- **Substring false positives:** e.g. searching `aras` matches `skarassay2-c@...` — verify the
  match is the actual address, not a coincidental substring, before reporting a hit.
- `created`/`deleted` in `WHERE` are keyword-blocked (pitfall 1); don't add `AND deleted = 0`
  to the forum post query — just `SELECT *` and filter `deleted` client-side.
- Report absence clearly (which tables were searched) plus the closest real match with context
  (who/what it actually is), so the user can confirm whether they meant that.

## Pitfalls
- **Name storage is inconsistent** — a person's full name may be split across `firstname`/`lastname`
  in either order or crammed into `firstname` (e.g. "<Student-B> Rhys TAM"). Search all plausible splits
  and by email fragment, not just `lastname LIKE '<surname>'`.
- Don't conflate **actor** (`userid`) with **affected user** (`objectid`/`relateduserid`); a staff
  member editing a student's profile is logged with `userid=<staff>`, `objectid=<student>`.
- `timecreated` ordering is unreliable to query directly (blocked) — always `ORDER BY id`.
- If the guard blocks even `SELECT *` for some reason (it shouldn't), fall back to the PHP
  bootstrap (`moodle-db-access` skill) for that single query.
