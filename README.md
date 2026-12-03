<div align="center">

# MathBuzz 🐝

**A free, local-first maths tutor that finds the gaps under your current work and teaches the missing foundations first.**

Private and offline: everything runs on your own laptop, and nothing you do leaves it.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![CI](https://github.com/mzst-26/MathBuzz/actions/workflows/ci.yml/badge.svg)](https://github.com/mzst-26/MathBuzz/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/mzst-26/MathBuzz)](https://github.com/mzst-26/MathBuzz/releases)
[![Top language](https://img.shields.io/github/languages/top/mzst-26/MathBuzz)](https://github.com/mzst-26/MathBuzz)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![React + TypeScript](https://img.shields.io/badge/React-TypeScript-3178C6?logo=typescript&logoColor=white)](web/)
[![Runs on Ollama](https://img.shields.io/badge/models-Ollama%2C%20local-000000?logo=ollama&logoColor=white)](https://ollama.com)
[![Offline](https://img.shields.io/badge/works-offline-2ea44f)](#privacy)
[![Stars](https://img.shields.io/github/stars/mzst-26/MathBuzz?style=social)](https://github.com/mzst-26/MathBuzz/stargazers)
[![Last commit](https://img.shields.io/github/last-commit/mzst-26/MathBuzz)](https://github.com/mzst-26/MathBuzz/commits/main)

</div>

![MathBuzz home: "What do you want to learn?"](docs/screenshots/home.png)

MathBuzz is for foundation-year and first-year students who "don't know what they don't know". Ask for any
maths topic, or start from the built-in fundamentals course, and everything runs on your own computer.
Nothing you do leaves it.

Built for the Build for Good hackathon, University of Plymouth.

## By the numbers

Every number below is counted from the code, not estimated.

| | Count | What it is | Where it lives |
|---|---:|---|---|
| 🧩 Interactive designs | **27** | Widget templates the course generator fills with content (function explorer, shape lab, dice lab, show-work and more). Some were built for other subjects and are kept. On top of these: 5 hand-built lesson widgets and 15 maths animation recipes for videos. | `experiences/registry.py`, `web/src/mathbuzz/widgetRegistry.ts`, `orchestrator/recipe_fit.py` |
| 🎓 Course assistants | **7** | A maths tutor that routes each unit, plus 6 specialists: algebra, calculus, linear algebra, statistics, trigonometry, geometry. An exam coach can be switched on over any of them. | `assistants/select.py`, `assistants/profiles/` |
| 🛠️ Tools | **14** | SymPy, Jupyter, Graphviz, Typst, Pandoc, FFmpeg, Manim, GNU Octave, R, Anki, Tesseract, JSXGraph, Mermaid, Excalidraw | `tools/mathset.py` |
| 🗣️ Voice models | **5** | Phonon, Pocket TTS, Kokoro, Kitten TTS, Piper, all on your computer (26 voices installed on our test Mac) | `voices/service.py`, `voices/api.py` |
| 🧠 Local models | **8** | 6 fine-tuned Qwen3-0.6B specialists (about 400 MB each) plus `qwen3:1.7b` and `qwen3:0.6b` for hints. The model picker knows 32 optional models in total. | `ollama list`, `ai/tiers.json` |
| 💻 Minimum RAM | **4 GB** | The smallest machine that gets a local model. Below that, MathBuzz still runs with built-in hints. 8 GB or more gets the 1.7B model. | `start` |
| 📚 Fundamentals course | **13 units** | From arithmetic to vectors in 3D, with 56 concepts and 95 prerequisite links | `backend/mathbuzz/mathbuzz/` |

## Features

### One platform: fundamentals and any maths topic

The home page is a single place. Type what you want to learn (maths only; other topics are politely refused) and a
module is generated, or open **Maths fundamentals**, which is always first in the grid.

![Module grid with Maths fundamentals first](docs/screenshots/modules.png)

### A fundamentals course with interactive widgets and checked tests

13 built-in units, from arithmetic to vectors. Each has an idea, an interactive widget (JSXGraph graphs with sliders and
live goals, including 3D vector views), a worked example and a check. Answers are graded exactly by
SymPy, in any equivalent form, and every question has worked steps. The optional placement check estimates what you
already know.

![Interactive quadratics lesson with sliders](docs/screenshots/lesson-2d.png)

![Interactive 3D vectors lesson](docs/screenshots/lesson-3d.png)

### AI recommends the fundamentals you are missing

When a generated module builds on basics you have not covered, MathBuzz offers a short refresher from the
fundamentals course before you start.

![The "Build the foundations first?" suggestion](docs/screenshots/recommend.png)

### Maths subject specialists that collaborate

Six small fine-tuned models (Qwen3-0.6B with LoRA, about 400 MB each, run through Ollama): algebra, calculus,
linear algebra, statistics, trigonometry and geometry. They work on a module together, and an expandable
**Specialists** panel shows who did each step, including failures. Pick your own in the specialist picker.
The specialists are trained but not yet at our quality bar (they were trained on only 10 to 25 examples each), so
outlines and sections still use the default model and the specialists handle tutor and summary roles. See
[docs/MATHBUZZ_TINY_MODELS.md](docs/MATHBUZZ_TINY_MODELS.md).

![Specialists panel on a generated module](docs/screenshots/specialists.png)

![Choose your maths specialist](docs/screenshots/picker.png)

### Concept map

56 concepts and 95 prerequisite links across the fundamentals course. Select a concept to see what it means and how
well you know it.

![Concept map of the fundamentals course](docs/screenshots/concept-map.png)

### Study mode

A timed, distraction-free session with a timer pill, an idle check and a summary.

![Study mode with the timer pill](docs/screenshots/study.png)

### Live tutor, on the GPU when there is one

Ask about the page you are on. The tutor shows a live stage line (which model, on GPU or CPU, and how long it has
been working) before the answer streams in.

![Tutor panel while it works: model, GPU and elapsed time](docs/screenshots/tutor-live.png)

When it finishes, the answer is laid out step by step, checks itself and ends with a practice question.

![Tutor panel with a finished answer](docs/screenshots/tutor.png)

### Engagement: what MathBuzz knows about how you learn

Each module has an Engagement page: what to do now, minutes studied this week, your streak, what to revise and what
keeps going wrong. Everything it has inferred is shown and can be corrected or deleted.

![Engagement page with study time and what to do next](docs/screenshots/engagement.png)

### Also

- **Local videos.** Pre-rendered Manim clips for some lessons (straight lines, quadratics, fractions); re-render with `tools/manim/render.sh`.
- **Runs offline with one command.** `./start` installs what is missing, pulls the models and opens the app. After the first run no network is needed.
- **Laptop guards.** No model under 4 GB of RAM, the model is skipped when memory or CPU is tight, one request at a time, half the CPU threads, unload after 2 idle minutes (see [Protecting your laptop](#protecting-your-laptop)).
- English and Spanish interface.

## How it works

1. **Placement diagnostic (optional).** An adaptive test of 1 to 15 questions over a prerequisite skill graph
   (about 12 foundation skills, from arithmetic to transformations of graphs). Bayesian Knowledge
   Tracing estimates what you already know. You can start with a goal, such as quadratics, or with
   no goal at all, in which case it places you across the whole graph. It stops early once each
   relevant skill is clearly known or clearly unknown.
2. **Learning path.** The result is an ordered path: what to learn first, second and so on, with
   the skills you already have marked.
3. **Interactive lessons.** Each skill has a lesson built around sliders. You change a parameter and
   see the graph or model respond, and you work towards live goals inside the lesson.
4. **Tests.** Answers are graded exactly by SymPy.
5. **Hints.** A small local model gives hints when you are stuck. It never gives the answer. The
   answer is shown only after you choose to give up.
6. **Study mode.** A timer, a focus check and a session summary.

The interface is available in English and Spanish.

## Quick start

Download the latest `MathBuzz-v*.zip` from [Releases](https://github.com/mzst-26/MathBuzz/releases) and unzip it,
or clone this repository. Then, on macOS or Linux:

```bash
cd MathBuzz
./start
```

Windows:

```bat
start.cmd
```

or, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File start.ps1
```

Nothing needs to be installed first. The start script checks what is missing, prints the list, and installs
it for you (it may ask for your administrator password once, for example to install Homebrew or system packages).
The first run takes a few minutes and does the following automatically:

0. Installs what is missing: `uv` (which provides Python), Node.js (only if the interface must be built) and
   Ollama, using Homebrew on macOS, your package manager on Linux, and winget (or Chocolatey) on Windows.
   `./start --check` only prints what is missing; `--no-setup` skips installing.
1. Installs the Python packages into `.venv/`, using `uv`.
2. Builds the web interface with Node.js. A pre-built copy is included, so this step is only needed
   if you change the interface.
3. Starts Ollama, the local runtime for the models.
4. Downloads the hint model that suits your memory (see below).
5. Opens http://localhost:8765 in your browser.

Other options:

| Command | What it does |
|---|---|
| `./start --demo` | Tries the interface with a built-in stand-in model. You don't need Ollama. |
| `./start --test` | Runs the automated tests: backend (pytest) and interface (vitest). |
| `./start --no-browser --port 9000` | Runs on a different port without opening a browser. |

On Windows, `start.cmd` and `start.ps1` accept the same options.

## Requirements

- A desktop computer: Windows, macOS or Linux. MathBuzz is not built for phones or tablets.
- Nothing needs to be preinstalled: the start script installs Python (through `uv`), Node.js (only when the
  interface must be built) and Ollama if they are missing. If an install fails, it prints the manual command.
- About 2 GB of disk space for the hint model and the runtime.
- Enough memory for the hint model. A machine with 8 GB of RAM or more gets the 1.7B model; a smaller
  machine gets the 0.6B model.

## Tools installed automatically

`./start` (and `start.cmd`) installs the maths tools for you, with no prompts, and skips what is already there. A tool that fails to install never stops the app; the manual command is printed. `--no-setup` and `--demo` skip this. On a computer with under 8 GB of memory the heavy ones (Manim) are left out. The list lives in `backend/mathbuzz/tools/mathset.py`.

- SymPy, Graphviz, Typst, Pandoc, FFmpeg, Manim, Anki export, Tesseract (handwritten maths photos)
- On request from the Tools page, not automatic: Jupyter, GNU Octave, R. They are large, so the start script leaves them out until you ask for them.
- In the browser, nothing to install: JSXGraph, Mermaid, Excalidraw

Dropped (not maths): LilyPond, abcjs (music), RDKit, 3Dmol (chemistry), Leaflet (maps), Obsidian, LibreOffice, Kiwix, LanguageTool, Whisper, Blender. They are hidden from the Tools page and never installed; their code is kept.

## Models

The hint model is Qwen3, run through Ollama. The start script picks it from your memory:

| RAM | Hint model |
|---|---|
| 8 GB or more | `qwen3:1.7b` |
| Less than 8 GB | `qwen3:0.6b` |

To choose a different model, set `MATHBUZZ_HINT_MODEL` before you start.

## Protecting your laptop

- Under 4 GB of RAM, no model is downloaded and MathBuzz uses its built-in hints (`MATHBUZZ_AI=off`).
- Before each hint, MathBuzz skips the model if free memory is under 1.5 GB or the 1-minute load is above 1.5 per CPU core, and uses the built-in hint instead.
- Ollama runs one model at a time, one request at a time, and unloads the model after 2 idle minutes.
- Every model call uses the same 8,192-token context, so Ollama never reloads a model just because the context changed.
- Under 24 GB of RAM, MathBuzz runs in low-memory mode: the smaller fast model does every job, and the background improver, scout
  model calls, next-section prefetching and subject specialists are off. Set `MATHBUZZ_LOW_MEMORY=0` or `1` to force it.
- Role models are picked to fit in memory: a model bigger than about 45% of your RAM is never chosen automatically.
- If the Ollama app was already running, `./start` warns that its memory limits are not applied and how to fix it.
- Set `MATHBUZZ_AI=off` at any time to turn the model off.

## Privacy

Everything runs locally. Your progress is saved in `data/mathbuzz.json` on your own computer. The
only network use is downloading the software and models on the first run.

## Architecture

- **Backend:** Python with Starlette. The maths logic is in `backend/mathbuzz/mathbuzz/`: the
  skill graph (`skills.json`), grading, the diagnostic, the path and hints. The HTTP routes are in
  `backend/mathbuzz/api/mathbuzz.py`.
- **Frontend:** React and TypeScript, with JSXGraph for the interactive graphs and KaTeX for
  maths. The MathBuzz screens and widgets are in `web/src/mathbuzz/`.
- **Local model:** Ollama serves the hint model on your computer.
- **Contract:** the API and data shapes are described in `docs/MATHBUZZ_CONTRACT.md`.

## Videos

Lesson clips are Manim scenes in `tools/manim/clips.py`; re-render them with `tools/manim/render.sh` (needs `uv venv tools/manim/.venv && uv pip install --python tools/manim/.venv/bin/python manim`), which writes `web/public/mathbuzz/clips/<skill-id>.mp4`.

## Tests

```bash
./start --test
```

This runs the backend tests with pytest and the interface tests with Vitest.

## What's weak, honestly

MathBuzz was built in a hackathon on tiny local models. These are the problems we know about, measured where we could.

### Speed

- **The tutor is slow on a laptop.** For the README screenshot, a short question ("Why does x+2=0 give x=-2?") took
  about **86 seconds** to finish on our M-series Mac, even on the GPU. The live stage line helps, but students will
  feel the wait.
- **Generating a module takes a long time.** Sections are written one by one; the module in the screenshots still
  showed "6 of 34 sections" after its first session. Opening a unit writes it next, so you can start early, but a
  full course is not instant.
- **Small benches only.** Our latency numbers come from 6 test prompts each (`bench/visual_bench.py`,
  `bench/tool_bench.py`); treat them as direction, not precision.

### Quality

- **The specialists are under-trained.** Each was fine-tuned on only 10 to 25 examples, and gives valid output on 33
  to 100% of 2 to 5 held-out prompts ([results](docs/MATHBUZZ_TINY_MODELS.md)). That is why outlines and sections
  still use the default model, and the specialists only handle tutor and summary roles.
- **Tiny models still produce broken sections.** In one generated module the linear-algebra specialist failed 4
  sections on schema checks (a missing visual kind, an unterminated string, wrong check feedback), and the pipeline
  fell back to another model. On the visual bench, 5 of 6 steps were valid for the 0.6B specialist and 4 of 6 for
  `qwen3:1.7b`.
- **Videos fall back too often.** The video plan call often returns something that is not JSON on `qwen3:1.7b` and
  `qwen3.5:4b`, so the video becomes a one-scene page plan. Only 3 lessons have pre-rendered Manim clips.
- **The Specialists panel is noisy.** It repeats the same step several times and shows "0.0 s" as the time of every
  step, which makes it harder to read and less informative than it should be.
- **Small interface rough edges.** For example, a lesson step can show the "Helpful?" row twice.

### Efficiency

- **Heavy downloads for a "tiny" app.** The six specialists are about 2.4 GB together, and the voice models add up
  (Kitten alone is about 950 MB on disk). The start script skips heavy tools under 8 GB of RAM, but disk use is still
  large for a student laptop.
- **Code we do not use.** MathBuzz still has code for music, chemistry, maps and
  other tools and widgets. They are hidden and never installed, but they make the codebase bigger and slower to
  understand.
- **One request at a time.** The laptop guards (one model, one request, half the CPU threads, 1024-token context)
  keep the machine usable, but they also make answers slower.

### Other

- **Tests:** as of 28 Nov 2026 the backend suite had 1183 passing, 10 failing and 41 skipped. The 10 failures
  (portable Ollama install, Obsidian export, voice engines) were known issues at that date.
- **Desktop only**, English and Spanish only.

### What would improve it most

1. More teacher data for the specialists, then let them write sections, not only tutor replies.
2. Break the course blueprint into smaller model calls, each with one worked example, so tiny models fail less.
3. A real fallback chain from the 0.6B specialist to `qwen3:1.7b` (today `qwen3:1.7b` sits in the same tier).
4. School-maths visual recipes: number line, fraction bar, bar model, coordinate grid, angles, charts.
5. Stream the tutor's first sentence sooner, and cache answers to common questions.
6. Trim the unused non-maths code.

## Roadmap

Six maths subject specialists are trained and run as `mathbuzz-tiny-*` Ollama models (Qwen3-0.6B LoRA, about 400 MB
each): algebra, calculus, linear algebra, statistics, trigonometry and geometry. None meets the quality bar yet
(10 to 25 training examples each; 33 to 100% valid output on 2 to 5 held-out prompts; 1.0 to 1.7 times faster than
`qwen3:1.7b`), so more teacher data is the next step. Results are in
[docs/MATHBUZZ_TINY_MODELS.md](docs/MATHBUZZ_TINY_MODELS.md). "Learn any maths topic" uses the module
pipeline, with an expandable Specialists panel that shows who did each step.

Not built yet:

- pre-rendered Manim clips for most lessons (3 exist);
- more languages and more skills.

## Licence

MathBuzz is open source under the [MIT License](LICENSE). You may use, copy, change and share it, including
for commercial use, as long as you keep the copyright and licence notice.

Third-party files keep their own licences:

- Bundled in this repository: three.js, onnxruntime-web and the Fluent Emoji art (MIT), Lucide icons (ISC),
  and the Excalidraw fonts (SIL Open Font License 1.1). Their licence files sit next to them.
- `web/public/vendor/phonemizer/phonemizer.js` (and its copy in `web/dist/`) is an Apache-2.0 wrapper that embeds
  a WebAssembly build of espeak-ng, which is GPL-3.0-or-later. That one file is under the GPL, not MIT; see
  [web/public/vendor/README.md](web/public/vendor/README.md).
- Models, voices and tools that MathBuzz downloads on your computer (Qwen models, Piper and Kitten voices,
  Ollama, Pandoc, FFmpeg and others) are not part of this repository and come under their own licences.
  The optional `pymupdf` extra is AGPL-3.0.
