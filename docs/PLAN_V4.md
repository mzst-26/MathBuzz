# Learn Anything v4: adaptive learning, lightweight AI, personalisation and course sharing

The owner's request (22 Nov 2026), verbatim: `docs/context/requests/2026-11-22-v4-adaptive-learning.md` (sections 1 to
10) plus the credit and handoff protocol (section 11) in `AGENTS.md`. This plan is the shared contract for every
workstream: interfaces here are fixed; change them only through the coordinator (record it in `WORKLOG.md`).

## 0. What already exists (audit of v3, 22 Nov)

- Progressive building: structure first, then a section queue (`modules/queue.py`, `modules/scheduler.py`); unit 1
  sections are written first. Background improver (`refine/`) with memory-aware model choice
  (`refine/resources.py`: `readMemory`, `localModels`, `needBytes`), yields to foreground work (`core/coord.py`
  `ACTIVITY`), blind judge, revisions (`section_revisions`).
- Learner data: `concepts`, `concept_edges` (prereq graph per space), `concept_sources` (chunk links), `mastery`
  (theta, spaced repetition card), `misconceptions`, `events` (generic log), `step_events`, `tutor_ratings`,
  `tutor_memory` (kinds: preference, about me, misconception, helpful answer, note). Learning maths in `learning/`.
- Module creation preferences: only `level`, `code_language`, `deadline` (`modules/blueprint.py` `cleanPrefs`).
- Tutor: `tutor/` (chat, memory, ratings, quick actions, Draw it); tools framework `tools/`; assistants
  `assistants/`. No selection-based asking, no general feedback on outputs, no engagement page, no export/import.
- Weak points for v4: background passes load whole units into context; models are chosen by memory only, never by
  the learner's needs; prompts and models are visible in settings; nothing marks facts versus uncertainty; no
  research when the user gives no material (the model writes from its own knowledge).

## 1. Research summary (details in `docs/research/V4_*.md`, written by the workstreams)

- Small models (late 2026): Qwen3 0.6B, 1.7B and 4B, Qwen3.5-4B, Gemma 4 E2B and E4B (Apache 2.0), MiniCPM5-2B,
  SmolLM3-3B, Phi-4-mini. 4-bit quantisation keeps most quality at a quarter of the memory. Practical levers here:
  routing (the smallest model that passes a role's checks), tight context (section neighbourhood, not the course),
  schema-constrained JSON output, few-shot from a different topic, check-and-repair loops, short keep-alive so
  background models leave memory. Distillation and fine-tuning are documented as a later option (needs training
  compute; the owner's Mac is the target, Lovelace HPC is not available for this).
- Sharing: a portable file package is the primary method (works over USB, email, AirDrop, LocalSend, anything).
  Optional LAN: a time-limited, token-protected, read-only download link served by the app on the local network,
  plus a QR code; LocalSend (open source, serverless LAN protocol) is recommended for device-to-device transfer of
  the package instead of reimplementing its discovery and TLS. Compared formats: SCORM and IMS Common Cartridge
  (heavy, LMS-oriented, no place for our visual specs), EPUB (reading only), a custom zip with a manifest (chosen).

## 2. Workstreams (parallel Sonnet agents; one owner per file)

| Id | Workstream | Owns (create or edit only these) | Depends on |
|---|---|---|---|
| S1 | Learning preferences and the model planner (sections 1 and 3 progressive) | `learning/preferences.py`, `ai/planner.py`, `modules/blueprint.py`, `modules/outline.py`, `api/preferences.py`, `web/src/module/create/*` (new folder; move the create form there), tests `test_preferences*.py`, `test_planner*.py` | S7 tiers file (reads it; falls back to built-in defaults) |
| S2 | Course knowledge graph and lightweight background work (section 4) | `knowledge/*` (new), `db/schema_knowledge.py`, `refine/targets.py`, `refine/passes.py`, `refine/resources.py`, `refine/settings.py`, tests `test_knowledge*.py`, `test_refine_light*.py` | none |
| S3 | Research-grounded generation (section 3) | `research/*` (new), `ingest/web.py`, `api/research.py`, `web/src/research/*`, tests `test_research*.py` | S2 `knowledge.sources` interface (writes source rows through it) |
| S4 | Selection tutor and contextual chat (section 5) | `tutor/chat.py`, `tutor/prompts.py`, `tutor/selection.py` (new), `api/tutor.py`, `web/src/tutor/*`, `web/src/unit/selection.ts` (new), tests `test_selection*.py` | S2 `contextFor`, S5 `profileSummary` (both optional imports with fallbacks) |
| S5 | Feedback, learner profile and Engagement Centre (sections 6 and 7) | `engagement/*` (new), `db/schema_engagement.py`, `api/engagement.py`, `web/src/engagement/*`, `web/src/kit/Feedback.tsx` (new), tests `test_engagement*.py` | none |
| S6 | Course packages and sharing (section 8) | `sharing/*` (new), `db/schema_sharing.py`, `api/sharing.py`, `web/src/sharing/*`, `docs/research/V4_SHARING.md`, tests `test_sharing*.py` | none |
| S7 | Lightweight model research and benchmarks (section 2 and 10 measurements) | `bench/*` (new, top level), `ai/tiers.json`, `ai/tiers.py`, `docs/research/V4_MODELS.md`, tests `test_tiers*.py`, `test_bench*.py` | none |

Files nobody owns (`app.py`, `context.py`, `db/migrations.py`, `UnitPage.tsx`, `App.tsx`, routes, nav, `pyproject`,
`web/package.json`) are changed only by the coordinator in the integration step. A workstream that needs a change
there writes it as a numbered item in its `docs/tasks/<id>.md` under "For the coordinator".
New API modules expose `routes = [...]` (Starlette) and are registered by the coordinator in `app.py` `apiAreas`.
Tests register routes themselves through `tests/testing.py` helpers.

## 3. Shared interfaces (fixed)

Python (owner's style: camelCase, plain dicts, no type hints):

- S7 `ai/tiers.py`: `loadTiers()` returns `{"tiers": {"tiny": [...], "small": [...], "medium": [...], "large":
  [...]}, "roles": {role: {"min": tier, "prefer": tier}}}` where each tier lists Ollama tags in preference order;
  `pickModel(role, available, freeBytes, quality)` returns a tag or None (quality is "fast", "balanced" or "best").
  Roles: blueprint, outline, section, checks, tutor, refineExplain, refineDesign, refineCode, judge, summary,
  research, embed.
- S1 `learning/preferences.py`: `preferenceSchema` (JSON Schema), `defaultPreferences`, `cleanPreferences(raw)`
  returns (prefs, errors). Fields: `pace` (quick, steady, thorough), `length` (short, standard, extensive), `depth`
  (overview, working, expert), `chunk` (small, medium, large: information at once), `detail` (light, balanced,
  rich), `sessionMinutes` (5 to 120), plus the existing `level`, `codeLanguage`, `deadline`.
  `ai/planner.py`: `planBuild(prefs, hardware, profileHint)` returns `{"units": n, "sectionsPerUnit": n,
  "stepsPerSection": n, "wordsPerStep": n, "quality": q, "models": {role: tag}, "firstReady": "unit1-section1",
  "deeperLater": bool}`; hardware from `refine.resources.readMemory()` and `localModels(ctx)`. No model names ever
  reach the learner's screens (only in Settings > Advanced, collapsed).
- S2 `knowledge/`: `syncModule(db, spaceId)` keeps section nodes current after writes; `contextFor(db, unitId,
  sectionId, budgetChars=2400)` returns `{"section": {...}, "previous": summary, "next": summary,
  "prerequisites": [...], "concepts": [...], "sources": [...], "glossary": [...]}`; `addSource(db, spaceId,
  sectionId, source)` where source is `{"kind": "document"|"web"|"kiwix"|"model", "title", "url", "chunkIds",
  "trust": "established"|"uncertain"}`; `findIssues(db, spaceId, limit)` returns inconsistency and gap records.
- S5 `engagement/`: `record(db, spaceId, kind, payload)` (kinds: question, selection, feedback, exercise,
  completion, revision, struggle, view); `saveFeedback(db, spaceId, target, verdict, note)` with target `{"kind":
  "section"|"step"|"visual"|"tutor"|"exercise"|"video"|"answer", "id": str, "unitId": str}`; `learnerProfile(db,
  spaceId)` returns `{"understood": [...], "struggling": [...], "gaps": [...], "misconceptions": [...],
  "revisionDue": [...], "curious": [...], "recommendation": {"pace", "chunk", "difficulty"}}` where each concept
  item says `evidence` ("demonstrated" or "assumed") and `corrected` (true when the learner overrode it);
  `profileSummary(db, spaceId, budgetChars=600)` for prompts; `correctProfile(db, spaceId, conceptId, state)`.
- S3 `research/`: `gather(ctx, spaceId, request, prefs)` returns `{"documents": [ids], "sufficient": bool,
  "questions": [...], "sources": [...]}`; local first (existing documents, Kiwix tool), web only when the learner
  allowed it in Settings and only from `research/allowlist.json`; never invents: insufficient means questions.
- S6 `sharing/`: `exportCourse(db, dataDir, spaceId)` returns a path to `<slug>.lacourse`; `inspectPackage(path)`
  returns a preview or a list of clear errors; `importCourse(db, dataDir, path, mode)` with mode "copy" or
  "replace:<spaceId>" (never silent overwrite).
- Frontend: `web/src/kit/Feedback.tsx` exports `<Feedback target={...} />` (thumbs up, thumbs down, optional note);
  `web/src/unit/selection.ts` exports `useSelectionAsk()` returning the selection anchor `{unitId, sectionId,
  stepId, blockIndex, kind: "text"|"visual"|"code"|"chart"|"table", text, specSummary}`.

## 4. Course package format (S6 detail)

`<slug>.lacourse` is a zip: `manifest.json` (`format: "learn-anything.course"`, `packageVersion: 1`,
`schemaVersion`, `courseId` (uuid), `title`, `createdAt`, `createdWith`, `files: [{path, sha256, size, kind}]`),
`course.json` (structure and content only), `assets/<sha256>.<ext>`. Built from an allow list of fields (never a
dump of tables), so chats, memory, progress, engagement, feedback, notes, settings, background history, and
videos are excluded by construction; a test asserts none of them appear. Import: size and entry-count limits,
compression-ratio limit, flat names only from the manifest, hashes verified, JSON Schema validation, upgrade chain
for older versions, preview before import, choice of copy or replace.

## 5. Order and integration

1. All seven workstreams in parallel (disjoint files).
2. Coordinator integration: register APIs and migrations (8 knowledge, 9 engagement, 10 sharing; stubs already in
   `db/schema_*.py`), mount `<Feedback>`, selection asking, the create-form preferences, Engagement Centre and
   Share in navigation; wire `contextFor` into section writing and the tutor, `profileSummary` into prompts,
   `learnerProfile().recommendation` into `planBuild`.
3. Full checks: `bash tools/check_all.sh`, `npm run check:layout`, benchmark smoke run (fake provider), latency to
   first section and background memory measured with `bench/` on the Mac with the owner's models.
4. Audit, docs, handoff, sync to the Mac.

## 6. Definition of done (every task)

Owner's style (`docs/CODE_STYLE.md`), stylecheck 0, files of 500 lines or fewer, unittest tests written first for
behaviour, integration test through the HTTP API, no network calls in tests, nothing leaves the machine unless the
learner switched web research on, `docs/tasks/<id>.md` updated with done, left and test results.
