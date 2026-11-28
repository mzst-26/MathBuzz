# Extending Learn Anything

The code is organised so that each kind of extension touches one place. Run `./start --test` after
any change. The tests use the deterministic fake model (`ai/fake.py`), so they need no runtime.

## Add a model provider

Implement the `LLMProvider` protocol in `backend/learnanything/ai/providers.py`. It has these
methods:

- `list_models`
- `chat` (honour `GenOptions.schema` for constrained decoding)
- `stream`
- `embed`
- `aclose`

Then register it in `make_provider()` in `main.py`. Most servers already speak the OpenAI dialect,
so `provider = "openai"` with a `openai_base_url` is usually enough.

## Prefer different models

Edit the per-role prefix lists in `ai/catalog.py` (`PREFERENCES`). `RECOMMENDED_PULLS` is what the
launcher offers to install. `test_model_catalog_picks_sensible_roles` documents the expected
choices.

## Add a file type

1. Map the extension to a kind in `ALLOWED_EXT`, and add a magic-byte check in `sniff()`. Both are
   in `ingest/extract.py`.
2. Write an extractor that returns `Extracted(kind, title, pages, units)`.
   - Each `Unit` carries its text, a heading path and a page or slide anchor.
   - Set `needs_vision=True` with a PNG in `image` when there is no text layer.
3. Add a test in `backend/tests/test_ai_ingest_security.py`.

Extraction runs in a child process with a timeout. Keep extractors pure: no network calls and no
database access.

## Use a heavier extractor

`extractor = "docling"` routes PDF and DOCX files through Docling (`uv sync --extra docling`).
Marker or MinerU could be added the same way in `extract()`. Check their licences first (see
RESEARCH.md §B).

## Add an AI role

1. In `ai/roles.py`, define a Pydantic schema, an optional semantic validator that raises
   `ValueError` (the router feeds the message back to the model once), and a prompt builder.
   - Wrap any student- or document-supplied text with `fence()` and include `UNTRUSTED_RULE`.
2. Add a route in `ai/router.py` (`ROUTES`), which maps a task to model roles in escalation order.
3. Call it from the orchestrator with `ctx.router.structured(task, Schema, messages, validate=...)`.
   Catch `AIUnavailable` and degrade gracefully.
4. Teach `ai/fake.py` to answer it. The responder is named after the schema's lowercase class name.

## Add a question type

1. Extend `Question.type` and `validate_questions()` in `ai/roles.py`.
2. Add grading in `Practice.answer()` (`orchestrator/practice.py`). Prefer deterministic grading
   where possible.
3. Render it in `QuestionCard` (`web/src/components/Practice.tsx`).

## Add a teaching strategy

Add an entry to `STRATEGIES` in `learning/bandit.py`. The description becomes the lesson
instruction. The bandit starts it at Beta(1, 1) and learns from outcomes. Give it a display name in
`ProgressPanel.tsx` and `MessageView.tsx`.

## Change the learning model

The algorithms are pure and unit-tested in `backend/tests/test_learning.py`:

- `learning/mastery.py`: Elo/IRT update and mastery rule
- `learning/scheduling.py`: FSRS
- `learning/graph.py`: DAG, frontier and order

Persistence and policy live in:

- `orchestrator/learner.py`
- `orchestrator/curriculum.py`, which contains `next_step`, the "what should I do now" policy

Possible upgrades:

- Fit BKT as a check once a student has about 50 answers per concept type.
- Fit personal FSRS weights once a student has about 500 reviews (`fsrs[optimizer]`).

## Retrieval

`retrieval/search.py` exposes `VectorIndex.search()`. That class can be replaced with sqlite-vec or
LanceDB without touching callers. A reranker (llama.cpp `--rerank`, or a cross-encoder) would slot
in after the fusion step in `Retriever.search()`.

## Interface

Plain React with CSS custom properties. There is no UI kit.

- Design tokens: the top of `web/src/styles/app.css`
- API types: `web/src/lib/api.ts`
- Markdown, maths and citations: `web/src/lib/markdown.ts`, always sanitised with DOMPurify

Develop with `cd web && npm run dev`, which proxies `/api` to a backend on :8765. Note that the dev
server doesn't inject the page token. For full flows, use the built app (`npm run build`, then
`./start`).

## Browser tools (runsIn "browser")
A tool whose `tool.json` has `"runsIn": "browser"` and a `browser: {package, files}` block runs no process. It counts as
installed when every listed file exists under `web/` (its npm package is vendored and pinned in `web/package.json`).
Each template is a card `templates/<id>.json` plus a JSON skeleton `templates/<id>.spec.json` where `{"$param": "name"}`
marks a slot (values are copied in, never substituted into text); `run.py` may define `check(call, params)` and
`buildSpec(call, params, spec)`. The runner stores the filled spec as `spec.json` (cached by the usual hash) and the
page draws it with `web/src/tools/renderers/<id>.tsx`, loaded by a dynamic import listed in `renderers/loaders.ts`.
Shipped: mermaid, abcjs, mol3d (3Dmol.js), leaflet (Natural Earth), jsxgraph, excalidraw. After changing templates run
`.venv/bin/python web/scripts/export_tool_specs.py`, then `python3 web/scripts/check_tools_gallery.py` (builds
`web/tools-gallery.html`, serves it with the app CSP and saves 1280/400 px screenshots to /tmp/la-tool-shots).

## Wiring a tool into the tutor, the writer and the improver (v3)
- A new tool only needs its folder under `backend/learnanything/tools/<id>/`; `assistants/toolref.py` reads every
  `tool.json`, so assistant profiles (`assistants/profiles/*.json`, field `tools`: `{tool, actions, templates, roles}`)
  may name it at once. `roles` empty means every role; export tools use `["creator"]`.
- The tutor buttons (`web/src/tutor/ToolActions.tsx`) send a request and an `output` hint to `/api/tools/suggest`
  with the module id; the server adds the module assistant's preferred tools and subject (`assistants/prompting.toolProfile`).
- The section writer offers kind `artifact` only for installed tools (`modules/toolvisuals.installedTools`), at most one
  per section (`maxPerSection`), waiting at most `waitSeconds`.
- New prompt roles get their assistant rules with `withRules(messages, assistantRules(db, moduleId, role))`; add the
  role and its token budget to `assistants/compile.roleBudgets`.

## Ideas not built yet

- Voice input and output. The Study Hub's Kokoro TTS could be reused.
- Viewing the PDF page with the cited passage highlighted.
- Shared or exported study sets.
- A "teach-back" mode where the student explains a concept and the tutor critiques it.
- Importing a Study Hub progress export.
- Fine-grained question analytics, such as retiring distractors nobody picks.
