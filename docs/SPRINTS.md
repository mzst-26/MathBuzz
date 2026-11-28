# MathBuzz sprints (28 Nov 2026)

| # | Time | Goal | Delivered | Status |
|---|------|------|-----------|--------|
| 0 | 13:08–13:25 | Foundation | Forked Learn Anything (styles, themes, study mode), API contract, plan, README, `./start` pulls a hint model picked by RAM | Done |
| 1 | 13:25–13:35 | Working slice | Backend: 12-skill graph, 62 questions EN+ES, SymPy grading, BKT diagnostic (1–15 questions, goal or no goal), ordered path, local hints. Frontend: start, diagnostic, path + map, JSXGraph slider lessons, test, study mode | Done |
| 2 | 13:35–13:45 | Quality and proof | Fresh-clone build fix, maths check of all answers, visual QA of 12 lessons, direct evidence beats propagation, KaTeX formulas, Playwright e2e test, lean prompt-free install | Done |
| 3 | 13:45–14:10 | Measure and protect | Hint bench (median 264 ms, 0 leaks), LoRA trained and measured (not shipped), laptop guards (no model under 4 GB, load/memory checks, idle unload), full regression run | Done |
| 4 | 14:16–14:22 | User testing fixes | Any equivalent answer format, worked steps for every question, goals as a checklist, URL routes with back/forward, roomy feedback card | Done |
| 5 | 14:22–14:30 | Polish | Manim clips in 3 lessons, Windows script review, demo script, all-wrong shows "0/2 correct · not yet" | Done |
| 6 | 14:32–15:00 | Install from zero + map | `./start` lists and installs missing Python (uv), Node, Ollama via brew/apt/dnf/pacman/winget/choco; prebuilt UI committed (Node not needed to run); skill-map spacing and readable labels | Done |
| 7 | 14:33–14:40 | More video | Manim clips for 7 of 12 lessons (added linear equations, transformations, exponentials, negatives; quadratics clip fixed) | Done |

Next (after the hackathon): more questions per skill, LoRA retrain on a larger pool, clips for the remaining 5 lessons, run the
Windows path on a real machine.
