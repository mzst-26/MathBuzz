<div align="center">

# MathBuzz 🐝

**Turn any maths topic into an interactive course that runs on your own computer.**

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

Type a maths topic, such as "eigenvalues" or "probability for beginners", and MathBuzz builds a course for it.
The course is split into units, and each unit into small sections you can listen to, watch and play with.
Everything, including the AI models, runs on your own machine, so nothing you do leaves it.

## How a course works

1. **You ask for a topic.** MathBuzz plans a course of units and starts writing the sections one by one. You can
   start the first section while the rest are still being written.
2. **You learn in small sections.** Each section mixes text, worked examples and interactive visuals (graphs with
   sliders, shape and dice labs, step-by-step work and more). Press **Listen** to have it read aloud by a local
   voice, or **Video** to have an explainer video made for that section or step.
3. **You do a quick check.** Teaching sections end with a short check question, so you find out straight away
   whether it landed.
4. **You explain it back.** Write the idea in your own words and a personal tutor reads it and tells you what you
   got right, what is missing and one tip.
5. **You ask for it another way.** If a section doesn't work for you, tell the **Creator** what to change and it
   rebuilds that section a different way. The Creator can also add or remove units, change the level, add goals or
   rename the course. A video scene that is unclear can be redone on its own, or the whole video explained
   differently.

You can also ask the tutor about whatever page you are on at any time.

MathBuzz only builds maths courses. A request like "learn python" is politely refused.

## The maths fundamentals course

A built-in course is always there, ready to use with no generation wait: 13 units from arithmetic and the order
of operations to vectors in 3D. It has interactive lessons (including 3D vector views), answers that are graded
exactly by SymPy in any equivalent form, an optional placement check, and a concept map of 56 concepts and 95
links between them. Seven of its lessons come with pre-rendered Manim videos.

![Interactive quadratics lesson with sliders](docs/screenshots/lesson-2d.png)

If a course you generate builds on basics you haven't covered, MathBuzz can suggest a short refresher from this
course first.

## Also included

- **Study mode:** a timed, distraction-free session with an idle check and a summary at the end.
- **Engagement page:** time studied, your streak, what to revise and what keeps going wrong. Anything MathBuzz has
  inferred about you is shown and can be corrected or deleted.
- **Local voices:** five text-to-speech engines (Phonon, Pocket TTS, Kokoro, Kitten TTS and Piper), all running on
  your computer.
- **Maths tools:** SymPy, Graphviz, Typst, Pandoc, FFmpeg, Manim and others are installed for you; Jupyter, GNU
  Octave and R can be added from the Tools page.

## Quick start

Download the latest release from [Releases](https://github.com/mzst-26/MathBuzz/releases) or clone this
repository, then on macOS or Linux run:

```bash
cd MathBuzz
./start
```

On Windows, run `start.cmd` (or `powershell -ExecutionPolicy Bypass -File start.ps1`).

Nothing needs to be installed first. The start script installs what is missing (`uv` for Python, Ollama, and
Node.js only if the interface has to be rebuilt), downloads a model that fits your memory, and opens
http://localhost:8765. It may ask for your administrator password once. The first run takes a few minutes; after
that, MathBuzz works offline.

| Command | What it does |
|---|---|
| `./start --check` | Lists what is missing without installing anything. |
| `./start --demo` | Tries the interface with a built-in stand-in model, without Ollama. |
| `./start --test` | Runs the backend (pytest) and interface (Vitest) tests. |
| `./start --no-browser --port 9000` | Runs on another port without opening a browser. |

## Requirements

- Windows, macOS or Linux on a desktop or laptop. MathBuzz is not built for phones or tablets.
- **4 GB of RAM minimum, 16 GB recommended.** With 4 to 8 GB, MathBuzz uses `qwen3:0.6b`; with 8 GB or more,
  `qwen3:1.7b`. Under 24 GB it runs in a low-memory mode where one small model does every job and background
  extras are off. Under 4 GB no model is downloaded and you only get built-in hints.
- A few GB of disk space for the models and tools.

MathBuzz protects your machine while it works: it runs one model and one request at a time, skips the model when
free memory or CPU is tight, and unloads the model after a couple of idle minutes. Set `MATHBUZZ_AI=off` to turn
the AI off entirely.

## Be warned: it's slow

MathBuzz runs small models on ordinary hardware, and that has a cost.

- **Building a course takes a long time.** Sections are written one at a time, so a full course can take a long
  while to finish. You can start learning as soon as the first section is ready.
- **The tutor is slow.** A short question can take over a minute to answer on a laptop, even with a GPU.
- **Small models make mistakes.** Some sections fail their checks and are rewritten by another model, and video
  plans sometimes fall back to a simpler version.

The laptop guards that keep your computer usable also make answers slower. We think local, private learning is
worth it, but we'd love help making it faster.

## Contributing

Contributions are very welcome, especially from developers who want to make MathBuzz faster and its small models
more reliable. Useful places to start:

- speeding up course generation and the tutor's first response;
- making small models fail less when writing sections and video plans;
- more interactive visuals for school maths.

The backend is Python (Starlette) in `backend/mathbuzz/`, and the interface is React and TypeScript in `web/`.
Run `./start --test` before opening a pull request, and `tools/check_all.sh --style` for the Python style check
described in [docs/CODE_STYLE.md](docs/CODE_STYLE.md). [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
[docs/MODULE_SYSTEM.md](docs/MODULE_SYSTEM.md) explain how the pieces fit together.

## Privacy

Everything runs locally and your progress is stored in the `data/` folder on your computer. The only network use
is downloading the software and models on the first run.

## Team

Built by Mobin Zaki, XINYU WANG, Oghenetega Toby-lade and Raquel Alves Valasco, and awarded 1st place at the
Build-a-thon run by the UoP Computer Society.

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
