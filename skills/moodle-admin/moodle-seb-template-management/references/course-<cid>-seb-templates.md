# Course <cid> (<coursecode>) SEB templates & the 2026-09-14 URL-filter standardization

## SEB templates on the site (mdl_quizaccess_seb_template)

| id | name | content notes |
|----|------|---------------|
| 1 | main | base SEB ruleset, no URL filtering |
| 2 | demo | used only by Demo CE-Quiz (quiz <quizid>) |
| 4 | urlfilter | `URLFilterEnable = true` + 15 allowed-domain rules: OPT_CPP, **OPT_Mentor**, cppmanlite, <coursecode>-eq Moodle paths, Canvas/Okta/SAML/auth, IamSmart. Superset of "main" — only differences are the URL-filter block |

## 2026-09-14 change (confirmed by user, Option A)

All 21 template-mode quizzes switched `templateid` 1 → 4 **and** `allowuserquitseb` → 1
(to match CE-Quiz 1 exactly). Before/after:

- **Changed (21):** quiz ids 38 Exam, 39 Exam (makeup), 41 Mock Exam (25A), 47 Midterm,
  48 Midterm (makeup), 49 Mock Midterm (25A), 50 Mock Midterm (24A), 51 Mock Midterm (23A),
  52 Mock Midterm (22A), 53 Mock Midterm (21A), 54 Mock Midterm (20A), 60 CE-Quiz 2,
  62 CE-Quiz 3, 64 CE-Quiz 4, 66 CE-Quiz 5, 68 CE-Quiz 6, 70 CE-Quiz 7, 72 CE-Quiz 8,
  74 CE-Quiz 9, 75 Mock Midterm (25B), 76 Mock Exam (25B).
  16 of the 21 had `allowuserquitseb` NULL before → they gain the SEB quit button now.
- **Unchanged:** 58 CE-Quiz 1 (already template 4 + allowquit 1 = the reference),
  229 Quiz for testing SEB (already template 4), 56 Demo CE-Quiz (template 2),
  all E-Quizzes (no SEB: no `quizaccess_seb_quizsettings` row / not template mode).

## Verification snapshot (post-change)

- Every one of the 23 template-4 quizzes: generated plist has `URLFilterEnable = true`,
  15 `expression` rules, per-quiz `startURL`, `allowQuit = true`.
- DB cross-check: `COUNT(*)` with `templateid = 4 AND requiresafeexambrowser = 2` in
  course <cid> = 23, all with `allowuserquitseb = 1`.
- Caches purged: `quizaccess_seb/{config,configkey,quizsettings}` + `moosh -n cache-clear`.

## Useful queries

```sql
-- every SEB quiz in course <cid> with its template + override flags
SELECT q.id, q.name, qs.templateid, t.name AS tpl,
       qs.requiresafeexambrowser, qs.allowuserquitseb, qs.cmid
FROM mdl_quiz q
JOIN mdl_course c ON c.id = q.course
LEFT JOIN mdl_quizaccess_seb_quizsettings qs ON qs.quizid = q.id
LEFT JOIN mdl_quizaccess_seb_template t ON t.id = qs.templateid
WHERE c.id = 3 AND qs.quizid IS NOT NULL;

-- the actual template XML (it is plain plist text)
SELECT id, name, content FROM mdl_quizaccess_seb_template;
```
