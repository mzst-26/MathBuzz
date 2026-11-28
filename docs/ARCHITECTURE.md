# Learn Anything — architecture and implementation plan

> **Update, 22 Nov 2026 (v3 integration and cleanup).** Every area is Starlette (`routes` tables, no FastAPI) and
> JSON Schema dicts (no pydantic); `api/legacy.py`, the pydantic roles and every compat alias module are gone. New
> wiring: `ctx.tools` (`tools/service.py`, started and stopped in `app.py`) is used by the tutor tool buttons
> (`/api/tools/suggest` then `/api/tools/run`), the section writer (a draft visual of kind `artifact` with a `request`
> line is drawn once by `modules/toolvisuals.py`, stored as a page visual with `tool/action/template/toolParams/
> artifact` and shown by `ArtifactView`) and the improver design pass (`refine/writer.py` falls back to a tool picture).
> The module assistant (`assistants/`) is settled at blueprint time (`assistants/store.settleAtBlueprint`) and its
> rules block is added to the blueprint, outline, section, tutor, video, creator and improver prompts by
> `assistants/prompting.py` (`withRules(messages, assistantRules(db, moduleId, role))`); the improver block marks
> each rule with its lint result. Tool ids, actions and templates come from `tools/*/tool.json` only
> (`assistants/toolref.py`). The web app has a Tools page per module (`/m/:id/tools`) and the AssistantBadge on the
> dashboard.

> **Update, 21 Nov 2026 (v3 refactor, foundation).** The web layer moves from FastAPI to **Starlette**
> (`backend/learnanything/app.py`, plain `async def handler(request)` functions in `routes` tables) and pydantic
> models become **JSON Schema dicts** checked by `core/schema.py` (built on `jsonschema`). The shared core
> (`core/`, `config.py`, `context.py`, `db/`, `ai/` gateway, `api/security.py`) is converted; the other areas are
> converted package by package (docs/CONVERSION_GUIDE.md, progress in docs/STYLE_PROGRESS.md). Until then their
> FastAPI routers run inside the Starlette app through `api/legacy.py`, behind the same security middleware.
> Paths and JSON shapes are unchanged.
>
> **Update, 20 Nov 2026 evening.** The product is now a **module creator**. The chat builds Study
> Hub-style modules, and the tutor survives as the Ask dock on each step. The module system, its
> generation pipeline, contract and API are described in [MODULE_SYSTEM.md](MODULE_SYSTEM.md).
> Everything below still holds and is reused underneath it: providers, router, ingestion,
> retrieval, learner model, FSRS, security.
>
> Backend additions:
> - migration 3: `units`, `goals`, `step_events`, `exercises`, `exercise_attempts`, and
>   `concepts.unit_id`;
> - router routes `module` (tutor model) and `edit`;
> - schemas sent to the model are compacted, so a section prompt is about 6.8k tokens;
> - a unit scheduler started with the app;
> - the Python exercise runner (`orchestrator/exercises.py`), executed only inside an OS sandbox
>   (`orchestrator/sandbox.py`; see §6 and MODULE_SYSTEM §6);
> - module spaces skip per-document concept mapping, because the blueprint maps concepts to units
>   instead.

Written 20 November 2026, after four independent research passes (local inference, document
intelligence, learning science, application architecture). The evidence and sources are in
[RESEARCH.md](RESEARCH.md). This file explains what was built and why.

## 1. What the brief got right, and where I disagree with it

The brief's goal is sound: start from an empty environment, let the student describe a goal, ask a
question or upload material, and build a personalised experience around that. Research changed
seven parts of how I've built it.

| The brief suggests | What the evidence says | What I built instead |
|---|---|---|
| Many local models and specialist agents | More agents add latency, failure modes and noise on a laptop. In the studies, tutors improved learning through their **teaching policy** (Kestin et al. 2025; Bastani et al. 2025), not through the number of agents. | A **deterministic orchestrator** in ordinary code. It calls six small *typed AI roles* (each one is a prompt, a Pydantic schema, validation and repair). The "intelligence" lives in the **learner model and pedagogical policy**, which are code with tests, not prompts. |
| A chatbot that answers questions | Unrestricted ChatGPT raised practice scores by 48% but *lowered* exam scores by 17%. A hint-first tutor removed that harm (Bastani et al., PNAS 2025). | The tutor **teaches** by default. It scaffolds, asks for the student's attempt, gives feedback straight away and uses worked then faded examples. "Just explain" is still one click away, because sometimes you only need the answer. |
| The student drives the conversation | In the Khanmigo trial, students only asked the tutor for help in 17% of sessions where they made an error. Engagement is the bottleneck. | The system **takes the initiative**. Every reply ends with a concrete next step (a check question, the next concept, a due review). Checks are embedded in lessons, and confident errors are flagged. |
| Build a complete curriculum from the materials | LLMs extract concepts well, but prerequisite edges are noisy, especially with local models. | The concept map is **provisional and evidence-revised**. Edges are validated as a DAG and transitive edges are pruned. Edges are re-weighted when learning data contradicts them. The student can rename, merge or remove concepts. |
| A knowledge graph and a graph database | Kùzu was archived in October 2025. GraphRAG-style extraction on every chunk is slow and noisy locally. | Use **relational tables** in SQLite (concepts, edges, sources) with recursive queries. Concept extraction runs once per document section. |
| "Intelligent assessments" by an LLM | LLM graders are lenient. Agreement drops sharply with finer scales: about 76% at 2 levels versus 57% at 5. | Grade **deterministically** where possible: multiple choice, numeric answers with tolerance, keyword checks. Free text uses a 3-level analytic rubric with a reference answer, and **multiple samples**. Disagreement means the grade is marked *uncertain* and a follow-up question is asked. |
| Local only | Local models are good enough to teach, but weaker at long reasoning and at grading. | Local by default (Ollama). Any **OpenAI-compatible** server can be used instead with one config change: LM Studio/MLX, llama.cpp, or a hosted API the student chooses to use. |

One licensing problem: the most popular PDF library, PyMuPDF, is **AGPL-3.0**. Learn Anything is
MIT, so the default extractor is **pypdfium2** (Apache/BSD). PyMuPDF and Docling are optional extras.

## 2. System overview

```
Browser (React + Vite + TypeScript, served by the backend on 127.0.0.1)
  │  REST + Server-Sent Events, per-launch token, Host/Origin checks, strict CSP
  ▼
Starlette app (backend/learnanything/app.py)
  ├─ api/            HTTP routes: spaces, chat (SSE), documents, map, practice, progress, system, modules, units,
  │                  videos, refine, tools, assistants, tutor (models, memory)
  ├─ modules/        module building: blueprint, outline, sections, page builder, tool visuals, creator chat
  ├─ refine/         background improver (picker, passes, judge, writer, revisions)
  ├─ tools/          local tool integrations: registry, router (pickTool, planCall), runner, artefact store,
  │                  one folder per tool with tool.json, guide.md, templates/, run.py
  ├─ assistants/     subject teaching assistants: profiles, pick, compile (rules blocks), lints, prompting
  ├─ tutor/          tutor chat, model picker and compare, ratings, memory, Draw it, quick actions
  ├─ orchestrator/   the "teacher": decides what happens next and calls AI roles
  │    ├─ chat.py        conversation turn: retrieve → teach (stream) → observe learner → next step
  │    ├─ curriculum.py  build/extend/revise the concept graph; choose next concept (ZPD policy)
  │    ├─ practice.py    generate → validate questions; grade; update learner model; schedule reviews
  │    └─ lessons.py     lesson for a concept, personalised by mastery, misconceptions, strategy
  ├─ learning/       pure, tested algorithms (no AI): Elo/IRT mastery, FSRS scheduling,
  │                  strategy bandit, graph utilities (DAG, transitive reduction, frontier)
  ├─ ai/             provider adapters (Ollama, OpenAI-compatible, deterministic Fake),
  │                  model catalog + routing, structured output (schema → validate → repair → escalate),
  │                  role prompts and schemas
  ├─ ingest/         sniff type → extract (pdfium/docx/pptx/html/md/txt/image) → vision fallback
  │                  per page → structure-aware chunking with page/slide anchors → embed → index
  ├─ retrieval/      hybrid search: SQLite FTS5 BM25 + cosine vectors, reciprocal rank fusion
  ├─ voices/         server voices (Phonon via ptts, Pocket TTS): one worker thread per engine, lazy load and
  │                  idle unload, /api/tts streamed PCM, pinned + hash-checked installer, integrity lock
  ├─ core/jobs.py    persistent job table + asyncio worker (no Redis)
  └─ db/             one SQLite file (WAL), append-only migrations
Ollama (local)        tutor / fast / vision / embedding models, picked per role at start-up
```

### Why these technologies

- **Python + Starlette.** Document processing is strongest in Python. Starlette is small and needs no type
  hints (the owner's style); request bodies are checked against JSON Schema dicts by `core/schema.py`.
- **Streaming.** Uses server-sent events, because token streaming only runs one way. User actions
  are plain POSTs.
- **SQLite for everything.** Documents, FTS5 index, vectors, concept graph, learner model, chat and
  jobs all live in one file. There is no server to run, the file backs up by copying, and it is fast
  at personal scale. Vectors are stored as float32 blobs and searched with NumPy. 100k chunks × 768
  dimensions is about 300 MB, which takes tens of milliseconds. Vector search sits behind a
  `VectorIndex` interface, so sqlite-vec or LanceDB can replace it later.
- **Thin typed AI layer instead of LangGraph, LlamaIndex or PydanticAI.** Each role is about 30
  lines: a prompt, a schema, a validator. The structured-output engine sends the JSON schema to the
  runtime for constrained decoding, validates the reply with Pydantic, and repairs it once by
  returning the validation error to the model. If that fails it escalates to a stronger model, and
  then degrades gracefully. A fake provider makes every pipeline testable without a model. The
  frameworks add large dependency trees and release churn, and nothing here needs durable agent
  graphs.
- **Ollama as the default runtime.** It is already on the target Mac, uses MLX on Apple Silicon
  (≥32 GB), constrains output to a JSON schema, and provides embeddings, vision and a `think` toggle.
  The adapter speaks Ollama's native API, because `num_ctx`, `think` and `keep_alive` are only
  there. A second adapter speaks the OpenAI `/v1` API for LM Studio, llama.cpp, MLX servers or
  hosted APIs.
- **React 19 + Vite + TypeScript.** Few runtime dependencies:
  - `markdown-it` (raw HTML disabled) and DOMPurify
  - KaTeX for maths (`trust:false`)
  - Cytoscape.js for the concept map

  There is no UI kit. The design system is a small set of CSS custom properties and components.

## 3. The educational intelligence

The learning model is code, not prompting. It lives in `learning/`, has unit tests, and does not
depend on any AI.

**Learner model (per student × concept)** — an Elo/IRT rating with uncertainty-decayed step size.
Elo is used here (Pelánek) because BKT, PFA and DKT need population data that a brand-new,
generated curriculum doesn't have.

- `P(correct) = g + (1 − g)·σ(θ − d)`, where `g = 1/k` for multiple choice with k options and 0
  otherwise
- `θ ← θ + K(n)·(r − P)`, where `K(n) = 1/(1 + 0.05n)` and `r ∈ [0,1]` is partial credit
- Question difficulty: easy, medium and hard map to `d = −1, 0, +1.5`, and `d` is refined online
  with a small K
- Cold start: θ starts at the mean of the prerequisites' θ minus 0.5
- **Mastered** when `σ(θ − 0) ≥ 0.85` (85% predicted success on a medium item), there have been at least 4 graded answers, and the last 2
  were correct with at least one at Bloom level "apply" or above

**Spaced repetition** — FSRS (`fsrs` 6.x) cards per *concept*, not per question. Each review
generates a fresh question, so the student cannot memorise the wording. Only mastered concepts are
scheduled. A score maps to a rating: below 0.5 → Again, 0.5–0.75 → Hard, 0.75–0.95 → Good,
fast and correct → Easy. If retrievability falls below 0.7, or θ falls under the threshold, the
concept is demoted back to teaching.

**Curriculum policy (the path evolves)** — the next step is chosen on every turn, not read from a
static list:

1. Due reviews are interleaved at about 30%.
2. Otherwise, take the *frontier*: concepts whose prerequisites are mastered. Rank them by predicted
   success closest to 0.7 (the zone of proximal development), then by importance and goal relevance.
3. Repeated failure on a concept while a prerequisite looks mastered → *probe* the prerequisite.
   - If the probe fails, demote that prerequisite (a knowledge gap).
   - If it holds, lower the edge weight (the map was wrong).
4. A detected misconception creates a targeted remediation step that has to be cleared.

**Misconceptions.** When a question is generated, every distractor is written from a named
misconception. Choosing that distractor is direct evidence. Free-text grading and chat observation
can propose misconceptions too. These are stored per concept, shown to the student, used to target
later questions, and resolved after two correct answers on the targeted item.

**Teaching strategies learn from outcomes** — lessons use one of four strategies:

- intuition first
- worked example first
- analogy
- formal definition first

A Thompson-sampling Beta bandit per space picks the strategy. Its reward is the student's next
graded result on that concept, plus explicit 👍/👎 feedback. This is how the system "improves its
learning decisions through student interactions": transparently, per student, and reversibly.
Nothing is weight-trained.

**Pedagogy rules for the tutor.** These are enforced in the system prompt and in code:

- Ground explanations in the student's sources and cite them as [1], [2]…
- Say "beyond your materials" when going past them.
- Teach in small steps, then check.
- Ask for an attempt or a self-explanation before revealing a full solution in Guide mode.
- Correct high-confidence errors at once (hypercorrection).
- End with one clear next step.

## 4. Typed AI roles

| Role | Model route | Output schema (validated) |
|---|---|---|
| `intake` — understand a first message (goal, level, intent) | fast → tutor | `Intake{intent, goal, topic, level, wants_plan}` |
| `planner` — concepts and prerequisites for a goal or a document section | tutor | `ConceptPlan{concepts[{key,name,summary,difficulty,importance,bloom,prerequisites[],misconceptions[]}]}` |
| `tutor` — streamed teaching reply or lesson | tutor | free markdown (citations checked) |
| `question_writer` — practice/assessment items | tutor | `QuestionSet{questions[{type, prompt, options[{text, correct, misconception}], answer, tolerance, rubric[], bloom, difficulty, explanation}]}` |
| `checker` — blind-solve validation of MCQs | fast | `BlindAnswer{choice, confidence}` |
| `grader` — free-text grading against rubric, with samples | fast | `Grade{points[{met}], score_level, feedback, misconception?}` |
| `observer` — after each chat turn: which concepts appeared, what the student showed or misunderstood | fast | `Observation{concepts[], evidence[{concept, signal}], misconception?}` |
| `vision` — page/image to markdown (OCR, maths as LaTeX, figure descriptions) | vision | markdown |

Every structured call goes through `ai/structured.py`, which does the following:

1. Sends the JSON schema to the runtime for constrained decoding, with thinking off, temperature 0.2
   and an explicit `num_ctx`/`num_predict`.
2. Pydantic validation.
3. One repair attempt with the error text.
4. Escalation to the next model in the route.
5. A typed `AIUnavailable` error that the orchestrator turns into a graceful UI message.

Calls are logged to the `events` table with latency, so that model quality can be audited.

## 5. Ingestion pipeline

Ingestion runs as a background job with live progress shown to the student.

1. **Sniff.** The upload is checked against an extension allow-list *and* its magic bytes. It must be
   under 200 MB and 2,000 pages, and is stored under a generated id. The SHA-256 dedupes files.
2. **Extract.** This runs in a subprocess with a timeout, as a guard against hostile or broken files.
   - **PDF:** pypdfium2 text per page, the outline (TOC) for headings, and page labels. A page goes
     to the **vision model** if it has no or garbled text, very little text with large images, or is
     a scanned page.
   - **DOCX:** python-docx headings, paragraphs and tables.
   - **PPTX:** python-pptx, one unit per slide plus speaker notes. Image-only slides go to the vision
     model.
   - **Images (photos of notes, handwriting, diagrams):** the vision model transcribes them, with
     maths as LaTeX.
   - **HTML/Markdown/text:** parsed natively. Scripts are stripped and nothing is rendered.
   - Optional: `extractor = "docling"` for complex layouts, tables and formulas.
3. **Chunk.** Structure-aware: heading or section first, then page. A slide is always one unit.
   Chunks are 300–700 tokens, hard capped at about 1,000. Overlap stays inside a section. Equation
   and code blocks are never split. The heading path is prefixed to the embedded text. Every chunk
   keeps `page`/`page_end` (or slide) for citations.
4. **Index.** FTS5 (porter stemming) plus embeddings in batches.
5. **Understand.** The document gets a summary. The planner extracts concepts per section group,
   with the source chunk ids. New concepts are merged with existing ones by key and embedding
   similarity (≥ 0.88), then the DAG is validated and reduced. The curriculum evolves as documents
   arrive.

## 6. Security and privacy

- **Network.** Binds to `127.0.0.1` only, always. There are no accounts, so for remote use, tunnel it over SSH. The `Host`
  header must be localhost (defeats DNS rebinding). `Origin` is checked on state-changing requests: it must be exactly
  the app's own `http://<localhost|127.0.0.1|[::1]>:<port>` (audit 4: `http://localhost` without the port, i.e. some
  other local site on port 80, is refused).
  A per-launch random token is injected into the served page and required on every API call. There
  is no CORS.
- **Content security policy:** `default-src 'self'`, no remote images (blocks markdown-image
  exfiltration), `frame-ancestors 'none'`, `object-src 'none'`. Also sets `nosniff` and
  `Referrer-Policy: no-referrer`.
- **CSP change for the local voice (20 Nov 2026).** `script-src 'self' 'wasm-unsafe-eval'` and
  `worker-src 'self'`.
  - Why: the natural voice (Kokoro-82M) runs in the browser with onnxruntime-web and an espeak-ng
    phonemizer, both WebAssembly. Browsers refuse to compile WebAssembly under a CSP unless
    `'wasm-unsafe-eval'` is present.
  - What it does not allow: `eval()`, `new Function()` and string timers stay blocked; `'unsafe-eval'` is
    never added (the headless browser check confirms a string `eval` is refused). Only same-origin scripts
    can supply WebAssembly, because `script-src` is still `'self'`.
  - Workers: the voice worker is a same-origin module script (`/voice/worker.mjs`), so `worker-src 'self'`.
    No `blob:` workers.
  - Files: the runtime is served from `/vendor/ort` (onnxruntime-web 1.31.1, MIT) and `/vendor/phonemizer`
    (web/public → dist, never in the main bundle); the model from `<data>/models/kokoro` at
    `/models/kokoro/` (`backend/learnanything/voice.py`: fixed file names only, Range requests, ETag with
    `Cache-Control: no-cache`, explicit content types; no token needed, as for the page's own assets).
- **Cross-origin isolation.** Every response now also carries `Cross-Origin-Embedder-Policy: require-corp`
  (with the existing `Cross-Origin-Opener-Policy: same-origin`). That makes `SharedArrayBuffer` available, so
  the voice can use several WebAssembly threads (up to 4, one core left for the page). It costs nothing here
  because the CSP already forbids every cross-origin resource; without it the voice still works on one
  thread.
  - **Uploaded files are the exception (21 Nov 2026).** `GET /api/documents/{id}/file` answers with
    `Cross-Origin-Resource-Policy: same-origin` and `Cross-Origin-Embedder-Policy: unsafe-none` (the middleware keeps a
    route's own COEP). These files are only ever opened in their own tab (`target=_blank`, never embedded by the app),
    and `require-corp` on a top-level PDF can stop Chrome's built-in PDF viewer from loading its own parts; a PDF or
    image has no use for cross-origin isolation. CORP `same-origin` means no other site can load them, and their CSP
    is unchanged (PDF: `object-src 'self'`; everything else sandboxed, downloads only).
- **Every response carries the headers, refusals included.** The 421 (Host), 403 (Origin) and 401 (token)
  answers the middleware gives before a route runs go through the same `harden()` helper (CSP, nosniff,
  Referrer-Policy, COOP, COEP, Permissions-Policy, `Cache-Control: no-store` under `/api/`).
- **Voice files.** `/models/kokoro/*` serves only regular files (never a symlink) that resolve inside the voice
  folder and have the expected size (a voice exactly 510 × 256 × 4 bytes, the model 50–400 MB); anything else is a 404.
  The installer (`voice_install.py`) pins a SHA-256 for every file it puts there: the nine voices (byte-exact slices
  of the pinned `voices-v1.0.bin`) and, for a copied `model.onnx`, an allow-list of the upstream float32 file and the
  Study Hub's float16-weights file. A float16 file made locally from the verified float32 download is trusted as made
  (its bytes can depend on the onnx/protobuf version), but a copy of it that is not on the allow-list is refused and
  the voice is downloaded instead. Files are staged with `tempfile.mkstemp` in the destination and moved with
  `os.replace` (a planted symlink is replaced, never written through); symlinked sources or destination folders and
  over-size files are refused; on any mismatch nothing already installed changes.
- **Server voices: `POST /api/tts`, `GET /api/tts/voices` (21 Nov 2026).** Phonon 31m (through the `ptts` package,
  a Rust runtime) and optionally Pocket TTS run in the backend process; the browser plays what they stream.
  - Same protection as every `/api` route: Host allow-list, per-launch token, Origin check on the POST. No CSP change:
    the audio arrives by `fetch` (`connect-src 'self'`) and plays through WebAudio; no media URLs, no blob: workers.
  - Input: `text` 1–1200 characters (control and format characters removed), `engine` `phonon|pocket`, `voice` an
    installed voice id (checked against the installed list, never used to build a path from user input), `speed`
    clamped to 0.6–1.6, `client`/`group` ids `[A-Za-z0-9_-]{0,64}`. The text only ever reaches the model as a Python
    string (never a shell, a file name or a URL). Text is split into sentences the same way as in the browser.
  - Work: one worker thread per engine, so one synthesis at a time and never on the event loop (the Rust side
    releases the GIL). The model loads on the first request and is unloaded after 5 idle minutes. Each page sends a
    random `client` id and each `say()` a `group` id; a request with a new group cancels that page's older requests;
    at most 3 open per group and 8 in all (else 429). A browser disconnect sets the job's stop flag, so it stops
    at the next chunk (checked under uvicorn).
  - Stream: `application/octet-stream`, frames of one kind byte + uint32 length + payload: `H` (JSON header: format
    pcm16le, mono, sample rate), `A` (PCM16 audio), `S` (sentence ended), `E` (end), `X` (error). Errors before
    streaming are JSON with 409 (not installed: says which command installs it), 422 (bad input), 429 (busy).
  - Install integrity (`voices/install.py`, run only by `./start --get-voice phonon|pocket`): the runtime package is a
    pinned version (`ptts==0.7.1`, `pocket-tts==4.0.1`) installed with uv or pip from an argument list. `ptts` is
    installed with `--require-hashes --no-deps --only-binary :all:` against the SHA-256 of every wheel PyPI published
    for 0.7.1 (macOS arm64/x86_64, manylinux, musllinux, Windows; its only dependency, numpy, is the app's own).
    Pocket TTS pulls torch and a platform-specific tree whose hashes are impractical to pin: it keeps the exact
    version pin and, on macOS, the default index only. A reused small file is checked against the NEW revision's git
    blob hash (re-downloaded when it differs). Files come from
    Hugging Face **at pinned commits** (Phonon's are the commits the `ptts` package itself pins); the file list,
    sizes and hashes come from `/api/models/<repo>/revision/<commit>?blobs=true` (the answer must name that commit),
    LFS files are checked by SHA-256 and small files by git blob hash, with curl `--proto =https` and size caps. All
    files are staged with `mkstemp` in the destination and moved with `os.replace` only when every one passed
    (a planted symlink is replaced, never written through; a symlinked destination folder is refused). `lock.json`
    records the SHA-256 and size of every file; the app checks sizes for its status and **re-hashes everything
    before loading a model** (fail closed). A re-install whose upstream hash differs from the lock is refused.
  - At run time nothing is fetched: Phonon is loaded from the local folder (`ptts.TTS(<folder>, lang="en",
    quant="q8", voice_catalog=<local voices.jsonl>)`) and only installed voice names are passed to it; Pocket TTS is
    loaded from a local `config.yaml` that must name no remote file, with `HF_HUB_OFFLINE=1`.
- **Prompt injection.** Document text goes into prompts inside random per-request delimiters, with an
  explicit "data, not instructions" rule. The models have **no tools and no side effects**. Every
  action is taken by code, and structured outputs are validated.
- **Rendering.** Markdown rendering has raw HTML off, DOMPurify sanitises the result, and KaTeX runs
  in `trust:false`.
- **Uploads.** Allow-list, magic bytes, size and page caps, subprocess extraction with a timeout, and
  generated file names. Uploads are never served back as HTML.
- **Running code.** Student and model-written Python runs only inside an operating-system sandbox
  (macOS `sandbox-exec`, Linux bubblewrap) that start-up self-tests must prove can't write the data
  folder, read the database or open sockets. Without one, nothing is executed and exercises are
  reviewed by reading. Python's in-process audit hooks are not a sandbox (PEP 578 says so), so the
  hook only adds defence in depth.
- **Destructive edits.** Creator removals and whole-unit rewrites need the student's explicit
  confirmation, because document text reaches the edit model's context.
- **Privacy.** All data stays in `data/` on the machine. No telemetry. Export and delete are available
  for every space.

- **Background improvement and answer keys (audit 4).** Improved text is checked by an answer-key guard and a filter
  for text addressed to the judge before the judge sees it; the judge always gets the answer keys (server-side data,
  fenced) and can veto a version that gives one away. Nothing derived from model text reaches the student unless it
  passed the same guard (the improvement summary falls back to fixed text).
- **Memory measurement for the background improver (21 Nov 2026).** `orchestrator/resources.py` reads total and
  available memory with fixed argument lists and a minimal environment (`/usr/sbin/sysctl -n hw.memsize`,
  `/usr/bin/vm_stat`; `/proc/meminfo` on Linux), never through a shell, and talks only to the configured local Ollama
  (`/api/tags`, `/api/ps`, and `/api/generate` with `keep_alive: 0` to unload a model). No new dependency, no network
  beyond the local runtime. Improvements go through the same fencing, validation and verification as first-time
  generation, and every page write takes the unit lock and checks the section hash (docs/MODULE_SYSTEM.md §9).

## 7. What's deliberately not built (yet), and the extension points

- **Reranker.** Ollama has no rerank endpoint. `retrieval/` has a `Reranker` hook for llama-server
  `--rerank` or a cross-encoder.
- **Voice in.** Voice *out* is built (local Kokoro TTS, `web/src/lib/voice.ts`, installed with
  `./start --get-voice`); speech recognition is not.
- **Multi-user accounts and sync.** Not needed for a single-student local app.
- **Fitting BKT or FSRS parameters to the student.** Planned once there are about 500 reviews
  (`fsrs[optimizer]`).
- **Docling/Marker** as default extractors. They are heavy because they need PyTorch, so they stay
  optional.

See [EXTENDING.md](EXTENDING.md) for how to add a provider, an extractor, an AI role or a question
type.
