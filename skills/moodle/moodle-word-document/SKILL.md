---
name: moodle-word-document
description: "Build Word (.docx) deliverables — departmental memos, evidence/recommendation reports — from live-verified Moodle data using python-docx from the Hermes venv. Use when the user asks for a 'word document', 'docx', or a document for the department."
---

# Moodle → Word (.docx) Document Generation

Produce .docx deliverables (departmental memos, SEN/accessibility evidence reports, outcome summaries) from **live-verified** Moodle data, using python-docx run with the Hermes venv python.

## Triggers

- "summarize this in a word document", "make a docx", "evidence document", "for the department to consider/support"
- User wants verified figures (per-student times, scores, rankings, arrangement description) in a polished document for a third party

## Environment (verified 2026-11-02)

- No system `python3`/`pip` on the pod. The Hermes venv python has both:
  - Interpreter: `/var/www/moodledata/.hermes/venv/bin/python`
  - Install if missing: `cd /var/www/moodledata/.hermes/venv/bin && ./python -m pip install python-docx` (fast, works)
- Output: `/var/www/moodledata/.hermes/cron/output/<name>.docx`, delivered via `MEDIA:<absolute path>`.

## Workflow

1. **Verify EVERY figure against the live DB first** (moodle_db MCP or PHP bootstrap). No unverified number goes in the document — the user checks them. Typical figures: per-student score/time (`mdl_quiz_attempts` + `mdl_question_attempt_steps`), class mean/median/rank, cohort %. Rank queries: `SELECT (SELECT COUNT(*) FROM mdl_quiz_attempts WHERE quiz=N AND sumgrades > X)+1`.
2. **Write the builder script** to /tmp with `write_file` (NOT a shell heredoc — heredocs + `&&`/pipes trip the terminal guard and the docx build has many lines).
3. **Run** with the venv python.
4. **Read back and verify**: tiny python-docx script printing all non-empty paragraphs + every table's rows; check headings, table contents, order. The user demands accuracy before delivery — a broken/empty doc is worse than a late one.
5. Deliver via `MEDIA:`.

## python-docx essentials (verified recipes)

- Base style: `doc.styles['Normal'].font.name='Calibri'; font.size=Pt(11)`
- Heading: bold run + `.font.color.rgb=RGBColor(0x1F,0x3A,0x5F)`, size 13/11.5, space_before/after
- Bullets: `doc.add_paragraph(text, style='List Bullet')`
- Data table: `t.style='Light Grid Accent 1'`; header cell shading:
  ```python
  shd = OxmlElement('w:shd'); shd.set(qn('w:val'),'clear'); shd.set(qn('w:fill'),'1F3A5F')
  cell._tc.get_or_add_tcPr().append(shd)
  # header text: bold + RGBColor(0xFF,0xFF,0xFF)
  ```
- Borderless memo block (To/From/Date/Re): 2-col table + `w:tblBorders` element with all edges `val='none'` appended to `mt._tbl.tblPr`
- Data-note footer: Pt(8) italic grey (`RGBColor(0x55,0x55,0x55)`) run

## Document structure for an evidence/recommendation memo

1. Title + subtitle; To/From/Date/Re memo block
2. **Purpose and recommendation FIRST** — the ask up front, not buried at the end
3. Description of the current arrangement — **verify with the user before writing it**; never assume
4. Evidence: cohort stats, then **one or two named case studies in detail** (a per-question time table works well: Question | Working time | Result | Note)
5. Risks/costs of the alternative arrangement
6. Recommendation restated
7. Data-note footer: "figures verified against live examination records on <date>"

## User preferences (from the 2026-11-02 SEN-evidence session — corrections were made to v1)

- Lead with the recommendation; data supports the point, doesn't bury it.
- Detailed case study on ONE named student, not a roster of everyone — the user explicitly removed the other SEN students ("Other SEN students need not be mentioned"). A per-question time table (2–14 min on solved questions vs >70 min on one unsolved) is the strongest exhibit.
- **Time pattern is the argument**: extra time concentrated on a few hard questions = spent problem-solving, NOT compensating for impaired vision; a uniform per-question overhead would be the reading/access signature. State this contrast explicitly in the doc.
- Answer-length comparison (student code vs model code, comments stripped) supports "normal effort, no rushing" — full recipe in `references/attempt-timing-forensics.md` (per-question time decomposition, forced-finish detection, _testoutcome parsing, model-answer lookup, length comparison).
- Describe the arrangement EXACTLY as it operates. <coursecode> SEN (visually impaired) current arrangement: **same CSC lab PCs as all other students, in the same supervised environment; a dedicated invigilator assigned to help them see; iPad provided as backup for magnification; own phone/iPad allowed strictly for magnification only; screen recording prohibited** (rationale: recording would let the original questions leak to students who may sit the make-up, and the make-up must stay at a consistent difficulty). Do NOT write "own laptop in the exam" — that was v1 and was corrected. Re-verify with the user that this is still current before regenerating.
- If both "course-level failure rate" and "midterm component" numbers are quoted, footnote that they are different measures (0% course failure ≠ midterm component alone).

## Pitfalls

- No bare `pip` on PATH — always `venv/bin/python -m pip`.
- .docx tables are FINE (the Matrix-chat "no tables" rule does not apply inside documents — that rule is about chat rendering).
- Read-back verification is mandatory (step 4); python-docx saves silently even when content is wrong.
- Cross-check every number; a single unverified stat undermines the whole document's evidentiary purpose.
- Don't include people the user didn't ask for (v1 listed all five SEN students; user cut it to two).
