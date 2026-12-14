# Wiki "empty page" / group-visibility diagnosis

From the 2026-11-23 Project Presentation Page case (course <cid> = <coursecode>, cmid=<qbank-cmid>, wiki instance 2, grouping 25):
user set visible groups, students reported they can't see other groups' work and that some pages look empty.
Verdict: **no data loss** — (a) cache staleness after the groupmode change, (b) several groups genuinely had
empty landing pages, (c) one group's content was on a differently-titled page. All 29 pages were intact in the DB.

## Schema (Moodle 5.x, this stripped build — verify with SHOW COLUMNS, columns differ from stock)

- `mdl_wiki`: `id,course,name,intro,introformat,timecreated,timemodified,firstpagetitle,wikimode,defaultformat,forceformat,editbegin,editend`
  — NO `subpages`, NO `description` (the intro text is in `intro`; fmt 4 = Markdown).
- `mdl_wiki_subwikis`: one per (wiki, group). `groupid` < 0 = main/non-group subwiki. Group scoping lives HERE, not on pages.
- `mdl_wiki_pages`: `id,subwikiid,title,cachedcontent,timecreated,timemodified,timerendered,userid,pageviews,readonly` —
  pages are keyed by **`subwikiid`**, not `groupid`. `cachedcontent` is the stored HTML.
- `mdl_wiki_locks` exists (edit locks per page).
- **Wiki files** (images/videos/ipynb referenced as `@@PLUGINFILE@@/name` in the page): context = the **CM's module context**,
  `component='core'`, `filearea='attachments'`, `itemid = wiki_pages.id`. Check:
  `SELECT filename,filesize FROM mdl_files WHERE contextid=<cmctx> AND filearea='attachments' AND itemid=<pageid>`.
  **`mdl_files` column is `filepath`, NOT `pathname`** (stock Moodle uses `pathname`; this build renamed it — `SELECT pathname` fatals "Unknown column").
- `mdl_course_modules` here has NO `name`, NO `contextid`, NO `groupmodeforce` columns.
- `\core_external\util::format_text()` returns `[html, warnings]` — index `[0]`.

## Group-mode semantics (read from `mod/wiki/locallib.php::wiki_user_can_view`)

- NOGROUPS (0): collaborative = one wiki for the class; view capability only.
- SEPARATEGROUPS (1): members of the subwiki's group, OR `mod/wiki:managewiki` OR `moodle/site:accessallgroups`, + view.
- VISIBLEGROUPS (2): **"Everybody can read all wikis — only view capability needed"**. So under visible groups a
  student viewing another group's page is permitted; any blank screen is cache or a genuinely empty page.
- A bare CLI bootstrap: `require_once $CFG->dirroot . '/mod/wiki/locallib.php'` before calling any `wiki_get_*`.

## "Page looks empty" — run in this order (data is usually fine)

1. **Subwiki + page rows exist?**
   ```sql
   SELECT sw.id subid, sw.groupid, g.name,
          (SELECT COUNT(*) FROM mdl_wiki_pages p WHERE p.subwikiid=sw.id) npages,
          (SELECT MAX(p.timemodified) FROM mdl_wiki_pages p WHERE p.subwikiid=sw.id) lastmod
   FROM mdl_wiki_subwikis sw LEFT JOIN mdl_groups g ON g.id=sw.groupid
   WHERE sw.wikiid=<wikiid> ORDER BY sw.groupid;
   ```
   No subwiki → group never started; no pages → started but empty. Recent `lastmod` proves student edits are still in the DB.
2. **Landing-page mismatch** (the subtle one): `wiki_get_first_page()` resolves the landing page by matching the wiki's
   `firstpagetitle` (here 'Project') against page titles in the subwiki. A group whose real work is on a differently-titled
   page lands on an empty/new landing page while the content sits in the same subwiki. Scan EVERY group:
   for each subwiki resolve the first page, print its `cachedcontent` length + the other pages (title=chars);
   flag "lands empty but has content elsewhere" (title mismatch → tell the group to rename/add a 'Project' page or you fix the row)
   vs "no content at all" (group hasn't published → nudge them).
3. **Render through the real pipeline as BOTH admin and a non-member student, byte-compare:**
   ```php
   $res = \core_external\util::format_text($page->cachedcontent, FORMAT_HTML,
       ['context' => context_module::instance($cmid), 'component' => 'mod_wiki', 'fileitemid' => $page->id]);
   $html = is_array($res) ? $res[0] : $res;
   ```
   Identical bytes for admin vs a student outside the group ⇒ permissions are NOT stripping content ⇒
   the student's problem is stale browser cache (hard refresh / re-login). (Observed: diff = 0, 5,600+ chars of real HTML.)
4. **Referenced files exist?** `@@PLUGINFILE@@/x.mp4` → check the attachments filearea row for that page id (missing file =
   broken link/broken media, not an empty page). A 0-byte `/` directory row in `mdl_files` is normal.

## Fixing the "can't see other groups" UX (applied 2026-11-23)

1. Confirm the activity's `groupmode`/`groupingid` and that the grouping actually contains the project groups
   (`mdl_groupings_groups WHERE groupingid=N`).
2. `moosh -n cache-clear` after the groupmode change.
3. Append a Markdown bullet to `mdl_wiki.intro` (introformat=4) telling students: select the group in the Group dropdown,
   then click the activity name again to open that group's page. Idempotent guard: `strpos($intro, 'To browse another group')`.
4. Cache-clear again.

## General CLI pitfalls hit during this investigation

- `$DB->get_records_sql()` keys results by the **first SELECT column** — `$rows[0]` is usually null; use `array_values($rows)[0]` or `end($rows)`.
- `$DB->get_record('table', ['id'=>X], 'col1,col2')` (field list) fatals "Error reading from database" in this bootstrap style — use `get_records_sql` and extract.
- Stripped tables: when a SELECT dies with "Unknown column", `SHOW COLUMNS FROM {table}` first; don't retry variants blindly.
- `get_coursemodule_from_id()`/`wiki_get_*` need `require_course_login($course, true, $cm)` first in a bare bootstrap, or mysqli fatals on an array user.
