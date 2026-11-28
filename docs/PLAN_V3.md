# Learn Anything v3: research, refactor and expansion plan

Status: agreed 21 Nov 2026 (user's request, verbatim summary below). Every agent working on v3 reads this file,
docs/CODE_STYLE.md, docs/ARCHITECTURE.md and docs/MODULE_SYSTEM.md first, and only works inside its own
workstream's files.

## 0. The request
1. Fix design and implementation defects: long unreadable one-line code (in the app's own source and in generated
   code shown to students), overlapping graphs and charts, layout inconsistencies, broken or partial features.
   Recheck everything for regressions.
2. Port the features the Study Hub has and Learn Anything lacks (screenshots 21 Nov: tutor model picker, Compare,
   Models scoreboard with automatic adjustments, Memory tab, quick-action chips, read-aloud settings).
3. Voices: no browser speech at all. Several high-quality local engines only.
4. Subject-specialised AI teaching assistants, tools and workflows.
5. Free, open-source, local integrations (no paid software): Blender, Manim, GNU Octave, Jupyter, SymPy, Anki,
   Obsidian, Pandoc, Whisper, Tesseract, Kiwix, and more. Integrated, not floating: models (tutor, creator, generator,
   improver) and the student use them on demand. When a model picks a tool it gets a full tutorial for that tool, every
   action it can take and plenty of templates. Fast: tools must not slow the models down much.
6. Engineering standards: clean structure, Mobin's code style (docs/CODE_STYLE.md) for ALL Python, no duplication,
   no oversized files.
7. TDD: meaningful runnable tests for every feature; integration and regression tests.
8. Subagents: Haiku for checks, Sonnet for mechanical and well-specified work, Opus for architecture, hard features and
   reviews. The orchestrator reviews every output before integrating.

## 1. Decisions
- **D1 Style.** All Python follows docs/CODE_STYLE.md: camelCase names, `#comment` above code (no space, no
  apostrophes, plain text), no docstrings, no type hints, no list/dict comprehensions, no lambdas, no dataclasses,
  one statement per line, errors via `if` + clear message + `return None` (or a raised error where a web layer needs a
  status code: rule 0, with a comment). No auto-formatter. Tests are `unittest.TestCase` classes, run by
  `python -m unittest` (pytest still collects them).
- **D2 Web framework.** FastAPI needs type annotations and pydantic, so the backend moves to **Starlette** (FastAPI's
  own base, already installed): plain `async def handler(request)` functions, `Route(...)` tables, JSON validated by
  one small validator against JSON Schema dicts. Rule 0 exceptions are commented where a library demands a form.
- **D3 Schemas.** pydantic models become **JSON Schema dicts** (they are what Ollama's `format` needs anyway) plus
  `validate(schema, data)` from a small local module (`backend/learnanything/core/schema.py`) built on the
  `jsonschema` package (MIT). Model output repair messages come from the validator's error list.
- **D4 TypeScript** keeps its types (the language requires them) and follows the naming and comment rules where they
  apply: camelCase, `//comment` on its own line above the code, no end-of-line comments, short files.
- **D5 File size.** No source file over 500 lines; `orchestrator/modules.py` (2,546 lines) and the other big files are
  split by responsibility (see section 3).
- **D6 Tools are templates, not model code.** Tools that execute arbitrary code (Octave, Python, Jupyter) run only in
  the OS sandbox. Tools that render (Blender, Manim, Graphviz, LilyPond, Pandoc) run vetted **templates** whose
  parameters the model fills through a JSON schema; the model never writes Blender or Manim code that gets executed.
- **D7 Progressive disclosure.** Models see a one-line catalogue of installed tools; the full tutorial and the template
  list are loaded only for the chosen tool and action. Tool choice is rule-based first (subject profile + request
  keywords), a small model call only when ambiguous. Results are cached by a hash of (tool, template, params).
- **D8 Voices.** Browser speech synthesis is removed everywhere. Engines: Phonon 31m (default, Apache 2.0), Pocket
  TTS (CC BY 4.0 weights), Kokoro (Apache 2.0), Kitten TTS 0.8 (Apache 2.0, pinned GitHub wheel, not the unofficial
  PyPI package) and Piper (engine is now GPL-3.0 `piper1-gpl`: run it only as a separate process, never imported; voices
  from an allow-list, lessac-based voices excluded). Supertonic is left out (OpenRAIL-M is not open source). Missing
  voice = an in-app "Install a voice" card with one button (runs the pinned, checksum-verified installer in the
  background with progress), never a browser voice.
- **D9 Template parameters** (research, docs/research/TOOLS.md §5): templates read a validated `params.json` at run time;
  no text substitution into code. LaTeX macros from an allow-list (Manim), no `#` or `$` in LilyPond fields, DOT built
  by our code with file-reading attributes stripped, `pandoc --sandbox`, `typst --root`, `ffmpeg -protocol_whitelist
  file`, SymPy parsing in a worker process with a timeout. GeoGebra is out (non-commercial licence): JSXGraph instead.
  PhET only for simulations published before 29 Mar 2026 (CC BY 4.0).

## 2. Phases and order
| # | Phase | Who | Output |
|---|---|---|---|
| P0 | Finish audit-4 fixes | Opus | done 21 Nov: backend 299, web 193 tests |
| P1 | Research and audit | Opus (tools, assistants), Sonnet (Study Hub tutor inventory), Haiku (defect sweep) | docs/research/TOOLS.md, ASSISTANTS.md, TUTOR_PORT.md, DEFECTS.md, STYLE_BASELINE.md |
| P2 | Architecture and contracts | orchestrator | this file, sections 3 to 6 |
| P3 | Backend style refactor + Starlette + JSON Schema, package by package | Sonnet per package, Opus review | same behaviour, all tests as unittest |
| P4 | Features (in parallel after P3's core packages): defects, tutor port, voices, tools framework + integrations, assistants | Opus (hard), Sonnet (integrations from specs) | features with tests |
| P5 | Independent audit, E2E, real-model run on the Mac, sync | Opus audit, Haiku checks | VERIFICATION.md |

Frontend work (tutor port UI, visual defect fixes, voice UI) can start during P3 because it talks to the API, whose
paths and JSON shapes P3 must not change.

## 3. Target directory structure (backend)
```
backend/learnanything/
  app.py              Starlette app, lifespan, routes table (replaces main.py)
  config.py  context.py  db/ (migrations.py, store.py)
  core/               schema.py (JSON Schema validate), text.py, ids.py, jobs.py, coord.py
  ai/                 providers.py, router.py, catalog.py, fake/ (one file per area), prompts/ (one per area)
  ingest/  retrieval/  learning/
  modules/            blueprint.py, outline.py, sections.py, queue.py, page.py (PageBuilder), verify.py,
                      service.py (read side), creator.py
  videos/  scenes/  refine/  voices/  exercises/ (sandbox.py, runner.py)
  tutor/              chat.py, compare.py, scores.py (helpful + Bradley-Terry + speed), adapt.py, memory.py
  assistants/         profiles/*.json, select.py, prompts.py
  tools/              registry.py, router.py, runner.py, cache.py, <tool>/ (tool.json, guide.md, templates/, run.py)
  api/                one file per area: modules.py, units.py, videos.py, tutor.py, tools.py, voices.py, refine.py,
                      system.py, security.py
backend/tests/        mirrors the packages; unittest classes
```

## 4. Tools framework (contract)
- `tools/<id>/tool.json`: `{id, name, licence, homepage, detect: {commands: [...], python: [...]}, install: {mac,
  linux, notes}, cost: "fast"|"medium"|"slow", subjects: [...], outputs: [...], actions: [{id, summary, schema,
  templates: [...]}]}`.
- `tools/<id>/guide.md`: the tutorial the model reads after choosing the tool: what it is for, each action, each
  parameter with good and bad examples, the template list with when to use each, common mistakes. Short sections; the
  router sends only the chosen action's part plus the chosen templates' cards.
- `tools/<id>/templates/<name>.*`: vetted script or scene templates with `{{param}}` slots and a header listing the
  slots and their JSON schema; at least 8 templates for each rendering tool.
- `tools/<id>/run.py`: `buildCommand(action, params, workDir)` and `collect(workDir)`; runs through `tools/runner.py`
  (timeouts, output size caps, OS sandbox for code tools, no network, temp dirs, artefacts saved under
  `data/artifacts/<hash>/`).
- `tools/router.py`: `pickTool(request, context)` (rules first, then one small-model call with the catalogue when
  ambiguous) and `toolCall(toolId, actionId, params)` with JSON Schema validation and one repair round.
- Exposed to: tutor ("Draw it", "Run this", "Show in 3D", "Make flashcards"), creator ("add a 3D model of …",
  "export to Anki/Obsidian/Word"), section generation and the improver's design pass (a visual block may be
  `{"kind": "artifact", "tool": ..., "template": ..., "params": ...}` rendered once and cached), and the student
  (Tools panel per module showing what is installed and what each tool adds).
- Integrations in scope (all free and open source, all optional, detected at start): Blender, Manim CE, GNU Octave,
  Jupyter (nbclient), SymPy, Graphviz, Mermaid (in the browser), Anki export (genanki), Obsidian/Markdown export,
  Pandoc, Typst, LibreOffice (slides/doc conversion), whisper.cpp (speech input), Tesseract (OCR), Kiwix (offline
  Wikipedia as a source), LanguageTool (writing feedback), LilyPond and abcjs (music notation), RDKit and 3Dmol.js
  (chemistry), Leaflet with Natural Earth data (maps), FFmpeg (video export), R (statistics), JSXGraph (interactive geometry and
  graphs), Pyodide (sandboxed Python in the browser), Falstad CircuitJS1 (circuits), Excalidraw (sketch boards), Ketcher
  (drawing molecules). Each with a licence line.

## 5. Assistants (contract)
`assistants/profiles/<id>.json`: `{id, name, subjects (keywords), teaching: [rules], checks: [kinds], visuals:
[recipes/tools preferred], tools: [tool ids with actions], tutorQuickActions: [...], creatorHints: [...]}`. Profiles:
maths, programming, natural sciences (physics, chemistry, biology), languages, humanities and history, writing,
music, art and 3D design, business and economics, exam coach, plus "general". The blueprint step classifies the
module (rules + the blueprint model's subject field) and stores the profile; the student can change it. Profiles feed
the section prompts, the tutor's system prompt and quick actions, the creator, the video planner and the improver.

## 6. Tutor port (contract, from the Study Hub tutor)
Model picker (Auto + installed Ollama models), Compare (same question to two models, blind A/B, vote), Models view
(Helpful = (up + 2) / (ratings + 4), Compare share + Bradley-Terry rating, median tokens per second, Score), automatic
adjustments (the same reason given 3 times for one model changes that model's settings and is listed), Memory view
(kinds: preference, about me, helpful answer, misconception, note; pin, edit, delete, search, export JSON, forget everything;
cap 500, least-used unpinned go first; answer keys never stored), quick actions per assistant profile (Explain more
simply, Give a small numeric example, Quiz me on this, Draw it, How does this connect to my goal), and read-aloud
settings (engine, voice, speed, scroll to follow).

## 7. Definition of done for any task
Tests written first and passing; full suites green; no file over 500 lines; style checker (`tools/stylecheck.py`,
Haiku-maintained) passes on changed Python; screenshots at 1280 and 400 px looked at for UI work; docs updated;
report lists what was not verified.
