# Student Hub (v16.1 MVP)

Code: `rag/student/` (stdlib only). UI: `rag/student/static/student.{js,css}`, injected into the India UI like the Studio. Tests: `tests/test_student_hub.py`.

## Features
- **Profile**: class/degree, state, category, income band, gender, disability, target exams. Stored only in the browser (localStorage) after the user ticks a consent box; a delete button wipes it. The server never stores it. `supabase/migrations/20261216_student_hub.sql` is an optional, *not applied* table for a future opt-in sync.
- **Scholarships & schemes**: `data/schemes.json`, rule-based matching (state, category, gender, disability, level, income) with reasons, missing fields, official portal, source and last-verified date. "Ask about this scheme" pre-fills the chat.
- **College predictor**: compares a rank with official closing ranks in `data/cutoffs.json`. Bands: safe (rank ≤ 80% of closing), moderate (≤ closing), reach (≤ 115%). Always shows "estimate, not a guarantee". Never invents cutoffs; the seed is empty until official data is imported.
- **Exams**: catalogue with official sites, day-by-day planner (learn 60% / revise 25% / mocks 15%) to a user-entered date, reminders stored in the browser. Study mode (existing) generates mock quizzes from uploaded notes.
- **Jobs, Abroad, Career**: link and checklist cards with official/trusted portals (links only, no scraping) and Studio buttons for resume, cover letter, SOP and LOR.
- **Chat intents**: `intent.py` detects scholarship, college/rank, study plan, visa/abroad, internship/job and career questions in English, Hindi, Telugu (+ some Tamil/Kannada) and romanized Hinglish/Tenglish, answering inline with cards without any LLM.

## API
GET `/api/student/meta` · POST `/api/student/ask` {text, profile} · `/api/student/schemes` {profile, all?} · `/api/student/predict` {rank, category, gender, exam?} · `/api/student/plan` {exam_date, hours_per_day, subjects}

## Adding cutoff data
Download the official CSV (JoSAA ORCR, MCC NEET, TS/AP EAPCET) and run:

    python scripts/import_cutoffs.py file.csv --exam JoSAA --year 2025 --round 6 --source https://josaa.admissions.nic.in/... [--replace]

Columns: Institute, Academic Program Name (or Program), Quota, Seat Type, Gender, Opening Rank, Closing Rank. Non-numeric ranks are skipped. `--source` (official https URL) is required.

## Adding a scheme
Add an entry to `data/schemes.json`. Set `verified: true` and `last_verified` only after checking an official page; otherwise keep `amount`/`deadline` as "check portal".

## Monetisation hooks (no payments wired)
| Env var | Default | Meaning |
|---|---|---|
| DOCUMIND_STUDENT_PRO | off | "1" = everyone Pro (no limits) |
| DOCUMIND_STUDENT_FREE_PREDICTIONS | 5 | free predictor calls per day per user/client |
| DOCUMIND_STUDENT_FREE_PLANS | 3 | free study plans per day |
| DOCUMIND_STUDENT_SPONSORED | off | "1" shows a clearly labelled "Sponsored" placeholder slot |
| DOCUMIND_STUDENT_UPGRADE_URL | none | future upgrade link |

Counters are in-memory (reset on restart/day). A placeholder "Student Pro (coming soon)" card is shown to free users.

## Disclaimers
Scheme eligibility is a guide; amounts and deadlines change yearly, so confirm on the portal. Predictions are estimates from last year's official closing ranks, not guarantees.
