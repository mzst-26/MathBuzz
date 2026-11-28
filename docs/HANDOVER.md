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
- Learn Anything's own module app still exists at `/modules`.

## Tests actually run
- `backend/tests/test_mathbuzz.py`: 21 passed.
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
- Pre-rendered Manim clips not built (roadmap).
- Study session summary is shown, not saved (no MathBuzz endpoint for it).
- The leak check flags numbers that appear inside formulas echoed from the question (false positives).
