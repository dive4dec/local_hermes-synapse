# Verifying a mode-3 (upload-config) SEB exam — is the real .seb config correct?

Use when auditing a LIVE exam that runs SEB in **upload-config mode**
(`mdl_quizaccess_seb_quizsettings.requiresafeexambrowser = 3`). In this mode the
SEB behaviour is NOT in the DB row — it lives in an **uploaded `.seb` file**.
The DB row only records "mode 3 + which keys are allowed". The DB-row diff in
SKILL.md §1b is therefore INSUFFICIENT for a mode-3 exam: you must open the file
and verify `startURL`, the URL allow-list, and the lockdown switches.
(Mode 2 = template: behaviour comes from the `mdl_quizaccess_seb_template` row,
no file. Mode 1 = disabled.)

## 1. Locate the uploaded file — do NOT filter by `component='core'`

The file lives in `mdl_files` under the quiz CM context (contextlevel=70,
instanceid=cmid) but in `component='quizaccess_seb'`,
`filearea='filemanager_sebconfigfile'` — **NOT** `component='core'`. A
`WHERE contextid=$ctx AND component='core'` count returns 0 rows and will make
you falsely report "MODE-3 WITH NO UPLOADED FILE".

```php
$ctx = (int)$DB->get_field('context', 'id', ['contextlevel'=>70, 'instanceid'=>$cmid]);
$fs  = get_file_storage();
$files = $fs->get_area_files($ctx, 'quizaccess_seb', 'filemanager_sebconfigfile',
                             false, 'id', '', false);
foreach ($files as $f) file_put_contents('/tmp/exam_seb_file.seb', $f->get_content());
```
A plain bootstrap (`require config.php` + `lib/setup.php`) is enough — the
file-storage path does not fatal here. Confirm presence with
`SELECT id, filename, filesize, timecreated, status FROM mdl_files WHERE
contextid=$ctx AND filename != '.'` (a `quizaccess_seb` filearea row may sit
alongside unrelated `core` rows; the `.seb` filename is the tell).

## 2. The `.seb` is an Apple plist (XML) — not ZIP, not JSON

`file` magic is `3c3f786d` = `<?xml`. Do NOT try `zipfile` (`BadZipFile`) or
`json` (`not JSON`) — both throw. Parse with regex over the plist text; top-level
keys are `\n\t<key>NAME</key>` blocks followed by a typed value.

## 3. Verify these fields (regex over the plist text)

- **`startURL`** (lowercase) MUST equal the quiz's
  `https://<host>/<courseshortname>/mod/quiz/view.php?id=<cmid>`. A wrong
  startURL = SEB opens the wrong page.
- **`browserExamKey`** — in the Moodle flow this is **legitimately EMPTY** in the
  uploaded file. Moodle injects the runtime key at load; the allowed hashes live
  in the DB column `mdl_quizaccess_seb_quizsettings.allowedbrowserexamkeys`
  (newline-separated, typically 2). "File key is empty / doesn't match the
  allowed list" is a **FALSE ALARM** for the Moodle SEB flow — do NOT report it
  as broken. The related `examKeySalt` (base64) is present and fine.
- **`URLFilterRules`** → array of `{action, active, expression, regex}`. On this
  course the `action=1` entries are the allow-list: OPT_CPP, OPT_Mentor,
  cppmanlite (`dive4dec.github.io`), the course's `/mod/quiz/*`, plus Canvas/
  Okta/IAM SSO hosts (`canvas.<domain>`, `<domain>hk.instructure.com`,
  `auth.<domain>.edu.hk`, `login.okta.com`, `sso.canvaslms.com`,
  `<domain>hk-okta-iamssoproxy-prd.azurewebsites.net`, `apigw.iamsmart.gov.hk`,
  `ok12static.oktacdn.com`). Confirm the exam's own host + `/mod/quiz/*` is in
  the allow-list.
- **Lockdown switches** (`false`=locked, `true`=allowed — flag any `true` for an
  exam): `allowQuit`, `allowScreenCapture`, `allowScreenSharing`,
  `allowSwitchToApplications`, `allowVirtualMachine`, `enableJavaScript`,
  `allowDictation`, `allowSiri`, `allowDownloads`, `allowUploads`,
  `allowDeveloperConsole`, `allowApplicationLog`, `enablePrintScreen`,
  `enableAltTab`, `enableRightMouse` / `enableRightMouseMac`,
  `allowDisplayMirroring`, `allowStickyKeys`, `enableScreenProctoring`,
  `proctoringAIEnable`. A few are intentionally set for this course's OPT
  tooling — diff against the known-good sibling rather than hardcoding.

## 4. Cross-check against the known-good sibling

The owner keeps a hidden backup exam of the same content (e.g. quiz <quizid> "Exam"
↔ quiz <quizid> "Exam_original_no_BEK"). Sharing 100% of question-bank entries with
that sibling is EXPECTED, not a leak (see SKILL.md bug-pattern #6). Use the
sibling's SEB file as the diff baseline when one looks different.

## False alarms (do NOT report)
- "MODE-3 WITH NO UPLOADED FILE" from a `component='core'` file count — wrong
  filearea (correct: `quizaccess_seb` / `filemanager_sebconfigfile`).
- "SEB key doesn't match" when `browserExamKey` is empty in the file — the
  Moodle flow injects it; the allowed list is `allowedbrowserexamkeys` (DB).
- Treating the `.seb` as ZIP/JSON — it's plist XML.

## Schema notes (this build)
- `mdl_quizaccess_seb_quizsettings` has **no `savedconfigkey`** column
  (SELECT on it → "Unknown column"). It HAS `allowedbrowserexamkeys`
  (newline-separated hashes), `templateid`, `requiresafeexambrowser`,
  `allowuserquitseb`, `showsebtaskbar`, `muteonstartup`, `enableaudiocontrol`,
  `allowcapturecamera/microphone`, `expressionsallowed/blocked`,
  `regexallowed/blocked`, … (`SHOW COLUMNS` for the rest).
- `mdl_question_versions` cols = `id, questionbankentryid, version, questionid,
  status` — **no `timecreated`** (version-creation date is not stored).
- `mdl_question_usages` has **no `timecreated`** either — date a usage via the
  joined `mdl_question_attempts.timemodified`.
