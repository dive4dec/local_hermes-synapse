# Finding an existing Code Runner prototype ("where is my prototype?")

Addendum, 2026-11-23 (case: locating `python3_<coursecode>_prototype` on course <cid>). Complements
`coderunner-prototype-import` (which covers CREATING them; that skill's SKILL.md is manually
authored and cannot be extended from curation).

## Expect MULTIPLE same-named copies

A prototype often exists in several contexts: a legacy qbank activity, the current qbank activity,
and/or orphans from deleted activities. Observed on course <cid>: 3 copies — qids 4281 / 4282 / 10659,
each in a category named CR_PROTOTYPES at contexts 18 / 609 / 969; context 969 no longer exists
(orphaned). Code Runner resolves only the copy in a context returned by `prototype_contexts()`;
the rest are inert (safe to ignore or clean up — delete qco/qv/qbe/q rows, never touch the live copy).

List them all:

```sql
SELECT q.id, q.name, q.timecreated, qc.id AS catid, qc.name AS catname, qc.contextid,
       qv.status, qv.version, qbe.id AS entryid, qco.prototypetype, qco.coderunnertype
FROM mdl_question q
LEFT JOIN mdl_question_coderunner_options qco ON qco.questionid = q.id
LEFT JOIN mdl_question_versions qv ON qv.questionid = q.id
LEFT JOIN mdl_question_bank_entries qbe ON qbe.id = qv.questionbankentryid
LEFT JOIN mdl_question_categories qc ON qc.id = qbe.questioncategoryid
WHERE q.name = '<prototype name>';
```

## Which copy is LIVE for a course

The searched contexts (Moodle 5.x) are **module-level** (`contextlevel=70`) contexts of the course's
**qbank activity** CMs (the context's `instanceid` IS the cmid). Find them:

```sql
SELECT cm.id AS cmid, cm.instance FROM mdl_course_modules cm
JOIN mdl_modules m ON m.id = cm.module
WHERE cm.course = <cid> AND m.name = 'qbank';
```

then `SELECT id FROM mdl_context WHERE instanceid = <cmid> AND contextlevel = 70`.
Live prototype = the row whose `qc.contextid` matches. A `qc.contextid` with NO row in
`mdl_context` = orphaned from a deleted activity.

Build quirks hit while mapping:
- `mdl_course_modules` has **no `name` column** here — identify activities via module type + instance table.
- `qtype_coderunner` is **not autoloaded** in a bare CLI bootstrap — `require_once $CFG->dirroot .
  '/question/type/coderunner/questiontype.php';` before reflection / `get_prototype()`
  (else "Class qtype_coderunner does not exist"). `moosh php-eval` autoloads fine.

## Where students see (or don't see) it

`prototypetype=2` (the course-prototype convention here) = found by Code Runner but **hidden from the
question bank UI**. So "where is it?" = course Question Bank activity → CR_PROTOTYPES category —
the row exists but is intentionally invisible. To make it editable in the UI:
`UPDATE mdl_question_coderunner_options SET prototypetype=1 WHERE questionid=<live qid>`
+ `moosh -n cache-clear`.
