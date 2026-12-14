---
name: moodle-forum-management
description: "Manage Moodle forum content: resolve forum URLs, copy discussions/posts between forums (e.g. FAQ sync between cloned courses), and verify a discussion actually renders in the listing. Verified recipe from 2026-08-23."
---

# Moodle Forum Content Management

Read, copy, and verify forum discussions/posts on <moodle-host> (Moodle 5.x). Primary use case: syncing FAQ-style posts between the parallel <coursecode> courses (<coursecode>=3 and <coursecode>=7), which each have their own CE-Quiz FAQ / Project FAQ forums that must be kept in sync when a course is cloned.

## Triggers

- "Copy this post/discussion to the other course's forum"
- Checking what a `mod/forum/discuss.php?d=N#pM` URL contains
- Verifying a forum change is visible in the UI listing (not just DB state)
- Any forum content maintenance between the parallel courses

## Tool landscape (current)

- **Reads:** `mcp__moodle_db__query` MCP tool (see `moodle-mcp-db-query` skill — mind its keyword filter: column names containing `created`/`deleted`/`timecreated` get rejected).
- **Writes:** PHP bootstrap scripts (see `moodle-db-access` skill). Note: that skill's "no general query tool exists" section is **outdated** — the MCP query tool exists and works; only its write guidance is authoritative.
- **Note:** `moodle-db-access` and `moodle-add-activity-via-db` are manually authored skills — do not patch them from curation passes; put forum-specific learnings here.

## Resolving a forum URL

`mod/forum/discuss.php?d=N#pM` → `N` = `mdl_forum_discussions.id`, `M` = `mdl_forum_posts.id`.

```sql
-- discussion + title + author
SELECT d.id, d.forum, d.name, d.userid, d.firstpost, d.timemodified,
       f.name AS forumname, f.course
FROM mdl_forum_discussions d
JOIN mdl_forum f ON f.id = d.forum WHERE d.id = N;

-- all posts in the discussion (skip `created`/`deleted` columns — keyword filter)
SELECT p.id, p.userid, p.subject, p.message, p.messageformat, p.messagetrust,
       u.firstname, u.lastname, u.email
FROM mdl_forum_posts p JOIN mdl_user u ON u.id = p.userid
WHERE p.discussion = N ORDER BY p.id;
```

## Schema quirks
- `mdl_forum_discussions.forum` (not `forumid`), `.name` is the title (no `subject` column); `mdl_forum_posts.discussion` (not `discussionid`), replies link via `.parent`.
- **Message format in THIS build (Moodle 5.x, verified 2026-11-04): use `messageformat=4` (FORMAT_MARKDOWN) for `**bold**` / links / lists / blockquotes. `messageformat=0` (FORMAT_MOODLE) renders them as LITERAL text (plain-text-ish, no `**` parsing — verified via `\core_external\util::format_text`: fmt0 → 0 `<strong>`; fmt4 → 12).** The working "Welcome" post (post 20) uses fmt=4. Old notes claiming "0 = markdown that renders bold" are wrong for this build. Note `\core_external\util::format_text()` returns `[html, warnings]` as an ARRAY — index [0] for the HTML. Class lives at `lib/external/classes/util.php` (not `lib/external/util.php`).
- **Forum post attachments: the visible attachments box reads filearea `attachment`** (see `mod_forum/classes/local/vaults/post_attachment.php`, `INCLUDE_DIRECTORIES=false`). Filearea `post` is for INLINE files referenced inside the message body — a file stored there with no in-body reference shows NOWHERE. So attach flyers via `$fs->create_file_from_string($filerecord, $content)` with `'filearea' => 'attachment'`, `'itemid' => $postid`, context = the forum CM's module context. `create_file_from_string($filerecord, $content)` takes a filerecord OBJECT (`contextid, component, filearea, itemid, filepool, filename='/name.ext', filepath='/', author, mimetype, filesize`) — NOT positional args, and `add_file_from_path()` / `create_file_from_pathstring()` do not exist in this build. The `/` directory row in mdl_files is normal and hidden (INCLUDE_DIRECTORIES=false).

## Copying a discussion+post to another forum (verified 2026-08-23)

PHP bootstrap + `$DB->insert_record()`:

1. Read source discussion + `$DB->get_records('forum_posts', ['discussion' => $srcid, 'deleted' => 0])`. Sanity-check: for a single-post FAQ, exactly 1 root post and `d.firstpost` == that post's id.
2. Insert `forum_discussions`: `course, forum (target), name, firstpost=0, userid, groupid (copy from source; -1 = all users), assessed=1, timemodified=time(), usermodified=$author, timestart=0, timeend=0, pinned=0, timelocked=0`.
3. Insert `forum_posts`: `discussion=$newdiscid, parent=0, userid, created=time(), modified=time(), mailed=0, subject, message, messageformat, messagetrust, attachment, totalscore=0, mailnow=0, deleted=0, privatereplyto=0`. Copy `message`/`messageformat`/`messagetrust` byte-for-byte (markdown `<kbd>`, bold etc. carry over fine).
4. `$DB->set_field('forum_discussions', 'firstpost', $newpostid, ['id' => $newdiscid])` — **mandatory**; with `firstpost=0` the discussion is silently absent from the listing.
5. Round-trip verify in the same script: re-fetch discussion + its firstpost post, compare `message` string-identical to source; print both new ids and the resulting URL (`/mod/forum/discuss.php?d=$newdiscid`).
6. `cd /var/www/html/public && moosh -n cache-clear` (site rule: after every DB write).

## Creating a NEW announcement in a `news` forum (verified 2026-10-13)

When the ask is "make an announcement" (not "copy this post"), post a brand-new discussion into the course **Announcements** `news` forum. Same two-table insert as the copy recipe, but authored fresh:

1. **Pick the right news forum + CM.** There are several same-named "Announcements" forums on course <cid> (cmids 103, 196, 201, 667 — the live one is cmid **103**, section 19, `type=news`, forum id **2**). Confirm with recent-post recency / which CM is on the main course page.
2. Insert `forum_discussions`: `course, forum=<forumid>, name=<title>, userid=<author>, groupid=0, assessed=1, timemodified=time(), usermodified=<author>, timestart=time(), timeend=0, pinned=0, timelocked=0, firstpost=0`.
3. Insert `forum_posts`: `discussion=<newdiscid>, parent=0, userid, created=time(), modified=0, mailed=0, subject=<title> (SAME as the discussion name — REQUIRED), message=<body>, messageformat=4 (Markdown — see schema quirks; 0 renders markdown literally), messagetrust=1` (teacher-authored = trusted), `attachment='', totalscore=0, mailnow=1, deleted=0`.
   ⚠️ **The post's `subject` must be populated, not `''`** (user correction 2026-10-13: a post created with `subject=''` was reported as "missing the required subject field" and needed a follow-up `set_field` fix). A news-forum post carries the title in BOTH `forum_discussions.name` AND `forum_posts.subject`.
   ⚠️ **Markdown lists need a BLANK LINE before the first item** (fmt=4, hit on 2026-11-18). `To prepare, please:\n1. **Watch**…` renders the `1.`/`2.` as LITERAL text inside the previous `<p>` (render check: `<ol>`=0, `<li>`=0) even though bold/italic are fine. Put the intro line, a blank line, then the numbered items → proper `<ol>`+`<li>`. On list-bearing posts, count `<ol>`/`<li>` and literal `"1. "` in the render check, not just `<strong>`/`**`.
4. `$DB->set_field('forum_discussions','firstpost',$postid,['id'=>$discid])` — mandatory, same as copy.
5. Trigger `\mod_forum\event\discussion_created` so subscribers get the email — **exact working invocation verified 2026-11-04**: the context MUST be the **module context** (`context_module::instance($forumCmid)` — a course context fatals "Context level must be CONTEXT_MODULE") and `other.forumid` MUST be set (else fatals "The 'forumid' value must be set in other"):
   `\mod_forum\event\discussion_created::create(['objectid'=>$discid, 'context'=>context_module::instance($cmid), 'relateduserid'=>$author, 'other'=>['forumid'=>$forumid,'groupid'=>$disc->groupid,'assessed'=>$disc->assessed,'mailnow'=>1,'mailed'=>0,'forum'=>$forumid,'postid'=>$postid]])`.
   **Do NOT call `cache_helper::purge_by_criteria(...)` — that method does not exist in this build** (fatals `Call to undefined method core_cache\helper::purge_by_criteria()`). Just `moosh -n cache-clear`.
6. Verify via the page-SQL join in the "Verifying" section (it's the top post). Note: in this build **`mdl_forum_discussions` has NO `coursemodules`/`numreplies`/`sawall`/`subscription`/`timecreated`/`timemodified2` columns** — do not insert them.
7. Flag to the user that other same-named "Announcements" forums exist and offer to mirror if wanted. For dual-course posting (e.g. "<coursecode> and the other course") the two live Announcements forums are <coursecode> (course <cid>) forum **2** (cmid=<qbank-cmid>) and <coursecode> (course 2) forum **1** (cmid=<qbank-cmid>) — post identical content + same attachment to both (verified 2026-11-04 guest-lecture announcement).
8. **For GRADE/STATS announcements, verify every number against the live DB first** (mean, SD, highest, lowest, counts below thresholds — excluding test accounts like <test-user> LTITEST <uid>) and reconcile any "no students failed" claim against the **pass line the user defines** — on course <cid> pass = **30%**, so a 30.0% score is NOT a fail (a first draft assumed a 40–50% boundary; user corrected: "Pass means 30% or above"). User's preferred stats shape: a compact summary — average + **standard deviation** + highest + lowest + "N students below X%, all above the pass line" — rather than a full band table (asked for SD instead of buckets on the midterm announcement, 2026-11-23). If you do list bands, list them ALL the way down to the pass line — an earlier draft that stopped at the "40–49%" bucket silently hid the sub-50% students.

### Attaching a file to a forum post (verified 2026-11-04 — flyer on 2 announcement posts)

Use `file_storage::create_file_from_string($filerecord, $content)` — it takes a **filerecord object**, NOT positional args. Passing `(string)$pathname, $content, $ctxid, 'mod_forum', ...` positionally makes it treat the string as the filerecord and it fatals **"Invalid contextid"** at `lib/filestorage/file_storage.php:1399`. `add_file_from_path()` and `create_file_from_pathstring()` do **not exist** in this build.

**Filearea is the whole ballgame (fixed the wrong one 2026-11-07):** for a file to appear in the visible "Attachments" box use **`'filearea' => 'attachment'`** (see `mod_forum/classes/local/vaults/post_attachment.php`, `INCLUDE_DIRECTORIES=false`). Filearea `post` is for INLINE files referenced inside the message body — a file stored there with no in-body reference **shows nowhere** (this is exactly the bug: flyer attached to `post`, user reported "not attached"). A generic fix script (render-verify included) is in `scripts/fix_post_attachments.php`.

```php
$ctx = context_module::instance($forumCmid); // works even when course_modules.contextid IS NULL
$fs  = get_file_storage();
$fs->delete_area_files($ctx->id, 'mod_forum', 'attachment', $postid); // idempotent; clear strays first
$rec = (object)[
    'contextid' => $ctx->id, 'component' => 'mod_forum', 'filearea' => 'attachment',
    'itemid' => $postid, 'filepool' => 0,
    'filename' => '/flyer.png', 'filepath' => '/', 'author' => $author,
    'license' => null, 'mimetype' => 'image/png', 'filesize' => strlen($content),
];
$fs->create_file_from_string($rec, file_get_contents($path));
```

- `filename` needs the leading `/`. Verify: `mdl_files` row with `component='mod_forum', filearea='attachment', itemid=$postid` + `$fs->get_area_files($ctx->id, ...)`. The extra `/` directory row in `mdl_files` is normal and hidden by the loader.
- **Failed mid-script posts leave partial rows behind.** Before re-posting, find and delete them: `SELECT d.id, d.forum, d.firstpost FROM mdl_forum_discussions d WHERE d.forum IN (...) AND d.timemodified > time()-300`, then `$DB->delete_records('forum_posts', ['discussion'=>$d])` + `$DB->delete_records('forum_discussions', ['id'=>$d])` (+ check the file area for strays).
- PHP single-quoted strings do NOT interpret `\uXXXX` — a title written `'\<uid>'` stored a literal `\<uid>` in the DB. Use a real em-dash character (or a heredoc) in titles/body.

Author: on course <cid> the instructor is **user 494 (<Instructor-Name>, <staff-email>)** — not user 2 (that's a different site-admin identity used for old FAQ posts). Use 494 for his announcements so they're in his name. **Format (user preference, 2026-11-18):** announcement bodies carry NO greeting and NO sign-off — the title in the forum listing is enough; a "Hi all / Best regards, Dr. <Instructor-Name>" was struck on request. (Emails to students keep the greeting/signature — this applies to forum announcements only.) **Exception:** user-requested "best wishes" for an exam is body CONTENT to keep, not boilerplate to strip — see `<coursecode>-communications-drafting` exam-reminder structure (2026-12-09).

## Verifying a post's BODY actually renders (markdown not literal) — verified 2026-11-07

"markdown not rendered" reports = check `messageformat`, don't guess. Render the EXACT pipeline the page uses from a CLI bootstrap:

```php
require '/var/www/html/public/lib/external/classes/util.php'; // NOT lib/external/util.php (doesn't exist)
$USER = get_admin();
$res = \core_external\util::format_text($post->message, $post->messageformat,
    ['context' => $ctx, 'escape' => false, 'component' => 'mod_forum', 'fileitemid' => $postid]);
$html = is_array($res) ? $res[0] : $res; // RETURNS [html, warnings] — an ARRAY
// then: substr_count($html,'<strong'), substr_count($html,'**') (literal = broken), '<ol>', '<blockquote>'
```

Diagnosis pattern (this build, fmt 0 vs 4 on identical body): fmt=0 → 0 `<strong>`, 24 literal `**`; fmt=4 → 12 `<strong>`, 0 literal `**`. Fix = `$DB->set_field('forum_posts','messageformat',4,['id'=>$postid])` + cache-clear. Cross-check against a known-good post in the same forum (the "Welcome" post uses fmt=4).

## Verifying the discussion renders in the listing (the trap)

**Do NOT verify with `forum_get_discussions()` from a minimal CLI bootstrap.** Signature is `forum_get_discussions($cm, ...)` — it takes a **course_module**, not a forum record, and returns `[]` when `has_capability('mod/forum:viewdiscussion', $modcontext)` fails (no logged-in `$USER` in a bare bootstrap). Passing a forum row yields 0 rows, which looks like "not visible" but is a test artifact. (`login_as()` was not found in non-test code as of 2026-08-23 — re-check by code search before relying on either way.)

**Reliable check = the page's own SQL** (from `mod/forum/lib.php::forum_get_discussions()`, ~line 1724), run read-only via the MCP tool:

```sql
SELECT d.id, d.name, d.firstpost, p.id AS postid, p.userid
FROM mdl_forum_discussions d
JOIN mdl_forum_posts p ON p.discussion = d.id
WHERE d.forum = <forumid> AND p.parent = 0
ORDER BY d.id;
```

New discussion present ⇒ it renders. Group mode is the only extra filter on top of this join: check `mdl_course_modules.groupmode`/`groupingid` for the forum's CM; with `groupmode = 0` the join result is exactly what the UI shows. This satisfies the user's "verify what the UI shows, not just DB state" bar without a web session.

## Checking which student posts need a reply ("anything I should answer in the forums?")

Recurring user request: review all course forums and surface student posts with no staff reply. Verified 2026-09-05 on <coursecode> (course <cid>).

1. List forums: `SELECT id, name, type FROM mdl_forum WHERE course = <cid>` — types: `news` (announcements, no reply workflow), `general`, `qanda` (live Q&A), `qa` (obsolete clone dregs).
2. Use the **PHP bootstrap** (the MCP query tool is blocked here: post `deleted`/`created` columns trip the keyword filter) and **always log in**: `global $USER; $USER = get_admin();` — a bare bootstrap hit swallowed "Error reading from database" on forum queries 2026-09-05.
3. **Staff set** = users with a course-level (contextlevel 50, instanceid=cid) role assignment `shortname != 'student'`, **PLUS site admins** — the site admin (user 2 "Admin User" here) typically has NO course role assignment; forgetting them makes the admin's own welcome post/discussion look like an unanswered "student post" (false positive observed 2026-09-05).
4. Per discussion: `$DB->get_records('forum_posts', ['discussion' => $d->id, 'deleted' => 0], 'created ASC')`, scan in order — track the last student post and whether any staff post follows it.
5. Classify before flagging (all of these trip a naive "no staff reply after last student post" check but need no reply):
   - Staff-started discussion threads (the user opened it; only flag if a *student question* is the final post).
   - `qanda` forum entries whose **starter is staff** — these are published FAQ answers, not student questions; "UNANSWERED" there means "nobody replied to your FAQ", not "a student is waiting".
   - Student-to-student threads (project group-mate finding, peer answers) — list them as "no teacher reply needed".
   - `news` forums — never flag.
6. For each genuinely flagged thread print the latest student post (`strip_tags`, squash whitespace, ~250 chars) so the user can decide without opening Moodle; give a one-line status for everything else.
7. Also report dead duplicate forums while you're there (course <cid> has three empty `qa`-type "CE-Quiz FAQ" forums, ids 7/8/10, beside the live `qanda` id 11) — the user may want them archived/deleted.

## Pitfalls

- **Post the user-confirmed text VERBATIM.** Once the user confirms a draft, that exact wording goes to the forum — do not "polish" it between confirmation and posting (2026-12-07 near-miss: the posting script contained a lightly reworded sentence and had to be patched back to the confirmed one before running). If you improved the wording, the improvement belongs in the DRAFT shown for confirmation, not in the confirmed text.
- **Do NOT use `forum_add_discussion()` / `forum_add_post()` from a minimal CLI bootstrap** — they fatal `dml_write_exception: Error writing to database` (the API path needs session/DB state a bare bootstrap doesn't have; hit 2026-11-23). The direct two-table `$DB->insert_record` recipe in "Creating a NEW announcement" is the verified working path — reuse it, don't fall back to the forum API.
- **Resolve the forum module id by name first — and beware colliding instance ids.** `mdl_course_modules` rows are per-ACTIVITY; a wrong `module` id with an `instance` value that collides with ANOTHER activity's instance id returns that other activity's CM (silent, no error — e.g. `module=17 (quiz) AND instance=2` on course <cid> returned **cmid=<qbank-cmid>, section 3** instead of the forum's **cmid=<qbank-cmid>, section 19**). Always start from `SELECT id FROM mdl_modules WHERE name='forum'` (id **8** on this site) and join on that. Also: **`mdl_course_modules` has NO `name` or `contextid` column** here — selecting either fatals "Unknown column".
- Multiple forums with the same name exist (<coursecode> has four "CE-Quiz FAQ" forums — ids 7, 8, 10, 11 — from clones). Always disambiguate by listing `mdl_forum WHERE course = <id>` and matching `type` (the live one is `qanda`, the dead clones are `qa`) and by which one the URL's CM points to.
- **`mdl_forum_discussions` has NO `created` column** — `$DB->get_records('forum_discussions', [...], 'created ASC')` fails with a swallowed "Error reading from database". Sort by `timemodified` (full columns: `id,course,forum,name,firstpost,userid,groupid,assessed,timemodified,usermodified,timestart,timeend,pinned,timelocked`).
- **Site admins have no course role assignments** — a staff set built purely from level-50 non-student role assignments misses the admin's own posts (see reply-check workflow step 3).
- `mdl_forum_subscriptions` has only `id, userid, forum, preference` — per-user-per-forum, no per-discussion subscription column to copy.
- Copy `usermodified` (not just `userid`) on the discussion row — the listing's "last posted by" JOIN uses it.
- FAQ posts in these courses are authored by user 2 (Dr Chan); keep `userid=<uid>` on copies so they stay in his authorship.
- When fixing wording in a post, update it in ALL courses that carry the copy — then `moosh -n cache-clear`.
