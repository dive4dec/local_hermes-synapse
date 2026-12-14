---
name: moodle-quiz-time-window-sen
description: "SEN (special educational needs) accommodation for <coursecode> (course <cid>): per-student quiz time extensions + rest breaks, open/close time windows with a 15-min buffer, remote CE-Quiz arrangement, and the separate-venue exam setup. Use for any 'SEN', 'time extension', '<Student-A>/<Student-C>/<Student-D>/<Student-B>/<Student-E>', 'exam/midterm/CE-Quiz time', 'open/close the quiz for SEN', 'add a break', 'set the SEN time', or 'justify the SEN arrangement' request."
---

# SEN accommodation — <coursecode> (course <cid>)

Single source of truth for everything SEN-related on this course. Covers: the
roster + extensions, the rest-break rule, all quiz clocks (exam / midterm /
CE-Quiz), open/close windows, the remote CE-Quiz option, and the exam
arrangement. The SEN group is **s3 = group 395** (5 members).

## Roster + extensions (user-confirmed 2026-11-07)

| Student | uid | Extension | Rest break? |
|---|---|---|---|
| Wing Kit <Student-C> | 553 | **75%** (rec inconsistent — lists both 70% and 75%; the **longer 75% applies**) | **yes** |
| <Student-N> | <uid> | 75% | **yes** |
| Hamza <Student-D> | 600 | 75% | **NO — never** |
| <Student-N> | <uid> | 25% | **yes** |
| <Student-N> | <uid> | none | n/a — **standard limit fits; user said do NOT add an override** |

> ⚠️ <Student-C> was historically recorded at 70% (midterm rows say "70%"; old clocks
> 214m/107m/81.5m). As of 2026-11-07 the user settled it at **75%** (longer of the
> inconsistent recommendation). Do not revert to 70% or to the old numbers.

## Rest-break rule (SETTLED 2026-11-07 after 3 corrections — do not re-derive)

**break = 5 min × floor(extended_time / 45 min)**, where `extended_time =
base × (1 + extension)`, computed **before** adding the break, added **ON TOP**.
The break is a **per-student accommodation**, not derivable from the % —
**<Student-A> / <Student-B> / <Student-C> get it; <Student-D> never does.** Do NOT infer breaks from
`reason` text (older rows say "rest within" / "75min" that predate the rule).

## All quiz clocks (verified in DB 2026-11-07)

Base time → extended → +break → final (timelimit in s):

**Exam class — base 120 min (7200 s):** quiz <quizid> (Exam), 39 (makeup), 41 & 76 (Mock Exam 25A/25B)
- <Student-C> 210 +20 (4×5) = **230 min = 13800**
- <Student-A> 210 +20 (4×5) = **230 min = 13800**
- <Student-D> 210 +0 = **210 min = 12600**
- <Student-B> 150 +15 (3×5) = **165 min = 9900**

**Midterm class — base 60 min (3600 s):** quiz <quizid> (Midterm), 48 (makeup), 49–54 & 75 (Mock Midterms)
- <Student-C> 105 +10 (2×5) = **115 min = 6900**
- <Student-A> 105 +10 (2×5) = **115 min = 6900**
- <Student-D> 105 +0 = **105 min = 6300**
- <Student-B> 75 +5 (1×5) = **80 min = 4800**

**CE-Quiz class — base 45 min (2700 s):** quiz <quizid> (CE8), 74 (CE9) — see `moodle-cequiz-management` `arrange remote CE-Quiz live from `mdl_quiz_overrides` (per-student/user overrides)` for remote windows + email
- <Student-C> 78.75 +5 = **83 min 45 s = 5025**
- <Student-A> 78.75 +5 = **83 min 45 s = 5025**
- <Student-D> 78.75 +0 = **78 min 45 s = 4725**
- <Student-B> 56.25 +5 = **61 min 15 s = 3675**

`reason` field convention (mirrors the settled rule):
"SEN time extension for <Full Name> — SEN <N>% extension (SEN recommendation
inconsistent: 70% and 75%; longer 75% applies) [<Student-C> only]; <class> total
<final>min (<extended> + <break> rest: <n>×5 per 45min of extended time)".

## Open / close windows + 15-min buffer (user-confirmed 2026-10-27)

For a **fixed-window** sitting (midterm, final exam):
- **Quiz-level:** `timeopen` = official start; `timeclose` = official end **+ 15 min**.
- **SEN per student:** user-level override `timeclose` = start + **their own
  extended timelimit** + 15 min (e.g. 18:30 start + 115 min + 15 = 20:40).
- **SEN students with no timelimit override (<Student-E>):** NO change.
- Never touch SEN `timeopen` (everyone starts at the official start).
- Moodle auto-submits at min(start+limit, timeclose) — the buffer gives leeway to
  finish, never extra exam time. Mocks (0/0 unrestricted) need nothing.

## Procedure (read-only first, then list-then-confirm)

1. **MCP read:** `SELECT id, quiz, userid, timeopen, timeclose, timelimit, reason FROM mdl_quiz_overrides WHERE quiz=<id> AND userid IN (553,556,600,690)` + `SELECT id, name, timeopen, timeclose, timelimit FROM mdl_quiz WHERE id=<id>`. (0 = unrestricted.) **Re-resolve row ids live every time** — never reuse ids from an earlier dump (they are transposition-prone; 1169/1170 and 1151/1152 differ by 1 and sit on different quizzes).
2. **Compute timestamps** via PHP `new DateTime("YYYY-MM-DD HH:MM", new DateTimeZone("Asia/Hong_Kong"))->getTimestamp()` — never mental math, and **cross-check one computed epoch against a known DB row in the same window** before writing (a `timegm`/UTC slip is 8 h off).
3. **List the changes** (quiz row + per-student overrides with HKT times + the full arithmetic) and **WAIT for explicit confirmation.** The user always confirms before writes and may decline items.
4. **Apply via PHP CLI** `$DB->set_field(...)`. **GUARD every override write:** fetch the row by id, assert `(quiz, userid)` matches the expected pair (and the old `timelimit` if updating a clock) before writing — a transposed id once pointed at the makeup row; the assert caught it.
5. `cd /var/www/html/public && moosh -n cache-clear`.
6. **Verify with an independent MCP read** and report.

Guard shape:
```php
$row = $DB->get_record('quiz_overrides', ['id' => $id]);
if (!$row || (int)$row->quiz !== $QUIZ || (int)$row->userid !== $UID
    || (int)$row->timelimit !== $EXPECTED_OLD) { fwrite(STDERR,"ABORT id $id\n"); exit(1); }
$DB->set_field('quiz_overrides','timelimit',$NEW,['id'=>$id]);
$DB->set_field('quiz_overrides','reason',$REASON,['id'=>$id]);
```

## The SEN exam arrangement (user-verified 2026-11-02 — do not re-derive)

SEN computerized exams run in a **SEPARATE venue** (B7530, cmid=<qbank-cmid>, chief
invigilator <Student>) on **department lab PCs wired to the network** — same
equipment as the class — NOT personal devices, NOT the main exam room. Setup:
a **dedicated invigilator** assists visually-impaired students; **iPad
magnification as backup** (own phone/iPad **strictly for magnification only —
screen recording prohibited**).

When asked to **justify/defend** it (memo to management), the three grounds:
**(1) network stability** — wired vs unstable WiFi on laptops; **(2)
security/integrity** — personal laptops enable phone photography of questions,
AI processes, and packages that bypass Safe Exam Browser (user is an Academic
Conduct Committee pool member who has observed these); **(3) privacy/system
control** — custom patches only enforceable on department-managed PCs. For
drafting the memo/proposal (register, layout, per-student evidence, addressees
incl. <Student> + SEN counsellor) see `<coursecode>-communications-drafting`.

## Pitfalls
- Column is `mdl_quiz_overrides.quiz` — NOT `quizid`. `timeopen`/`timeclose` NULL = inherit (safe); only set `timeclose`, leave `timeopen` NULL.
- User-level override `attempts` stays NULL (inherit). Do NOT set group-level values from user-level ones (0 = unlimited there, not inherit).
- Venue booking for the extended SEN finish time is the user's call — mention once (e.g. "confirm B7530 booked until ~18:00"), don't act.
- If a clock changes after a student was already emailed, send a short correction (disregard the earlier figure) rather than editing history.