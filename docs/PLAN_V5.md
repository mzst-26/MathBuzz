# Learn Anything v5: read-aloud controls, one-click installs, Explain-It-Back, sub-1B models

Request (22 Nov 2026), verbatim: `docs/context/requests/2026-11-22-v5-ui-install-explain-tiny.md`. The credit and
handoff protocol in `AGENTS.md` applies. Common brief for workstream agents: `docs/tasks/COMMON.md` (same rules as
v4; task files `docs/tasks/U*.md`).

## 0. Starting point

- Read-aloud: `web/src/lib/speech.ts` (speakElements, stopSpeaking, useSpeech), voice engines in `web/src/lib/voice*.ts`,
  settings in `web/src/module/VoiceSettings.tsx` opened from `Display.tsx`; Listen buttons in `UnitPage.tsx`.
- Installs: voices have POST /api/voices/install (`voices/installs.py`); tools are detected (`tools/detect.py`) but
  installed by hand; models are pulled by hand (`ollama pull`); `./start --get-voice` copies Kokoro.
- Explain check: `web/src/unit/ExplainCheck*.tsx` with Save and Check buttons, backend `modules/.../explain_check.py`.
- Models: `ai/tiers.json` and `pickModel` (v4 S7), planner `ai/planner.py`, bench harness `bench/`.
- Research note: Qwen3.5 small series (March 2026) includes a 0.8B model aimed at edge devices; Qwen3-0.6B,
  Gemma 3 270M, LFM2 350M/700M, SmolLM2 360M, Qwen2.5-0.5B are other sub-1B candidates. Honest constraint: no
  sub-1B model matches a 14B model in general; the plan reaches comparable quality on our specific tasks through
  task decomposition, constrained output, grounding, verification, and distilled specialists, measured with bench/.

## 1. Workstreams (parallel Sonnet agents, one owner per file)

| Id | Workstream | Owns | Interface it provides |
|---|---|---|---|
| U1 | Read-aloud controls and Read Aloud settings | `web/src/readaloud/*` (new: thin control bar, settings section, icon), `web/src/lib/speech.ts`, `web/src/module/VoiceSettings.tsx`, `web/src/module/Display.tsx`, tests | `<ReadAloudBar target=... />` (play or pause, stop, slower, faster, skip back and forward by sentence, progress, settings icon), `openReadAloudSettings()`; speech API gains `pauseSpeaking`, `resumeSpeaking`, `setRate`, `skip(n)` |
| U2 | One-click installs and first-time setup | `backend/learnanything/install/*` (new), `api/install.py`, `start`, `start.ps1` and `start.cmd` (new, Windows), `install/starter.json`, `web/src/install/*` (new), `web/src/tools/ToolsPanel.tsx`, tests | `install.catalogue()` (tools, voices, models, runtimes with per-OS recipes), `install.status(id)`, `install.start(ids)` returning a job, progress over GET /api/install/jobs/{id}; `<InstallButton id=... />`; CLI `python -m learnanything.install --starter` used by `./start` |
| U3 | Explain-It-Back | `web/src/unit/ExplainCheck*.tsx` and its css and tests, backend explain check module and its route, tests | blur while active, Submit (no Save, no Check), automatic check with the `explainCheck` role (tiny tier) |
| U4 | Sub-1B models: research, tiers, small-model mode | `ai/tiers.json`, `ai/tiers.py`, `ai/smallmode/*` (new), `bench/*`, `docs/research/V5_TINY_MODELS.md`, tests | role `explainCheck` (tiny); a "tiny" quality level; `smallmode.draftSection(...)` and helpers that split generation into micro-tasks with constrained JSON, grounding and check-and-repair, same output shape as the normal section draft |
| U5 | Distilled specialists for sub-1B models | `distill/*` (new, top level), `docs/research/V5_DISTILL.md`, tests | pipeline: teacher data from the owner's larger local model through our own roles, filtered by our checks; LoRA fine-tune (MLX on Apple Silicon, PEFT elsewhere); merge, GGUF quantise, Ollama Modelfile `learnanything-tiny-*`; bench comparison report |

Coordinator (Opus) owns everything else (`UnitPage.tsx`, `app.py`, `modules/sections.py`, routes, nav) and wires:
ReadAloudBar into the unit page and video; InstallButton into voice settings, the models list and the tutor missing-
model hints; smallmode into section writing when the planner picks the tiny quality; distilled models into
tiers.json once measured.

## 2. Rules for installs (U2)

- Only predefined recipes from the catalogue; no command text from the network or the learner. Each recipe names
  the OS, method, size, licence and source. Installing starts only on a click (or `./start` first-time setup, which
  prints the list and can be skipped with `--no-setup`). Free and open-source components only.
- User-level installs first (app venv for Python tools, `brew` on macOS, `winget --scope user` on Windows,
  portable downloads into `data/runtimes/`); when a step needs administrator rights, the button explains it and
  offers the exact command to copy.
- Models install through Ollama's local API (`/api/pull`) with progress; if Ollama is missing, the Ollama runtime is
  itself an installable component.
- Idempotent, resumable, with clear errors; tests use fake runners (no network, no real installs).

## 3. Definition of done

Same as `docs/PLAN_V4.md` section 6, plus: UI checked at 1280 and 400 px; installs proven with fake runners on all
three OS paths; small-model quality measured with bench/ on the owner's Mac before any claim of parity.
