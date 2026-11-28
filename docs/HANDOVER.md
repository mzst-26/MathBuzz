# MathBuzz handover (28 Nov 2026, Build for Good)

## Run
```bash
./start            # macOS / Linux: installs Python deps, builds UI, installs Ollama if missing, pulls hint model, opens the app
start.cmd          # Windows (start.ps1 untested: no PowerShell on the build machine)
./start --test     # backend (pytest) + interface (vitest)
.venv/bin/python tools/e2e_mathbuzz.py   # end-to-end journey, needs the app on :8790
```

## What works (verified in a browser on a 64 GB M-series Mac)
- Start: "I have a goal" or "I don't know where to start"; EN/ES toggle; Learn Anything themes and Display menu.
- Placement diagnostic: 1–15 adaptive questions over a 12-skill prerequisite graph with BKT; with a goal it only tests
  the goal and its ancestors. Direct answers outweigh propagated evidence.
- Ordered learning path (1st, 2nd, …) with mastery bars, plus a skill-map view.
- Lessons: one-sentence idea + interactive JSXGraph/fraction/number-line widgets with live goals.
- Study mode: same "Ready to study?" card, timer pill, idle check and summary as Learn Anything.
- Test: 3 questions per skill graded exactly by SymPy; hints from qwen3:1.7b (local), "show answer" after 2 tries.
- Laptop guards: no model under 4 GB RAM, AI skipped when free RAM < 1.5 GB or load is high, half the CPU threads,
  one model at a time, model unloads after 2 idle minutes. Everything else works without AI.
- Answers in any equivalent form (0.75 for 3/4, 0.66 or 0.67 for 2/3, spaces, decimal commas, x = 3); every
  question has worked steps (EN+ES) shown after a correct answer or "Show answer".
- URL routes: /diagnostic, /path, /learn/<skill>, /learn/<skill>/test with back/forward/reload.
- Path shows real answer counts ("0/2 correct · not yet"); a skill answered all wrong never shows a percentage.
- Pre-rendered Manim clips in the straight lines, quadratics and fractions lessons.
- Demo script: docs/DEMO.md.
- Learn Anything's own module app still exists at `/modules`.

## Tests actually run
- `backend/tests/test_mathbuzz.py`: 25 passed (incl. lenient formats, worked steps, all-wrong shows 0 correct).
- Full backend suite: 1183 passed, 10 failed, 41 skipped. The failures (install/portable Ollama, Obsidian export,
  voice engines) fail the same way in the upstream Learn Anything checkout; none touch MathBuzz.
- Interface (vitest): 427/427 passed. `tsc --noEmit` and `vite build` clean.
- Playwright e2e (`tools/e2e_mathbuzz.py`): all 6 steps pass.
- Maths check: all 62 question answers verified with SymPy.

## Measured on this machine ("good" = 0 answer leaks, one sentence, names the concept, median < 1–3 s)
- Hints, qwen3:1.7b: median 264 ms, 0 leaks / 10 (`docs/MATHBUZZ_BENCH.md`).
- Functions-hint LoRA on Qwen3-0.6B (`docs/MATHBUZZ_LORA.md`): trained in 99 s, 3.7 GB peak. Fixes format
  (100% one sentence) but repeats generic hints and fails the strict leak check, so it is **not shipped**;
  qwen3:1.7b stays in production.

## Known limitations
- Windows script untested; macOS without Homebrew must install Ollama manually.
- 12 skills, ~5 questions each; the LoRA needs a larger question pool.
- Manim clips exist for 3 lessons only (straight lines, quadratics, fractions); re-render with tools/manim/render.sh.
- Study session summary is shown, not saved (no MathBuzz endpoint for it).
- The leak check flags numbers that appear inside formulas echoed from the question (false positives).

## Update 16:15 — one platform with maths specialists
- `/` is one home: "What do you want to learn?" (Learn Anything module pipeline, maths only; non-maths topics are
  refused) and a module grid with **Maths fundamentals** first (13 built-in units: idea, interactive 2D/3D widget,
  worked example, SymPy-graded check; progress from BKT). The placement check is optional.
- Generated modules: AI popup recommends missing fundamentals; an expandable **Specialists** panel shows which maths
  specialist did each part. Picker lists only maths specialists, marked fine-tuned / not trained.
- Six specialist models trained on this Mac (`mathbuzz-tiny-{linear-algebra,calculus,statistics,algebra,trigonometry,geometry}`,
  Qwen3-0.6B LoRA, ~400 MB, ~20–30 s training). They handle tutor and summary roles; outlines and sections use the
  default model. None meets the "good" bar yet (10–25 training examples each; validity 33–100% on 2–5 held-out
  prompts; 1.0–1.7× faster than qwen3:1.7b). See docs/MATHBUZZ_TINY_MODELS.md. More teacher data is the next step.
- `./start` installs Python (uv), Node if needed, Ollama, the hint model and all 11 maths tools automatically;
  non-maths tools are dropped. Windows/Linux paths reviewed, not run.
