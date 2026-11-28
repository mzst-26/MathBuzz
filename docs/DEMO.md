# MathBuzz: 3-minute live demo script

Build for Good, University of Plymouth. Target: 3:00. Rehearse once before the pitch.

## Before you go on stage (do this 10 minutes early)

1. Run `./start --port 8790` (the README default is 8765; this demo uses 8790). Wait for the browser to open.
2. Run a hint once so the model is warm (answer a wrong value on any test question). First call can take 2 to 3 s.
3. Start from a fresh placement: clear `data/mathbuzz.json` or use a new profile, so the demo starts at "I don't know where to start".
4. Set the screen to the browser at full size. Have a second tab ready with `docs/MATHBUZZ_BENCH.md` in case a judge asks for numbers.

## 1. The problem (0:00 to 0:25)

Say this, in your own words:

> Foundation-year students often don't know what they don't know in maths. Generic AI tutors are online, cost money, and just give away the answer.

## 2. Live demo (0:25 to 2:25)

| Time | Click or action | Say (one line) |
|---|---|---|
| 0:25 | Open http://localhost:8790 | "Everything runs on this laptop. No account, no cloud." |
| 0:35 | Click **I don't know where to start** | "This is for students who don't have a goal yet." |
| 0:40 | Answer the questions (about 7; the test can take 1 to 15) | "It is adaptive and stops early. It uses Bayesian Knowledge Tracing over a prerequisite graph of 12 skills." |
| 1:10 | Show the result: ordered path (1st, 2nd, ...) | "It tells you what to learn first, and why, based on what you already know." |
| 1:15 | Switch to the **Map** view | "This is the same plan as a skill map. Skills you already have are marked." |
| 1:20 | Click **Start the first lesson** | "Each skill is a short idea plus an interactive widget." |
| 1:25 | Study mode card appears: click through it | "Study mode gives a timer and a session summary." |
| 1:30 | Move a slider; a live goal ticks | "Change a value, see the graph respond. The goal ticks when you reach it." |
| 1:40 | Open the test. Type `0.75` for a fraction question | "Equivalent forms are accepted. The answer is graded exactly by SymPy, a maths library. It is not an AI guessing." |
| 1:55 | Type a wrong answer, then click **Hint** | "This hint comes from a small local model, Qwen3 1.7B. It takes about a third of a second and never gives the answer." |
| 2:05 | Click **Show answer** to see the worked steps | "The answer is only shown after the student gives up, with the steps." |
| 2:12 | Toggle **ES** (Spanish) | "The interface is in English and Spanish." |
| 2:17 | Open the **Display** menu and change the theme | "Themes come from Learn Anything, the project this was forked from." |

If anything fails at a step, skip to the next row. Do not debug on stage.

## 3. Proof points (2:25 to 2:45)

Say, in short lines:

- **Offline.** Runs on a laptop. The only network use is the first-time download of software and models.
- **One command.** `./start`. It installs, builds, sets up the model and opens the app.
- **Laptop-safe.** No model under 4 GB RAM. The model is skipped when free RAM is under 1.5 GB or the CPU is busy. It unloads after 2 idle minutes.
- **Measured.** Hints: median 264 ms, 0 answer leaks in 10 runs (`docs/MATHBUZZ_BENCH.md`). Tests: 21 backend tests pass; 427 interface tests pass; all 62 test answers checked with SymPy.
- **Honest about the LoRA.** We trained a small specialist adapter (`docs/MATHBUZZ_LORA.md`). It fixed the answer format but repeated generic hints and leaked answers in the strict check, so **we did not ship it**. The production model is Qwen3 1.7B.
- **Open source.** MIT licence.

## 4. Backup plan if Ollama is slow or missing (2:45 to 3:00, or at any point)

- Built-in hints work without any model. Say: "The AI is optional. Every other feature works without it."
- Restart with `./start --demo` to use the built-in stand-in model, or set `MATHBUZZ_AI=off` before starting.
- If the browser is stuck, say the timings from section 3 and show `docs/MATHBUZZ_BENCH.md` on the second tab.
- Do not wait on a spinner for more than 5 seconds. Move on.

## 5. Likely judge questions

**Q: Isn't this just ChatGPT with a maths skin?**
A: No. The answers are graded by SymPy, a maths engine, not by a language model. The hint model is local and is told never to give the answer. It is also checked for leaks.

**Q: How do you know the hints are safe and good?**
A: We measured them: 0 leaks in 10 runs on the 1.7B model, with a median of 264 ms. That is a small sample. One hint named the wrong pair of numbers, so there is a built-in fallback, and a human should check hints before real use.

**Q: What happens on a weak laptop, or without internet?**
A: Under 4 GB RAM, no model is downloaded and the built-in hints are used. Below 8 GB you get the 0.6B model. After the first run, MathBuzz needs no internet. Placement, paths, lessons and tests all work without the AI.
