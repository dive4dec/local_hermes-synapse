---
name: moodle-project-group-dispute
description: "Investigate a group-project free-rider / removal dispute on this Moodle and build a defensible documented contribution breakdown. Resolve who-joined-when from logstore group events, cross-check per-member activity + assessment consistency, state plainly what the platform CAN and CANNOT prove (files/authorship/messages), and frame the output as a proportional split rather than auto-removal. Use when a project instructor (e.g. Dr <Student>) Cc's the user on a 'remove X from our group' email, or the user asks for 'evidence' / 'a documented breakdown of each member's contributions' / 'when did they join the group'."
---

# Project-Group Dispute Investigation

The user (<staff-id> / <Instructor-Name>) is Cc'd by the project instructor on student
requests to remove a free-riding group member. The user needs **log/DB-backed
evidence**, not a restatement of the complaint. The recurring tension: the
complainant usually wants *removal*; the platform data often *does not* support
total non-participation, so the defensible output is a **proportional
contribution breakdown** (let marking reflect the split), NOT a clean removal.

> The user is a pool member of the Academic Conduct Committee and demands
> verification + accuracy before acting. Never assert a student is/wasn't a
> free-rider from the complaint alone — pull the data first.

## Triggers

- "remove X from the group", "free rider", "didn't contribute", "not responding"
- a forwarded email from the project instructor re: a project-group member
- "evidence that X contributed / didn't", "documented breakdown of contributions"
- "when did they join the group", "who joined when"

## Standard workflow (read-only; no writes for this class)

1. **Identify the group by NAME, not id.** Course-3 project groups are named
   `groupNN` (gid differs — e.g. "group91" = gid **386**). Resolve first:
   `SELECT id, name, courseid FROM mdl_groups WHERE name = '<groupNN>' AND courseid=$CID`.
   The number the user/emails say is the *name*, not the DB id.
2. **List members + their other groups:** `mdl_groups_members` join `mdl_user`
   (filter `u.deleted = 0`). Note each member's lab (LTI `assignments` JSON or the
   Lab `T0x`/`TA1` group) — different labs = less forced collaboration.
3. **Build the join timeline from the LOGSTORE** (see Schema gotchas — the
   membership table has no timestamps): `group_member_added` /
   `group_member_removed` events, filtered by `other LIKE '%\"groupid\":<gid>%'`
   or by the member's userid. This yields "founding pair joined in week 1; two
   others joined late in week 6" — the structural core of most complaints.
4. **Per-member activity in the project window:** daily non-view event counts from
   `mdl_logstore_standard_log` (courseid=$CID, the relevant date range) — a
   participation proxy. Show active-days and day-by-day counts.
5. **Assessment completion consistency** (the strongest counter-signal): pull ALL
   `mdl_quiz_attempts` per member (every CE-Quiz/E-Quiz + midterm) with a
   **DIRECT query** — `{quiz_attempts} JOIN {quiz} ON q.id=qa.quiz WHERE
   userid=...`, then tally by name prefix. ⚠️ Do NOT route this through
   `JOIN {course_modules} cm ON cm.instance=qa.quiz JOIN {modules} m` to filter
   by course — on this site that variant **silently drops rows** and produced a
   wrong "1/9, 0/9" completion table the user corrected. Report completion, not
   just scores. Also: all members usually keep up with the weekly workload (it's
   a course requirement done in lab) — so completion measures engagement, not
   project contribution; say so explicitly.
6. **Check the deliverable state:** `mdl_assign_submission` row + `mdl_files`
   (`component='mod_assign', filearea='submission'`). Often the group submission is
   still an **empty pre-created row (userid=<uid>, no files)** before the deadline →
   **no file, no authorship metadata exists yet.** Say so.
7. **Check group messages:** `\core\event\group_message_sent` in the logstore.
   On this site it is **usually absent** → the "we kept contacting him" claim
   cannot be verified from Moodle at all (it lives in the complainant's
   email/SMS/IM screenshots).
8. **Write the evidence, split by what supports vs refutes:** state plainly what
   the data *confirms* (e.g. founding pair vs late joiners), what it *does not
   support* (e.g. "absent free-rider" when logs show steady activity + every
   quiz done), and what it *cannot establish* (who wrote what). Then recommend the
   **documented proportional contribution breakdown** as the defensible path.

## Schema gotchas (verified on this site)

- **`mdl_groups_members` has NO `timecreated` column** (only `groupid`, `userid`).
  Selecting it → swallowed "Error reading from database". **Join times come ONLY
  from the logstore** `group_member_added`/`group_member_removed` events.
- **Bulk group import does not log per-student events.** The course's ~100
  project groups were created by the LTI roster import in early September (actors
  u0/u2/<uid>, no per-member `group_member_added`). Only *individual* self-joins /
  admin edits after that produce the events — so "no event for a member" does not
  mean "never in the group"; it often means "came in via the silent import".
  The self-join events that DO exist are the reliable late-join signal.
- **Project groups are named `groupNN`** and sit in the **project** grouping, NOT
  the Lab grouping. A student is in 3–4 groups at once (Lec + Lab + project +
  exam-mode group); don't confuse their Lab group for their project group.
- **`group_member_added` `other` is often just `{"component":"","itemid":0}`** —
  it does NOT carry the target groupid in some rows. Correlate by `userid` +
  timestamp + the group's membership change, not by parsing `other`.
- The **MCP `moodle_db` query tool keyword guard** blocks `timecreated`
  (contains CREATE), `deleted` (DELETE), and eventname literals containing
  UPDATE/CREATE (e.g. `group_member_added` is safe, but `attempt_updated` is not).
  For logstore joins with timestamps use the **PHP bootstrap** (`/tmp/*.php`) which
  has no such filter, or `SELECT *` / avoid the blocked tokens. See
  `moodle-mcp-db-query` for the full guard rules.

## What Moodle CAN and CANNOT prove (be explicit with the user)

- CAN: who is/was in the group and when they (individually) joined; daily
  platform activity; quiz/assessment completion + scores; whether the group file
  was ever uploaded.
- CANNOT: who wrote which code/docs (no file authorship until upload, and even
  then only uploader, not author); whether/how the members messaged each other
  (group messages not logged); the actual content of their email/SMS/IM.
- So a claim like "he only replied 6 days before the deadline" is **unverifiable
  here** — it rests on the complainant's screenshots, which are outside Moodle.

## After the evidence: the user decides (don't over-rule their standard)

The evidence is **advisory**. The user weighs their own criterion — e.g. "if the
group showed **sufficient effort to work with and assign tasks to the newcomers,
that is enough**" — and may proceed to removal even when the data doesn't prove
a *total* free-rider (absence/non-contact is not the same as disengaging from
the course). Present the data + the options; let them apply their standard.
Don't hard-argue against a criterion they've stated.

If the user acts (removes a member):
- **Verify the DB state before emailing it as fact.** Re-query
  `{groups_members} WHERE groupid=<gid>` (and the logstore `group_member_removed`
  event, which carries the acting userid + time). Membership can change between
  your check and the send — and a stale/contradictory membership read has bitten
  here, so run the member-list query TWICE if results look off.
- Emails for this class are **single-message, all-recipients-visible** (a group
  coordination matter, incl. the removed student) — same pattern as
  `email-student-group` project-coordination. Neutral, no DB internals, invite
  correction if there's a mistake/misunderstanding.

## Output shape (recommended)

A short evidence table per member: uid, lab, joined-when, active-days in window,
CE-Quiz + midterm completion. Then a two-column "supports / does-not-support"
and a "cannot verify" list. Conclude with the **defensible documented
contribution breakdown** (e.g. A/B/C carried the build; D enrolled + active but
limited contribution) and, if the user wants, offer to export it as a one-page
exhibit. For turning it into a Word memo / email to the instructor, hand off to
`moodle-institutional-documents` (doc) or `<coursecode>-communications-drafting` (tone).

## Worked example

See `resolve group membership live via `mdl_groups_members`` — the 2026-11 dispute (group91 / gid 386):
founding pair <Student-A>+<Student-B> (9 Sep), late joiners <Student-C> (25 Oct) + <Student-D> (28 Oct);
<Student-D> did every CE-Quiz and was active through 16 Nov, so the data did NOT prove a
total free-rider — but the user's "sufficient effort" standard was met by the
complainants' side and the user **executed the removal** (verified in DB first,
then sent the group email). Includes the corrected per-member quiz-completion
counts and the direct-query that the buggy course-join variant replaced.