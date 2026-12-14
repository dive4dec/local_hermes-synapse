---
name: <coursecode>-communications-drafting
description: "Draft the user's recurring external communications — student emails, management/department memos & proposals, course announcements, and replies to external staff (<Student-F>, SDS, SEN office). Encodes the user's standing, verification-first rules, per-document formats, and tone preferences (factual, no accusation, list-then-confirm, bullet lists not tables). Use for 'draft an email/memo/announcement', 'reply to X', 'propose Y to management', 'invite students to...'."
---

# <coursecode> communications drafting (emails, memos, proposals, announcements)

Recurring class of work: the user is constantly producing formal communications —
student-facing emails, replies to external staff (e.g. <Student-F> CHONG on assessment
schedules), memos/proposals to management (<Student>, SEN office), and course
announcements. The user drafts the core argument in chat; I verify every number,
name, and date against the live sources, then produce a complete, send-ready
text. Deliverable = the polished text in chat, with a short list of what was
verified and what the user must confirm. Do NOT send/post anything without
explicit confirmation (memory rule: list the exact changes, wait for confirmation).

## User's standing (cite where it adds weight)

- Dr. <Instructor-Name> (CSC/CSLab), teaches <coursecode>; signs "Best regards, Chung".
- **Pool member of the Academic Conduct Committee.**
- Has run **computerized exams since the COVID-19 period** (most recently an
  exam for **close to 700 students**) — cite this standing in integrity/
  arrangement memos as the source of risk observations (it converts generic
  claims into experience-based ones).
- Author of `sliveshow` (JupyterLab→slides, PyPI) and the TALE 2026 CE-Quiz
  paper; teaches agentic coding in <coursecode>.

## Pre-draft verification (always, before finalizing any doc)

1. **Names of students** → live DB (`mdl_user`), not the flyer/email/chat
   spelling. Flyers have typos: e.g. guest-lecture flyer printed AHMEDANI's
   first name as "Ayan"; DB says **Alyan** (verified 2026-11-02). Use the DB
   spelling and flag the flyer discrepancy to the user. If a name doesn't match
   any enrolled user (e.g. <Student> — not in the roster), keep the flyer
   spelling and say so in the verification notes.
2. **Numbers** (scores, percentages, ranks, dates, counts) → live DB, same
   session. Never reuse a number from an earlier draft without re-checking.
   Rank queries: count attempts with higher `sumgrades`.
3. **Event details** (date/time/venue/speakers) → the user's attached flyer is
   authoritative for the event; read it via vision, don't guess.
4. **Assessment schedules** → the `moodle-mcp-db-query` skill's
   "in-class assessments before <date>" recipe (E-Quiz = 7-day window;
   CE-Quiz = 45 min supervised; exclude other-semester rows).
5. Report the verification as a short bullet list AFTER the draft ("I verified
   X from the course records; I kept your wording on Y — be ready to defend
   the framing").

## Document formats (user-confirmed)

### Management memo / proposal (docx or plain text)
- Header block: **To / Cc / From / Date / Re** — put the addressee's title and
  email in the To line (e.g. "Dr. <Student> Larry (Head of School of Data
  Science) — <staff-email>").
- Sections: 1 Purpose & Proposal/Recommendation (one-paragraph ask + the
  concrete action needed, e.g. "book the separate venue and schedule the
  dedicated invigilator in advance"), 2 the arrangement/mechanics, 3 evidence
  (specific named case studies, not aggregates alone), 4 risks of deviating,
  5 the ask restated.
- Close with a small italic data note: what was verified against which records
  and when, and who the named students are for (internal review only).
- **Language register:** to a School Head it is a *proposal* ("It is therefore
  proposed that…"), to an office it may be a *recommendation*. Match the
  addressee; when the addressee changed mid-session (department → <Student>),
  update To/Cc, section titles, and the register in one pass.
- Build docx with `/var/www/moodledata/.hermes/venv/bin/python` (has
  python-docx; no system python3). Keep a builder script in /tmp so re-renders
  after corrections are one command.

### SEN exam arrangement (content that got corrected TWICE — do not re-derive)
- SEN computerized exams: **SEPARATE venue** on **wired department lab PCs** +
  **dedicated invigilator** + **iPad/own-phone magnification-only** (no screen
  recording — recording would leak questions to make-up sitters; the make-up
  must hold a consistent difficulty level). Details + the three defense grounds
  (network stability wired vs WiFi; security — phone photos / AI processes /
  SEB-bypass packages; privacy — custom patches only enforceable on managed
  PCs) live in `moodle-quiz-time-window-sen`.
- Evidence pattern the user wants: a **per-student worked example with
  per-question timings** (e.g. <Student-A> CHEN: >70 min on the one unsolved
  question vs 2–14 min on solved ones → the extension buys problem-solving
  time, not vision-compensation time — reading overhead would spread
  uniformly). Include one strong second case (<Student-C>: top-quartile) and **no
  other SEN students** (user: "other SEN students need not be mentioned").

### Course announcement (student-facing)
- **<coursecode> course pass mark = 30%** (user-confirmed 2026-11-21) — "no students failed" is accurate at the 30% line (verify the minimum against it); do NOT assert it against 40/50% lines without checking.
- **Aggregate-results announcements** ("grades released — average X%, no one failed"): compute the stats live from the DB in-session (best-attempt-per-user `MAX(sumgrades)` over `mdl_quiz_attempts`; % = best / quiz-question-max — recipe in `moodle-mcp-db-query` pitfall 36). Show **average + standard deviation + high/low** as labeled bullet lines (not a table) — the user wants the SD in the summary, not just a bucket list (2026-11-21). **Always check the distribution's TAIL against the headline claim AND keep the tail visible in the published text:** the <coursecode> midterm (2026-11-21) averaged 79.2% (SD 14.5), 9 students <50%, 2 <40%, min exactly 30.0%. A first draft whose bucket list stopped at "40–49%" hid the sub-50% students and the user asked "why are the statistics not shown" — the bucket/tail list must extend down to the pass line, and the approved published form was an explicit line: "9 students scored below 50%, but all are safely above the pass line". If the data contradicts the headline claim, flag it with the exact count below each threshold and let the user choose wording (keep / soften / drop) BEFORE posting. Test accounts (<test-user> LTITEST <uid>) may or may not still have rows — re-verify exclusions each run, don't assume from a previous session.
- **Grade-release structure (2026-11-21, confirmed):** praise → stats (avg, SD, high, low, sub-50% tail line) → best wishes for the final exam with a **mock-exams reminder** (user chose "attempt the mock exams" over a plain date line; exam date/time from `mdl_quiz.timeopen`, e.g. 10 Dec) → agentic coding: watch the **video of last lecture** for presentation details + **Project assignment deadline** reminder (pull due date from `mdl_assign.duedate`) → course feedback: thank for the survey + the user's exact pointer to their preliminary feedback (when the user supplies a specific sentence, use it verbatim, e.g. "You can see my preliminary feedback on your survey responses in last lecture.") + **complete the LOQ** + survey stays open the coming week.
- Bold one-line event title; who/what/when/where bullets (Date / Time / Venue);
  a numbered list of the sessions with speaker (surname in caps per roster
  convention) + one-line description; a "no prior experience needed, everyone
  welcome" line if open; "flyer attached" pointer; sign "Best regards, Chung".
- **Audience line:** when the user says "everyone is welcome" with a capacity
  caveat, the approved wording is "Everyone is welcome, but **seats are limited
  — first-come-first-served**."
- **Exam-reminder announcement (day-before, 2026-12-09 final-exam draft):** structure = exam date/time (from `mdl_quiz.timeopen`/`timelimit`) → a bullet list of what to **bring** (student ID card; blank papers; university-approved calculator) AND what is **NOT provided** (no blank sheets, pens, or pencils — bring what you need) → the "do not leave forbidden devices (mobile phones) on the desk or in your pocket" line → the "report issues IMMEDIATELY — technical or suspected cheating — because it's very difficult/impossible to investigate after the exam" line (user's standing integrity message; keep the *why*) → **best wishes** → a clearly separated **good-news** section. Good news this term: the TBL/CE-Quiz approach was **presented at TALE 2026 with very good feedback** and will be an **invited talk at the <Student> & Learning Expo (15 Dec), "Project Maieutic: Students as Co-Creators"**, with the user's expo / presentations / registration (free, Qualtrics) links supplied verbatim. Draft it, then wait for explicit confirm before posting.
- **Best wishes vs boilerplate:** "best wishes" for an exam is **content the user explicitly asks for** ("send my best wishes to students") — keep it as a warm one- or two-sentence close (e.g. "You have done the work — read each question carefully and trust your preparation. You've got this.") EVEN on a forum announcement. The forum-announcement rule to drop greeting/sign-off boilerplate ("Hi all"/"Best regards") does NOT apply to user-requested warmth — do not strip the best-wishes sentence.
- End by asking the user: (a) audience scope (course-only vs open), (b) whether
  to post to course announcements with the flyer attached — confirm before
  posting.
- **Posting (after confirmation):** "<coursecode> and the other course" = post the
  SAME post + attachment to BOTH live Announcements forums: course <cid> (forum 2,
  cmid=<qbank-cmid>) and course 2 (forum 1, cmid=<qbank-cmid>), author = user 494. Full recipe
  (insert + file attachment API + notification event) = `moodle-forum-management`
  skill, "Creating a NEW announcement" section (verified 2026-11-04).

### Reply to external staff
- Answer the literal request first (their table/list of facts), then the
  user's own argument paragraphs — the user typically supplies the core
  wording in the prompt; keep it nearly verbatim, only fixing facts.
- Causality caveat stays: "a single assessment should not by itself be taken
  as conclusive evidence of causality" — the user always includes it; don't
  drop it.
- When the user adds context mid-draft (TBL helpers 7–8 per CE-Quiz, group
  collaboration, lecture sampling to deter AI misuse, E-Quiz ≈2% / CE-Quiz
  ≈0.5% of the grade, high CE-Quiz attendance despite small marks, TBL
  colliding with the SEN isolation recommendation, helpers/staff unavailable
  for extra hours), weave it into a clearly headed section rather than
  appending it.

### Group email (visible recipients) — only on explicit request
Default student email = **per-recipient private** (one message each; never leak addresses). **When the user explicitly says "send a group email so the students can see each other's addresses"** (e.g. a re-formed project group that must coordinate), switch to a **single message with ALL addresses in the `To:` header** (one `RCPT TO:<addr>` per address before DATA) so recipients see one another and Reply-All works. Address them by first names in the body. If the user wants an ongoing-comms pointer, include the **Moodle messaging docs link exactly as the user gives it** — the pod's `curl` to docs.moodle.org 403s, so never guess the URL (e.g. `https://docs.moodle.org/503/en/Messaging`). Still: draft, show From/To/Subject/body, and wait for explicit confirm. (2026-11-14, project group 11, 3 recipients, one `250 accepted`.)

## Tone rules (user-corrected preferences)

- Factual, **no accusation without decisive evidence**; no technical internals
  in student-facing text.
- **Softening choice for sensitive addressees:** "stands in some tension with"
  not "contradicts" when describing TBL vs the SEN isolation recommendation —
  firm but not defensive; the user accepted this and asked for the option to
  sharpen if wanted.
- In chat deliverables, present schedules as **labeled bullet lines, not
  markdown tables** (Matrix/email clients mangle tables) — but docx files CAN
  use real tables.
- Keep the user's own phrasing for their arguments; I correct facts and
  structure, not their rhetoric.

## Standing contacts (verified 2026-11-02, re-verify email before sending)

- **<Student>:** Dr. <Student> Larry — <staff-email>.
- **SEN counsellor (SDS):** Ms. <Student> (Carol Cheung) —
  <staff-email>, 3442 5248, R6039 BOC.
- Course/quiz id anchors and SEN group details: see `moodle-quiz-time-window-sen`
  and `moodle-mcp-db-query`.

## Pitfalls

- Don't re-ask the user for the SEN arrangement description — it has been
  corrected twice (own-laptop framing WRONG; same-venue-as-everyone WRONG;
  separate venue + wired lab PCs is RIGHT). Start from the
  `moodle-quiz-time-window-sen` section.
- `mdl_quiz_attempts` has no `maxgrade`; rank/% calcs need the quiz's 20-mark
  scale from `mdl_quiz_slots` (or the gradebook).
- Memory for user-profile facts is at capacity — put durable user-profile facts
  here or in an existing skill rather than forcing a memory write.
