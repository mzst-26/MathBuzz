# Learn Anything

Learn Anything is a private, local-first AI tutor for any subject. It starts empty. You tell it
what you want to learn, ask it a question, or give it your own material (lecture slides, PDFs,
books, papers, Word documents, web pages, photos of handwritten notes). It then builds a path of
concepts for you and teaches you along it:

- short lessons grounded in your sources, with citations you can click through to the page;
- practice questions that are checked before you see them and graded with feedback;
- misconceptions it notices and keeps targeting until they're fixed;
- spaced reviews scheduled just before you'd forget;
- a curriculum that changes as you learn.

The AI runs on your computer through [Ollama](https://ollama.com). Your files, conversations and
progress stay in this folder.

## Quick start

```bash
cd learn-anything
./start
```

The first run takes a few minutes. It does the following:

1. Creates a Python environment in `.venv/`, using `uv` if you have it and `python3 -m venv`
   otherwise.
2. Builds the web interface if it needs it. This needs Node.js; a pre-built copy is included.
3. Checks that Ollama is running, and starts it if it's installed but stopped.
4. Picks the best installed model for each role. If an essential one is missing, it offers to
   download it with `ollama pull`.
5. Opens http://localhost:8765 in your browser.

Other ways to run it:

| Command | What it does |
|---|---|
| `./start --demo` | Try the interface with a built-in stand-in model. You don't need Ollama, but it doesn't really teach. |
| `./start --pull` | Downloads any recommended models that are missing, without asking. |
| `./start --test` | Runs the automated tests: backend (pytest) and interface (vitest). |
| `./start --get-voice [phonon\|pocket\|kokoro]` | Installs a natural voice (see below; default: Phonon). Never done automatically. |
| `./start --no-browser --port 9000` | Runs on a different port without opening a browser. |
| `cd web && npm run check:layout` | Layout regression check for figures, code panels and scenes: opens `web/layout-check.html` in Chromium at 1280 and 400 px (light, dark, hc-dark, large text) and fails on overlapping or clipped text. Add `-- --shots <dir>` to save a screenshot of every figure. Needs Python Playwright (`pip install playwright && playwright install chromium`). |

**Requirements**

- macOS, Linux or Windows (WSL).
- Python 3.11 or newer. `brew install uv` is the easiest way to get it.
- Ollama.
- Node.js 20 or newer, only if you change the interface.
- A Mac with Apple Silicon and 16 GB of RAM or more is recommended. Models are chosen to fit.

## Models

Learn Anything uses four roles. It picks a model for each from whatever Ollama has installed, in
the preference order set in `backend/learnanything/ai/catalog.py`:

| Role | Used for | Good choices (Nov 2026) | Works with older installs |
|---|---|---|---|
| Tutor | lessons, explanations, question writing | `qwen3.6:35b`, `gemma4:26b`, `qwen3.5:9b` | `qwen2.5:14b`, `qwen2.5:7b` |
| Fast | grading, classifying, extracting | `qwen3.5:4b`, `qwen3.5:9b` | `qwen2.5:7b` |
| Vision (optional) | scans, photos of notes, picture-only slides | `qwen3.5:9b`, `gemma4`, `qwen2.5vl` | any model with vision |
| Embeddings | searching your materials by meaning | `qwen3-embedding:0.6b`, `embeddinggemma` | `nomic-embed-text` |

**Choosing models by RAM**

| RAM | Tutor | Fast | Vision |
|---|---|---|---|
| 16 GB | `qwen3.5:9b` | `qwen3.5:2b` or `qwen3.5:4b` | — |
| 24–36 GB | `gemma4:26b` or `qwen3.6:35b` | `qwen3.5:4b` | `qwen3.5:9b` |
| 48 GB+ | `qwen3.8:27b` or `qwen3.6:35b` | `qwen3.5:9b` | `qwen3.5:9b` |

Model choices are explained in [docs/RESEARCH.md](docs/RESEARCH.md). To pin a model, copy
`config.example.toml` to `config.toml` and set it there.

**Other runtimes.** To use LM Studio, llama.cpp `llama-server`, an MLX server, or a hosted
OpenAI-compatible API, set `provider = "openai"` and `openai_base_url` in `config.toml`. A hosted
API sends your text off your machine, so it is off unless you choose it.

## Natural voices (optional)

Read-aloud (**Listen** on every page and step), **Test voice** and the explainer videos use one voice. By default
it is your browser's own voice. For a realistic voice that runs entirely on your computer, install one of these
(nothing is downloaded at start-up; every downloaded file is checked against a pinned checksum, and a mismatch
deletes it and stops):

| Voice | Install | Size | Runs | Licence |
|---|---|---|---|---|
| **Phonon 31m** (Gradium, Oct 2026): the most natural of the small open models, recommended | `./start --get-voice` (or `./start --get-voice phonon`) | ~70 MB (65 MB model + 12 voices) + the `ptts` package (~8 MB, no PyTorch) | in Learn Anything, native code on your CPU, many times faster than real time | Apache-2.0 (model and voices); runtime MIT/Apache-2.0 |
| **Pocket TTS** (Kyutai, 100M): optional alternative | `./start --get-voice pocket` | a few hundred MB of weights + PyTorch (several hundred MB more) | in Learn Anything, on your CPU | weights CC-BY-4.0 (credit Kyutai), code MIT |
| **Kokoro-82M**: the earlier voice | `./start --get-voice kokoro` | ~170 MB | in your browser (WebAssembly/WebGPU) | Apache-2.0 (its phonemizer contains GPL-3.0 espeak-ng) |

**Phonon** (`./start --get-voice phonon`):

- installs the pinned Python package `ptts==0.7.1` into `.venv/` (the Rust runtime; wheels for Apple Silicon);
- asks Hugging Face for the files of `gradium/phonon-31m-en` and `gradium/phonon-voices` **at pinned commits**
  (the same commits the `ptts` package pins), downloads `config.json`, `tokenizer.json`, `model.q8.gguf` and twelve
  English voices (UK: Maeve, Freya, Pippa, Alfie, Hugh, Edwin; US: Zoey, Juniper, Everly, Easton, Micah, Trevor),
  and checks each against the SHA-256 (or git hash) Hugging Face publishes for that commit;
- writes them to `data/models/phonon/` with a `lock.json` of their checksums. The app re-checks every file
  against it before loading the model, and refuses to load a file that changed.

**Pocket TTS** (`./start --get-voice pocket`) does the same with `pocket-tts==4.0.1` (which needs PyTorch; on Linux
the CPU-only build is used) and Kyutai's "without voice cloning" English weights and ten preset voices, into
`data/models/pocket/`. Voice cloning is not used.

**Kokoro** (`./start --get-voice kokoro`) is copied from the Study Hub folder next to Learn Anything
(`../site/models/kokoro`) when it is there (`--from PATH` copies from another folder), else about 170 MB is
downloaded from the Kokoro v1.0 release (github.com/thewh1teagle/kokoro-onnx) and checked against pinned SHA-256
sums. With the `onnx` Python package installed, the model is stored at half size. Files go to `data/models/kokoro/`.

Then open **Display → Voice** in the app: pick the engine ("Best installed" takes Phonon, then Pocket TTS, then
Kokoro, then the browser voice), the voice (with its accent and gender), the speed, and press **Test voice**. Your
choices are saved in the browser. Engines that are not installed are listed there with the command that installs
them. Phonon and Pocket TTS load the first time you listen (a moment), stream the first words within a fraction of
a second, and are unloaded after five idle minutes. The speed is applied without changing the pitch. If a voice
fails, Learn Anything falls back by itself (Phonon → Kokoro → browser voice) and says why under Display → Voice.

## Using it

Learn Anything **builds you a module**, in the style of a well-made university course site.

1. **Create.** On the home screen, say what you want to learn: "Teach me reinforcement learning
   so I can build a Q-learning agent for my coursework". You can also:
   - attach slides, PDFs, books or notes;
   - set your level, the code language and a deadline.

   The creator plans 5–8 units and maps your materials onto them. It then writes the units one at
   a time in the background. You can start reading as soon as the first sections are ready.
   Opening a unit moves it to the front of the queue.
2. **Dashboard.**
   - Progress, next deadline, mastery and reviews due.
   - Your goals, and which units feed which goal.
   - The unit list and the next suggested step.
3. **Unit pages.** Every unit is a lecture page:
   - sections whose headings state the point, each with a source tag such as "Lecture 7 ·
     slides 4–9";
   - steps tagged Simple, Building up or Harder;
   - equations read aloud, worked examples with checked numbers, and checks with feedback;
   - a live figure or instrument beside the steps;
   - code taught in **stages**, where each stage highlights different lines with an explanation
     and a mini visual;
   - **Write it yourself** exercises: Python is run against hidden tests; other languages are
     reviewed;
   - a cheat sheet and a quiz.

   On each step you can:
   - rate it Got it, Shaky or Lost;
   - Explain it back in your own words;
   - press Ask to talk to the tutor about that step.
4. **Concept map.**
   - Every concept, laid out by unit, with prerequisite links.
   - Filters and search.
   - A materials graph showing which files feed which units and goals.
5. **My learning.**
   - What to do next.
   - The spaced-review queue.
   - What you're struggling with: steps you rated Shaky or Lost, confident mistakes, and
     misconceptions.
   - Mastery by unit, units not started, your explanations, and coaching tips.
6. **Creator** (top bar). Ask for changes, for example:
   - "add a unit on policy gradients";
   - "make unit 2 simpler";
   - "use MATLAB for code";
   - "add a goal: exam on 12 Jan".

The look is the Study Hub's own design system (`web/src/styles/hub.css`).

## Your data

Everything lives in `data/`:

- `learn-anything.db`: one SQLite file;
- `uploads/`: your original files.
- `models/phonon/`, `models/pocket/`, `models/kokoro/`: the natural voices you installed.

Back up or move your learning by copying that folder. Delete a space in Settings to remove its
files and history. There is no telemetry, and no network access other than to your local model
runtime.

## Project layout

```
start                     one-command launcher
config.example.toml       all settings, documented
backend/learnanything/    Python package (FastAPI app)
  ai/                     providers (Ollama, OpenAI-compatible, fake), model catalog, router, roles
  ingest/                 type sniffing, extractors, vision fallback, chunking, pipeline
  retrieval/              hybrid search (FTS5 BM25 + vectors, reciprocal rank fusion)
  learning/               learner model (Elo/IRT), FSRS scheduling, strategy bandit, graph utils
  orchestrator/           tutor, curriculum policy, practice/grading, learner persistence
  api/                    HTTP routes, security middleware
backend/tests/            pytest suite (uses the deterministic fake model)
web/                      React + TypeScript interface (Vite); web/dist is the built copy
docs/                     ARCHITECTURE, RESEARCH, EXTENDING
data/                     your spaces (git-ignored)
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how it works and why, including where the
  original brief was challenged.
- [docs/RESEARCH.md](docs/RESEARCH.md): the research behind the technology and teaching choices.
- [docs/EXTENDING.md](docs/EXTENDING.md): how to add a model provider, file type, AI role,
  question type or teaching strategy.
- [docs/VERIFICATION.md](docs/VERIFICATION.md): what was tested and how (including real-model checks
  and an independent audit), and the known limitations.

## Licence

MIT. PyMuPDF is deliberately not a default dependency because it is AGPL-licensed. See
`pyproject.toml` for the optional extras.
