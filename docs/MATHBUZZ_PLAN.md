# MathBuzz execution plan (28 Nov, deadline 15:00)

Goal: one working journey: diagnostic (1–15 questions, goal or no goal) → ordered path → interactive slider lesson
(in study mode) → SymPy-graded test → local-model hint. Contract: `docs/MATHBUZZ_CONTRACT.md`.

| # | Task | Owner | Status |
|---|------|-------|--------|
| 1 | Fork Learn Anything (styles, themes, study mode) | orchestrator | done |
| 2 | Contract + plan | orchestrator | done |
| 3 | `./start` pulls hint model picked by RAM (mac/linux) | orchestrator | done |
| 4 | `start.ps1` same step for Windows | haiku | |
| 5 | Backend: skills.json, grade, BKT diagnostic, path, hint, store, API, tests | sonnet | in progress |
| 6 | Frontend: start, diagnostic, path, lessons + widgets, test, MathStudy, routing, i18n | sonnet | in progress |
| 7 | README for MathBuzz (what, why, run, test, limits) | haiku | |
| 8 | Verify every skills.json answer with SymPy + maths sanity | haiku | after 5 |
| 9 | Playwright e2e of the full journey | haiku | after 5+6 |
| 10 | Hint bench on this machine, "good" definition | sonnet (5) | |
| 11 | Integrate, review diffs, run all tests, merge, push | orchestrator | |
| 12 | Handover report | orchestrator | |

Roadmap (not today): LoRA hint adapters per subject, Manim pre-rendered clips, more languages.
