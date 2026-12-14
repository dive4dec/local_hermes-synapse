# <coursecode> (course <cid>) gradebook snapshot — updated 2026-09-17

Observed state (re-probe before acting):

- Aggregation: category id=2 = `GRADE_AGGREGATE_SUM` (13 on this site = "Natural").
- Course item id=39: `grademax=1025` (raw-point display; 25b's course item id=1 shows /100 but its counted grademaxes also sum to 1020 — its /100 is a stale pre-recalc value, not an intentional scale). The /1025-vs-/100 discrepancy was flagged to the user 2026-08-27; the requested fix (change course-item `display` to GRADE_DISPLAY_TYPE_PERCENTAGE=2, no grade/weight changes) was listed in the change plan and was awaiting the user's GO — re-probe whether it was applied.
- **How the weights are honoured (verified in source, `grade_category.php` case GRADE_AGGREGATE_SUM):** items with `weightoverride=1` (Exam 40, Mock Exam (25B) 78, Midterm 49, Project 236) contribute their **absolute** `aggregationcoef2` fraction; the `weightoverride=0` items (all E-/CE-Quizzes) get auto-weights scaled to fill the remaining 1.0. That is why the UI "50/20/20/5/5" works despite the auto-weight mechanics. 25b does the same (Exam+Midterm weightoverride=1).
- **Weights now sum to exactly 1.0** (re-set since the earlier snapshot of 35.7%/14.3% that summed to 1.357):
  - Exam (quiz <quizid>) 0.5 — permanently hidden (`hidden=1`)
  - Midterm (quiz <quizid>) 0.2
  - E-Quiz 1–9 0.02222 each (= 0.2 total); CE-Quiz 1–9 0.00556 each (= 0.05 total)
  - Project (assign id=1) 0.05, `grademax=5`
  - All Mock exams/midterms 20A–25B and makeup quizzes: weight 0 (not counted).
  - Matches the welcome announcement: Exam 50%, Midterm 20%, E-Quizzes 20%, CE-Quizzes 5%, Project 5%.
- `hidden` timestamps on E/CE items = each quiz's close time (hide-until semantics; all visible by early Sept).
- Project: groups group00–group99 = ids 295–394 in grouping 25 "project"; registration via choicegroup id=1 (CM 662, section "Agentic Coding"). As of 2026-08-27 only group00 (id 295) had members — 5 LTI test users + <Instructor-Name> + Chao ZHAO (LTI/probing, not real student registrations).
- Enrolments: 7 active user_enrolments (staff/LTI accounts) as of 2026-08-27 — pre-semester.
- Open question flagged to user (no change made): course total /1025 vs 25b's /100 display.

## Quiz → grade item → scale map (verified 2026-09-17; re-probe before relying on it)

| Quiz | Quiz id | Grade item | `grademax` | Question-scale max | Window (HKT) |
|---|---|---|---|---|---|
| E-Quiz 1 | 57 | 59 | 80 | 22 (17 questions) | closed 17 Sep 00:00, no time limit |
| CE-Quiz 1 | 58 | 60 | 20 | 4 (4×1-mark Code Runner + 0-mark description) | 2700 s limit |
| E-Quiz 2 | 59 | 61 | 80 | 23 (17 questions) | no time limit |

- E-Quiz 1 distribution (186 finished students): 176 full / 10 partial / 5 zero (<Student-N> <uid>, <Student-N> <uid>, <Student-N> <uid>, <Student-N> <uid>, <Student-N> <uid>). Teacher <Staff-N> WEN (716) finished at 20.53/22, ungraded.
- CE-Quiz 1 distribution (201 finished students): 178 full (20/20), 23 partial, one outlier at 9.5/20. Teachers Chao ZHAO (495) and Yishuo ZHAO (721) finished ungraded (`novalue` rows exist).
- E-Quiz 2 distribution (96 finished students): 93 full (80/80); partials <Student-N> <uid> (59.5), <Student-N> <uid> (63.0), <Student-N> <uid> (63.7).
- Students carry THREE memberships each (C0x/CAx + T0x/TAx + groupNN) — group join fans out ×3.
