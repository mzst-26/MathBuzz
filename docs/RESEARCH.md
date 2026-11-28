# Research notes (November 2026)

Four independent research passes were run before any code was written: local inference, document
intelligence, learning science, and application architecture. Each pass searched current sources.
This file keeps only the findings that drove a decision. Version numbers are as they stood on
20 November 2026.

## A. Local inference on Apple Silicon

**Runtime**

- **Ollama** became the default because of these features:
  - Since v0.30 it runs MLX by default on Macs with 32 GB or more, and llama.cpp Metal below that.
  - It supports JSON-schema `format` (constrained decoding), `/api/embed`, vision input, a `think`
    toggle, and `OLLAMA_NUM_PARALLEL`.
  - It has **no rerank endpoint**.
- **llama.cpp `llama-server`** has the widest feature set: rerank, GBNF grammars, parallel slots,
  and a reasoning budget. It takes more setup.
- **LM Studio** offers MLX with schema-constrained output, and warns that models under 7B may not
  hold a schema.
- Decision: one provider interface, with an adapter for Ollama's native API and one for any
  OpenAI-compatible `/v1` server.

**Model families listed on ollama.com in Nov 2026**

The researcher could not confirm these tags by pulling them. The app therefore auto-detects
installed models and never hard-requires a tag.

- **Tutor:** qwen3.8:27b, qwen3.6:35b (MoE), gemma4:26b (MoE) or gemma4:12b, qwen3.5:9b.
- **Fast/grader:** qwen3.5:4b, qwen3.5:2b, with thinking off. Step up to 9b for grading accuracy.
- **OCR:**
  - glm-ocr (0.9B) is strong on formulas and tables.
  - Use a general VLM for handwriting, such as qwen3.5 or gemma4 with vision.
- **Embeddings:** qwen3-embedding:0.6b (multilingual), embeddinggemma-2, bge-m3. Older installs often
  have nomic-embed-text, which the app also accepts.

**Pitfalls**

- Ollama's default context is 4K on machines under 24 GB, and it silently truncates. Set `num_ctx`
  on every request.
- Thinking combined with `format` misbehaves on some models, so turn thinking off for structured
  calls.
- Truncated output (from `num_predict`) breaks JSON, so set it explicitly.
- Grammars guarantee syntax, not correctness. Validate, repair and escalate.

Sources:

- https://ollama.com/blog/mlx-apple-silicon
- https://docs.ollama.com/capabilities/structured-outputs
- https://docs.ollama.com/capabilities/thinking
- https://docs.ollama.com/context-length
- https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md
- https://lmstudio.ai/docs/developer/core/structured-output
- https://github.com/ollama/ollama/issues/14645

## B. Document intelligence

**Extractors compared**

| Tool | Quality | Weight | Licence | Verdict |
|---|---|---|---|---|
| pypdfium2 | text, TOC, page labels, rendering | pip, tiny | Apache/BSD | **default PDF** |
| PyMuPDF / pymupdf4llm 2.1 (built-in layout model since Mar 2026) | very good born-digital | pip, light | **AGPL-3.0** | optional extra (licence) |
| Docling (IBM) | strong layout/tables/formulas, provenance | torch + weights | MIT | optional high-fidelity tier |
| Marker/Surya | high (olmOCR-Bench 76.1) | torch | code Apache, **weights OpenRAIL-M** | not bundled |
| MinerU | high, maths-heavy | heavy | custom licence | not bundled |
| MarkItDown | low fidelity | light | MIT | not needed (we parse DOCX/PPTX directly) |
| GLM-OCR / granite-docling / Qwen-VL via Ollama | best for scans/formulas | 1–10 GB | various | **per-page vision fallback** |

**Rules adopted**

- When to send a page to a vision model:
  - it has no text layer;
  - its text is garbled (`(cid:N)` or U+FFFD);
  - it has fewer than about 200 characters while images cover most of the page;
  - it is a photo or handwriting upload.
- Guard the vision output by capping tokens and detecting repetition loops. Mark the chunk
  `extractor=vision` so the UI can show lower confidence.
- Chunking:
  - Split on structure first, with 300–700 tokens per chunk and about 1,000 maximum.
  - Never split equations or code.
  - Prefix each chunk with its heading path.
  - Keep page and slide anchors for citations.

Sources:

- https://artifex.com/blog/introducing-the-new-pymupdf4llm-now-including-layout
- https://github.com/docling-project/docling
- https://github.com/datalab-to/marker/releases
- https://ibm.com/new/announcements/granite-docling-end-to-end-document-conversion
- https://github.com/microsoft/markitdown
- https://www.buildwithmatija.com/blog/run-glm-ocr-macbook-ollama

## C. Learning science and adaptive algorithms

**Learner model: Elo/IRT with a decaying K**

- Pelánek: extended Elo is competitive with PFA and BKT, and it works from the student's first
  answer.
- BKT, PFA and DKT need data from a population of students, which a generated curriculum doesn't
  have.
- The equations and mastery rule are in ARCHITECTURE.md §3.

**Spaced repetition: FSRS (py-fsrs 6.3.3)**

- FSRS beats SM-2 because it models retrievability.
- Cards are per concept, with a fresh question at each review.
- Only mastered concepts are scheduled.

**Evidence from AI tutors**

- **Kestin et al., Sci Rep 2025 (Harvard physics RCT).** The AI tutor beat active learning by
  0.73–1.3 SD. Pre-written solution steps, structured walk-throughs and cognitive-load rules were
  the keys.
- **Bastani et al., PNAS 2025.** Unrestricted GPT: practice +48% but exam −17%. Hint-only tutor:
  practice +127% and exam unchanged. Answer-giving has to be gated.
- **Eedi with LearnLM.** Its Socratic drafts were mostly approved by human tutors.
- **Khanmigo cluster RCT.** Effects were small. Students rarely asked for help after an error, so
  the system has to take the initiative.

**Assessment**

- LLM grading agreement falls sharply as scales get finer. Use 3 levels, an analytic rubric, a
  reference answer and multiple samples. Defer the grade if the samples disagree.
- **Misconception detection.** The "correct answer trap" is a real problem: a right answer can come
  from flawed reasoning. Write each distractor from a named misconception and seed a per-concept
  misconception list.
- **Question quality.** LLM multiple-choice questions more often have several correct answers or
  give the answer away. Add a blind-solve check, check option lengths, and randomise the answer
  position.

**Concept maps**

- Prerequisite edges from LLMs are noisy.
- Enforce a DAG, remove transitive edges, and revise edges from learning data.
- Choose the next concept by zone of proximal development, targeting predicted success ≈ 0.7.

Sources:

- https://pmc.ncbi.nlm.nih.gov/articles/PMC12179260/
- https://knowledge.wharton.upenn.edu/article/without-guardrails-generative-ai-can-harm-education/
- https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf
- https://pypi.org/project/fsrs
- https://www.nber.org/papers/w35620
- https://arxiv.org/abs/2412.16429v3
- https://ar5iv.labs.arxiv.org/html/2312.03173

## D. Application architecture

**Orchestration**

- Build a thin typed pipeline: Pydantic schema → constrained decoding → validate → repair-retry →
  escalate.
- LangGraph pulls in the LangChain dependency tree. LlamaIndex is heavy. BAML is pre-1.0 and needs
  code generation. DSPy suits offline prompt tuning only. PydanticAI is good but releases almost
  daily.

**Storage**

- SQLite FTS5 plus vectors, combined with reciprocal rank fusion (k = 60).
- sqlite-vec is pre-1.0, so vector search sits behind an interface. NumPy brute force is fine at
  personal scale.
- Kùzu was archived on 10 Oct 2025, so the graph uses relational tables.
- GraphRAG/LightRAG is poor value with local models.

**Web stack**

- FastAPI with its native SSE support.
- A jobs table plus an asyncio worker instead of Redis.
- Packaged with uv.
- Svelte 5 and React 19 are both sound. React was chosen for ecosystem familiarity, and the runtime
  dependency count is kept small instead.

**Security**

- OWASP LLM01: treat retrieved text as data and give the model no side-effecting tools.
- Bind to localhost, check `Host`/`Origin`, require a per-launch token, set a strict CSP, and
  sanitise markdown.

Sources:

- https://docs.ollama.com/capabilities/structured-outputs
- https://fastapi.tiangolo.com/tutorial/server-sent-events/
- https://www.theregister.com/2025/10/14/kuzudb_abandoned/
- https://github.com/asg017/sqlite-vec/releases
- https://simonwillison.net/2024/Oct/4/hybrid-full-text-search-and-vector-search-with-sqlite/
- https://genai.owasp.org/llmrisk/llm01-prompt-injection/
