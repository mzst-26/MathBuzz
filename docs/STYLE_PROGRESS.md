# STYLE_PROGRESS.md: the v3 style refactor, file by file

Status of every backend Python file (PLAN_V3 phase P3). `tools/check_all.sh` runs the style checker on every row
whose status is `converted`, so keep this table current: a wave flips its rows from `pending` to `converted` (and adds
rows for new files it creates, removes rows for files it deletes) as part of finishing a file.

Statuses: **converted** (follows docs/CODE_STYLE.md, checked), **pending** (not converted yet, owner wave in the
third column), **compat** (temporary alias or adapter, deleted in the cleanup pass, not checked).

How to convert: docs/CONVERSION_GUIDE.md. Rules for every wave: edit only your own rows' files (and new files you
create inside your area); keep old names working for everyone else; `tools/check_all.sh --backend` green before you
report; no file over 500 lines.

## Phase 1 (foundation, done 21 Nov 2026)

The shared core is converted: `core/` (schema, compat, ids, text, jobs, coord), `config.py`, `context.py`, `db/`
(migrations, store), `preflight.py`, `ai/` (providers, router, errors, fence, replies, catalog, roles, fake/),
`api/security.py`, `api/http.py`, `app.py` (Starlette; `main.py` is a shim) and their tests (unittest:
test_core_schema, test_core_store, test_core_ai, test_core_app, test_providers; shared builders in tests/testing.py).
FastAPI routers of unconverted areas run through `api/legacy.py`.

## Phase 2: five parallel waves (disjoint files)

| Wave | Area | Files (source) | Tests | Main splits |
|---|---|---|---|---|
| A | modules | ai/module_roles.py, ai/module_schema.py, ai/fake_module.py, orchestrator/modules.py, module_verify.py, exercises.py, explain_check.py, orchestrator/__init__.py, api/modules.py | test_modules, test_section_queue, test_module_verify, test_exercises, test_audit4 | modules.py into `modules/` package; module_roles, module_schema, module_verify under 500 lines |
| B | videos and scenes | ai/video_roles.py, ai/scene_roles.py, ai/fake_video.py, orchestrator/videos.py, recipes.py, scenes.py, speak.py, video_facts.py, api/videos.py | test_videos, test_recipes, test_realrun_nov21, test_audit_nov21 | videos.py into `videos/`; recipes.py under 500 lines |
| C | background improver | ai/refine_roles.py, ai/fake_refine.py, orchestrator/refine.py, resources.py, api/refine.py | test_refine | refine.py into `refine/` |
| D | voices and the OS sandbox | voices/*, voice.py, voice_install.py, orchestrator/sandbox.py, sandbox_check.py | test_voices, test_voice_explain, test_sandbox | sandbox.py under 500 lines |
| E | spaces, documents, tutor, learning | ingest/*, retrieval/*, learning/*, orchestrator/curriculum.py, learner.py, practice.py, tutor.py, api/routes.py | test_journey, test_learning, test_ai_ingest_security, test_audit_regressions | api/routes.py into api/system, spaces, documents, tutor, concepts, practice |

Notes on the boundaries:
- The fake responders for ScenePick and SceneSlots live in A's `ai/fake_module.py` today; B may add
  `ai/fake/scenes.py` with a `responders` dict (it wins over the old dispatch) instead of editing A's file.
- E's `api/routes.py` exports `ctx_of`, `sse` and `_space`, which `api/modules.py` (A), `api/videos.py` (B) and
  `api/refine.py` (C) import: E keeps those names (aliases) until the cleanup pass; A, B and C may stop importing them
  (`request.app.state.ctx` replaces `ctx_of`).
- Old role names (`ConceptPlan`, `QuestionSet`, `validate_questions`, ...) come from `ai/roles_legacy.py` through
  `ai/roles.py`; A and E switch their callers to `askJson` with `conceptPlanSchema`, `questionSetSchema`,
  `checkPlan`, `checkQuestions` (dict access) when they convert.
- `app.py` (core) imports `Ingestor` (E), `Sandbox` (D), `UnitScheduler` (A), `VideoScheduler` (B), `Improver` (C),
  `TTSService` (D), `Retriever` (E): keep those names and their `start/stop/submit/ready/close` methods (or aliases).

## Phase 3: cleanup pass (done 22 Nov 2026)

Done by the integration agent: every `#compat until the cleanup pass` block, every compat file (`api/legacy.py`,
`api/routes.py`, `ai/legacy.py`, `ai/roles_legacy.py`, `ai/module_roles.py`, `ai/module_roles_legacy.py`,
`ai/refine_legacy.py`, `ai/module_compat.py`, `ai/fake_module.py`, `ai/fake_refine.py`, `ai/fake_video.py`, `jobs.py`,
`main.py`, `orchestrator/coord.py`, `orchestrator/modules.py`, `orchestrator/module_verify.py`,
`orchestrator/refine.py`, `orchestrator/resources.py`, `refine/compat.py`, `core/compat.py` (OldNames),
`voices/oldnames.py`, `tests/conftest.py`) is gone; fastapi and pydantic are out of pyproject. Every row below is
converted and `tools/stylecheck.py` reports 0 violations on all backend Python files (tool templates excluded).

## Files

| File | Status | Owner | Lines | Notes |
|---|---|---|---|---|
| `tools/stylecheck.py` | converted | core | 445 | compat block exemption added (camel-case only, marker to next blank line) |
| `tools/test_stylecheck.py` | converted | core | 355 | |
| `backend/mathbuzz/__init__.py` | converted | core | 0 |  |
| `backend/mathbuzz/ai/__init__.py` | converted | core | 0 |  |
| `backend/mathbuzz/ai/catalog.py` | converted | core | 152 |  |
| `backend/mathbuzz/ai/errors.py` | converted | core | 45 |  |
| `backend/mathbuzz/ai/fake/__init__.py` | converted | core | 5 |  |
| `backend/mathbuzz/ai/fake/basics.py` | converted | core | 195 |  |
| `backend/mathbuzz/ai/fake/explain.py` | converted | core | 55 |  |
| `backend/mathbuzz/ai/fake/provider.py` | converted | core | 116 |  |
| `backend/mathbuzz/ai/fake/words.py` | converted | core | 56 |  |
| `backend/mathbuzz/ai/fence.py` | converted | core | 14 |  |
| `backend/mathbuzz/ai/module_schema.py` | converted | A | 174 | api view schemas; old model names are SchemaModel objects (model_validate) |
| `backend/mathbuzz/ai/providers.py` | converted | core | 367 | tutor port: topP, topK, repeatPenalty and stats on GenOptions |
| `backend/mathbuzz/ai/refine_roles.py` | converted | C | 127 | prompts only; old names and the old pydantic classes (lazy, from refine_legacy.py) kept as compat |
| `backend/mathbuzz/ai/replies.py` | converted | core | 47 |  |
| `backend/mathbuzz/ai/roles.py` | converted | core | 385 |  |
| `backend/mathbuzz/ai/router.py` | converted | core | 434 | tutor port: model, sampling and stats on streamText/askText, Router.models |
| `backend/mathbuzz/ai/scene_roles.py` | converted | B | 56 |  |
| `backend/mathbuzz/ai/video_roles.py` | converted | B | 261 |  |
| `backend/mathbuzz/api/__init__.py` | converted | core | 0 |  |
| `backend/mathbuzz/api/http.py` | converted | core | 107 |  |
| `backend/mathbuzz/api/modules.py` | converted | A | 300 | Starlette routes, no FastAPI router |
| `backend/mathbuzz/api/refine.py` | converted | C | 151 | Starlette routes |
| `backend/mathbuzz/api/security.py` | converted | core | 68 |  |
| `backend/mathbuzz/api/videos.py` | converted | B | 110 |  |
| `backend/mathbuzz/app.py` | converted | core | 298 |  |
| `backend/mathbuzz/config.py` | converted | core | 140 |  |
| `backend/mathbuzz/context.py` | converted | core | 23 |  |
| `backend/mathbuzz/core/__init__.py` | converted | core | 0 |  |
| `backend/mathbuzz/core/coord.py` | converted | core | 147 |  |
| `backend/mathbuzz/core/ids.py` | converted | core | 13 |  |
| `backend/mathbuzz/core/jobs.py` | converted | core | 115 |  |
| `backend/mathbuzz/core/schema.py` | converted | core | 143 |  |
| `backend/mathbuzz/core/text.py` | converted | core | 68 |  |
| `backend/mathbuzz/db/__init__.py` | converted | core | 5 |  |
| `backend/mathbuzz/db/migrations.py` | converted | core | 410 | migration 7: tutor_ratings, tutor_arena, tutor_adapt, tutor_memory |
| `backend/mathbuzz/db/store.py` | converted | core | 136 |  |
| `backend/mathbuzz/ingest/__init__.py` | converted | E | 0 |  |
| `backend/mathbuzz/ingest/chunking.py` | converted | E | 227 |  |
| `backend/mathbuzz/ingest/extract.py` | converted | E | 78 |  |
| `backend/mathbuzz/ingest/pipeline.py` | converted | E | 243 |  |
| `backend/mathbuzz/learning/__init__.py` | converted | E | 0 |  |
| `backend/mathbuzz/learning/bandit.py` | converted | E | 32 |  |
| `backend/mathbuzz/learning/graph.py` | converted | E | 191 |  |
| `backend/mathbuzz/learning/mastery.py` | converted | E | 115 |  |
| `backend/mathbuzz/learning/scheduling.py` | converted | E | 62 |  |
| `backend/mathbuzz/orchestrator/__init__.py` | converted | A | 0 |  |
| `backend/mathbuzz/orchestrator/curriculum.py` | converted | E | 397 |  |
| `backend/mathbuzz/orchestrator/exercises.py` | converted | A | 211 | runPython, askJson grade; run_python and real_attempts kept |
| `backend/mathbuzz/orchestrator/explain_check.py` | converted | A | 430 | schema dict + checkReply; ExplainCheck is a SchemaModel (callable) |
| `backend/mathbuzz/orchestrator/learner.py` | converted | E | 284 |  |
| `backend/mathbuzz/orchestrator/practice.py` | converted | E | 407 |  |
| `backend/mathbuzz/orchestrator/recipes.py` | converted | B | 74 | facade, split into recipe_catalogue/calc/validate/fit |
| `backend/mathbuzz/orchestrator/sandbox.py` | converted | D | 435 | harness moved to orchestrator/harness.py (read as text, run with -I -S -c); `wrapCommand`, `toolStatus` for tool processes; compat `run_tests` |
| `backend/mathbuzz/orchestrator/scenes.py` | converted | B | 112 |  |
| `backend/mathbuzz/orchestrator/speak.py` | converted | B | 168 |  |
| `backend/mathbuzz/orchestrator/video_facts.py` | converted | B | 224 |  |
| `backend/mathbuzz/preflight.py` | converted | core | 68 |  |
| `backend/mathbuzz/retrieval/__init__.py` | converted | E | 0 |  |
| `backend/mathbuzz/retrieval/search.py` | converted | E | 213 |  |
| `backend/mathbuzz/sandbox_check.py` | converted | D | 81 |  |
| `backend/mathbuzz/voice.py` | converted | D | 128 | Starlette routes; compat `VOICE_BYTES`, `voice_status` |
| `backend/mathbuzz/voice_install.py` | converted | D | 419 | kokoro installer + CLI (phonon, pocket, kokoro, kitten, piper); old names via voices/oldnames.py (readable and patchable) |
| `backend/mathbuzz/voices/__init__.py` | converted | D | 1 |  |
| `backend/mathbuzz/voices/api.py` | converted | D | 213 | Starlette: /api/tts, /api/tts/voices, /api/voices/install (GET, POST); compat `voices_listing` |
| `backend/mathbuzz/voices/base.py` | converted | D | 248 |  |
| `backend/mathbuzz/voices/install.py` | converted | D | 337 | phonon + pocket installers and pinned packages; HF fetch moved to voices/hub.py; old names via voices/oldnames.py |
| `backend/mathbuzz/voices/phonon.py` | converted | D | 141 |  |
| `backend/mathbuzz/voices/pocket.py` | converted | D | 124 |  |
| `backend/mathbuzz/voices/service.py` | converted | D | 187 | engines phonon, pocket, kitten, piper; holds the InstallManager |
| `backend/mathbuzz/voices/store.py` | converted | D | 140 |  |
| `backend/mathbuzz/voices/stretch.py` | converted | D | 55 |  |
| `backend/mathbuzz/voices/text.py` | converted | D | 100 |  |
| `backend/mathbuzz/orchestrator/harness.py` | converted | D | 315 | new: the exercise checker program (was the HARNESS string) |
| `backend/mathbuzz/orchestrator/toolwrap.py` | converted | D | 171 | new: OS sandbox commands for tool processes (bwrap, sandbox-exec with child processes) and their self test |
| `backend/tests/test_sandbox_tools.py` | converted | D | 128 | new |
| `backend/mathbuzz/voices/hub.py` | converted | D | 303 | new: Hugging Face pinned-commit fetch and checks (from install.py) |
| `backend/mathbuzz/voices/installs.py` | converted | D | 143 | new: background installer for POST /api/voices/install |
| `backend/mathbuzz/voices/kitten.py` | converted | D | 162 | new: Kitten TTS 0.8 engine, worker process in its own runtime |
| `backend/mathbuzz/voices/kittenworker.py` | converted | D | 72 | new: runs inside the Kitten runtime python |
| `backend/mathbuzz/voices/piper.py` | converted | D | 198 | new: Piper engine, piper CLI subprocess only (GPL-3.0, never imported) |
| `backend/mathbuzz/voices/process.py` | converted | D | 134 | new: helpers for out-of-process engines |
| `backend/mathbuzz/voices/standalone.py` | converted | D | 346 | new: Kitten and Piper installers (own runtimes, pinned wheel hashes) |
| `backend/tests/test_voice_engines.py` | converted | D | 294 | new |
| `backend/tests/test_voice_install.py` | converted | D | 399 | new |
| `backend/tests/test_voice_jobs.py` | converted | D | 116 | new |
| `backend/tests/voicefakes.py` | converted | D | 285 | new: shared fakes of the voice tests |
| `backend/tests/test_ai_ingest_security.py` | converted | E | 202 |  |
| `backend/tests/test_audit4.py` | converted | A | 438 | module side of audit 4 (A, C, F, G, M1, M2, M9) |
| `backend/tests/test_audit_nov21.py` | converted | B | 332 |  |
| `backend/tests/test_audit_regressions.py` | converted | E | 235 |  |
| `backend/tests/test_core_ai.py` | converted | core | 280 |  |
| `backend/tests/test_core_app.py` | converted | core | 178 |  |
| `backend/tests/test_core_schema.py` | converted | core | 117 |  |
| `backend/tests/test_core_store.py` | converted | core | 177 |  |
| `backend/tests/test_exercises.py` | converted | A | 147 |  |
| `backend/tests/test_journey.py` | converted | E | 302 |  |
| `backend/tests/test_learning.py` | converted | E | 158 |  |
| `backend/mathbuzz/ingest/units.py` | converted | E | 74 | new in the wave E split |
| `backend/mathbuzz/ingest/pdf.py` | converted | E | 184 | new in the wave E split |
| `backend/mathbuzz/ingest/office.py` | converted | E | 147 | new in the wave E split |
| `backend/mathbuzz/ingest/web.py` | converted | E | 126 | new in the wave E split |
| `backend/mathbuzz/ingest/markdown.py` | converted | E | 83 | new in the wave E split |
| `backend/mathbuzz/ingest/isolate.py` | converted | E | 90 | new in the wave E split |
| `backend/mathbuzz/orchestrator/policy.py` | converted | E | 104 | new in the wave E split |
| `backend/mathbuzz/tutor/__init__.py` | converted | E | 5 | new in the wave E split |
| `backend/mathbuzz/tutor/prompts.py` | converted | E | 40 | new in the wave E split |
| `backend/mathbuzz/tutor/sources.py` | converted | E | 62 | new in the wave E split |
| `backend/mathbuzz/tutor/store.py` | converted | E | 61 | new in the wave E split |
| `backend/mathbuzz/tutor/lessons.py` | converted | E | 93 | new in the wave E split |
| `backend/mathbuzz/tutor/chat.py` | converted | E | 294 | new in the wave E split; extended by the tutor port (model, chip, page, step, reasons) |
| `backend/mathbuzz/api/shared.py` | converted | E | 70 | new in the wave E split |
| `backend/mathbuzz/api/system.py` | converted | E | 50 | new in the wave E split |
| `backend/mathbuzz/api/spaces.py` | converted | E | 168 | new in the wave E split |
| `backend/mathbuzz/api/documents.py` | converted | E | 186 | new in the wave E split |
| `backend/mathbuzz/api/tutor.py` | converted | E | 129 | new in the wave E split; extended by the tutor port (model, chip, page, step, reasons) |
| `backend/mathbuzz/tutor/models.py` | converted | tutor | 103 | tutor port: installed chat models, display names, pickAuto, autoLine |
| `backend/mathbuzz/tutor/scores.py` | converted | tutor | 204 | tutor port: helpful rate, Bradley-Terry, scoreboard, median (Study Hub vectors) |
| `backend/mathbuzz/tutor/ratings.py` | converted | tutor | 52 | tutor port: tutor_ratings and voted tutor_arena rows |
| `backend/mathbuzz/tutor/adapt.py` | converted | tutor | 183 | tutor port: automatic adjustments, tutor_adapt |
| `backend/mathbuzz/tutor/memory.py` | converted | tutor | 347 | tutor port: memory rules (pure), commands, sanitize, retrieval |
| `backend/mathbuzz/tutor/memstore.py` | converted | tutor | 203 | tutor port: tutor_memory store, answer keys from questions |
| `backend/mathbuzz/tutor/feedback.py` | converted | tutor | 70 | tutor port: rating per model, helpful answers, preferences |
| `backend/mathbuzz/tutor/prep.py` | converted | tutor | 70 | tutor port: model choice, memory and settings of one answer |
| `backend/mathbuzz/tutor/quick.py` | converted | tutor | 96 | tutor port: quick action chips from the assistant profile |
| `backend/mathbuzz/tutor/compare.py` | converted | tutor | 122 | tutor port: blind A/B Compare and the vote |
| `backend/mathbuzz/tutor/drawit.py` | converted | tutor | 261 | tutor port: Draw it spec validation, schema, prompt, drawFor |
| `backend/mathbuzz/tutor/formula.py` | converted | tutor | 271 | tutor port: safe formula parser for Draw it |
| `backend/mathbuzz/api/tutor_models.py` | converted | tutor | 193 | tutor port: models, board, adapt reset, quick, compare, vote, draw routes |
| `backend/mathbuzz/api/tutor_memory.py` | converted | tutor | 167 | tutor port: memory routes |
| `backend/mathbuzz/ai/fake/tutor.py` | converted | tutor | 18 | tutor port: fake DrawSpec responder |
| `backend/tests/test_tutor_scores.py` | converted | tutor | 135 | tutor port |
| `backend/tests/test_tutor_adapt.py` | converted | tutor | 66 | tutor port |
| `backend/tests/test_tutor_memory.py` | converted | tutor | 193 | tutor port |
| `backend/tests/test_tutor_drawit.py` | converted | tutor | 99 | tutor port |
| `backend/tests/test_tutor_router.py` | converted | tutor | 99 | tutor port: model override, sampling, stats |
| `backend/tests/test_tutor_api.py` | converted | tutor | 233 | tutor port |
| `backend/mathbuzz/api/concepts.py` | converted | E | 193 | new in the wave E split |
| `backend/mathbuzz/api/practice.py` | converted | E | 219 | new in the wave E split |
| `backend/tests/test_module_verify.py` | converted | A | 334 | dict drafts; one compat test for check_code on pydantic |
| `backend/tests/test_modules.py` | converted | A | 295 | contract + journey; exports create, wait_ready, db for other tests |
| `backend/tests/test_providers.py` | converted | core | 156 |  |
| `backend/tests/test_realrun_nov21.py` | converted | B | 472 |  |
| `backend/tests/test_recipes.py` | converted | B | 273 |  |
| `backend/tests/test_refine.py` | converted | C | 446 | end to end; exports the old helper names for test_audit4 |
| `backend/tests/test_sandbox.py` | converted | D | 253 |  |
| `backend/tests/test_section_queue.py` | converted | A | 412 |  |
| `backend/tests/test_videos.py` | converted | B | 471 |  |
| `backend/tests/test_voice_explain.py` | converted | D | 473 | compat `_npy`, `_unit`, `fake_model` (test_audit_nov21) |
| `backend/tests/test_voices.py` | converted | D | 473 | split: test_voice_engines, test_voice_install, test_voice_jobs, voicefakes |
| `backend/tests/testing.py` | converted | core | 125 |  |
| `backend/mathbuzz/ai/fake/refine.py` | converted | C | 272 | fake responders (RefineCritique, SectionPatch, RefineJudge) |
| `backend/mathbuzz/ai/refine_schema.py` | converted | C | 483 | schemas and PatchChecker |
| `backend/mathbuzz/ai/refine_view.py` | converted | C | 250 | section text for prompts, diffView |
| `backend/mathbuzz/refine/__init__.py` | converted | C | 1 |  |
| `backend/mathbuzz/refine/bridge.py` | converted | C | 202 | the only place that touches modules, videos, curriculum (still pydantic drafts there) |
| `backend/mathbuzz/refine/guard.py` | converted | C | 293 | answer key guard, judge addressing filter |
| `backend/mathbuzz/refine/judge.py` | converted | C | 132 | decide and the blind comparison |
| `backend/mathbuzz/refine/loop.py` | converted | C | 189 | Improver |
| `backend/mathbuzz/refine/passes.py` | converted | C | 356 | one improvement |
| `backend/mathbuzz/refine/resources.py` | converted | C | 470 | memory aware plan |
| `backend/mathbuzz/refine/revisions.py` | converted | C | 254 | record, prune, versions and restore |
| `backend/mathbuzz/refine/service.py` | converted | C | 89 | RefineService |
| `backend/mathbuzz/refine/settings.py` | converted | C | 74 | settings, limits, Yielded, Rejected |
| `backend/mathbuzz/refine/targets.py` | converted | C | 361 | Target and Picker |
| `backend/mathbuzz/refine/writer.py` | converted | C | 248 | applyPatch and writeRevision |
| `backend/tests/test_refine_units.py` | converted | C | 474 | pure tests, api without a module |
| `backend/tests/test_refine_kinds.py` | converted | C | 140 | every pass kind, code sandbox |
| `backend/tests/test_refine_flow.py` | converted | C | 204 | whole improver flow on a hand-made page |

| `backend/mathbuzz/orchestrator/recipe_catalogue.py` | converted | B | 313 | catalogue, cards, example bank |
| `backend/mathbuzz/orchestrator/recipe_calc.py` | converted | B | 440 | expression parser and calculations |
| `backend/mathbuzz/orchestrator/recipe_validate.py` | converted | B | 459 | slot validation |
| `backend/mathbuzz/orchestrator/recipe_fit.py` | converted | B | 126 | preconditions |
| `backend/mathbuzz/orchestrator/video_numbers.py` | converted | B | 328 | number checks split from video_facts |
| `backend/mathbuzz/ai/fake/scenes.py` | converted | B | 60 | ScenePick, SceneSlots responders |
| `backend/mathbuzz/ai/fake/video.py` | converted | B | 470 | video fake, no responders dict on purpose (videoDelay) |
| `backend/tests/videohelp.py` | converted | B | 119 | helpers of the video tests |
| `backend/tests/test_audit_nov21_server.py` | converted | B | 357 | server half of the audit tests |
| `backend/mathbuzz/orchestrator/videos/__init__.py` | converted | B | 20 | videos package |
| `backend/mathbuzz/orchestrator/videos/adapter.py` | converted | B | 125 | videos package |
| `backend/mathbuzz/orchestrator/videos/check.py` | converted | B | 285 | videos package |
| `backend/mathbuzz/orchestrator/videos/facts.py` | converted | B | 211 | videos package |
| `backend/mathbuzz/orchestrator/videos/fallback.py` | converted | B | 240 | videos package |
| `backend/mathbuzz/orchestrator/videos/maker.py` | converted | B | 243 | videos package |
| `backend/mathbuzz/orchestrator/videos/plan.py` | converted | B | 68 | videos package |
| `backend/mathbuzz/orchestrator/videos/scene.py` | converted | B | 142 | videos package |
| `backend/mathbuzz/orchestrator/videos/scheduler.py` | converted | B | 91 | videos package |
| `backend/mathbuzz/orchestrator/videos/service.py` | converted | B | 292 | videos package |

| `backend/mathbuzz/ai/page_schema.py` | converted | A | 195 | new: page contract schemas (visual, block, step, section, page) + dropNones |
| `backend/mathbuzz/ai/module_drafts.py` | converted | A | 235 | new: draft schemas the models fill |
| `backend/mathbuzz/ai/module_checks.py` | converted | A | 338 | new: section, block, cheat sheet and outline checks |
| `backend/mathbuzz/ai/blueprint_checks.py` | converted | A | 219 | new: blueprint check |
| `backend/mathbuzz/ai/module_prompts.py` | converted | A | 275 | new: prompt builders |
| `backend/mathbuzz/ai/module_rules.py` | converted | A | 68 | new: teaching and visual rules (DEF-03 rule added) |
| `backend/mathbuzz/ai/fake/module.py` | converted | A | 317 | new: module responders dict |
| `backend/mathbuzz/ai/fake/sections.py` | converted | A | 212 | new: fake section drafts |
| `backend/mathbuzz/modules/__init__.py` | converted | A | 1 | new |
| `backend/mathbuzz/modules/actions.py` | converted | A | 310 | new |
| `backend/mathbuzz/modules/blueprint.py` | converted | A | 371 | new |
| `backend/mathbuzz/modules/code.py` | converted | A | 117 | new |
| `backend/mathbuzz/modules/codelines.py` | converted | A | 298 | new: DEF-03 unescape + statement split + line maps |
| `backend/mathbuzz/modules/common.py` | converted | A | 193 | new |
| `backend/mathbuzz/modules/creator.py` | converted | A | 356 | new |
| `backend/mathbuzz/modules/drafting.py` | converted | A | 234 | new |
| `backend/mathbuzz/modules/expr.py` | converted | A | 181 | new |
| `backend/mathbuzz/modules/learning.py` | converted | A | 292 | new |
| `backend/mathbuzz/modules/numbers.py` | converted | A | 182 | new |
| `backend/mathbuzz/modules/outline.py` | converted | A | 261 | new |
| `backend/mathbuzz/modules/page.py` | converted | A | 417 | new |
| `backend/mathbuzz/modules/queue.py` | converted | A | 137 | new |
| `backend/mathbuzz/modules/reads.py` | converted | A | 365 | new |
| `backend/mathbuzz/modules/scheduler.py` | converted | A | 297 | new |
| `backend/mathbuzz/modules/sections.py` | converted | A | 352 | UnitGenerator (outline + drafting mixins) |
| `backend/mathbuzz/modules/service.py` | converted | A | 74 | ModuleService from mixins (reads, learning, actions, blueprint, creator) |
| `backend/mathbuzz/modules/stats.py` | converted | A | 112 | new |
| `backend/mathbuzz/modules/visuals.py` | converted | A | 302 | new |
| `backend/tests/test_modules_build.py` | converted | A | 268 | new |
| `backend/tests/test_modules_creator.py` | converted | A | 234 | new |
| `backend/tests/test_blueprint_checks.py` | converted | A | 140 | new |
| `backend/tests/test_codelines.py` | converted | A | 101 | new: DEF-03 |
| `backend/tests/test_audit4_refine.py` | converted | A | 221 | new: improver side of audit 4 (A, B) |
| `backend/tests/test_audit4_guard.py` | converted | A | 253 | new: improver side of audit 4 (D, E) |
| `backend/tests/test_audit4_more.py` | converted | A | 321 | new: improver side of audit 4 (H, I9, M2-M9) |
| `backend/tests/moduletesting.py` | converted | A | 174 | new: shared builders for the module tests |
| `backend/mathbuzz/ai/fake/tools.py` | converted | v3 | 2 | |
| `backend/mathbuzz/api/assistants.py` | converted | v3 | 112 | |
| `backend/mathbuzz/api/tools.py` | converted | v3 | 130 | |
| `backend/mathbuzz/assistants/__init__.py` | converted | v3 | 1 | |
| `backend/mathbuzz/assistants/checks.py` | converted | v3 | 91 | |
| `backend/mathbuzz/assistants/compile.py` | converted | v3 | 402 | |
| `backend/mathbuzz/assistants/lints.py` | converted | v3 | 407 | |
| `backend/mathbuzz/assistants/load.py` | converted | v3 | 229 | |
| `backend/mathbuzz/assistants/prompting.py` | converted | v3 | 79 | |
| `backend/mathbuzz/assistants/quality.py` | converted | v3 | 150 | |
| `backend/mathbuzz/assistants/select.py` | converted | v3 | 401 | |
| `backend/mathbuzz/assistants/spec.py` | converted | v3 | 160 | |
| `backend/mathbuzz/assistants/store.py` | converted | v3 | 129 | |
| `backend/mathbuzz/assistants/toolref.py` | converted | v3 | 65 | |
| `backend/mathbuzz/assistants/views.py` | converted | v3 | 109 | |
| `backend/mathbuzz/modules/toolvisuals.py` | converted | v3 | 68 | |
| `backend/mathbuzz/tools/__init__.py` | converted | v3 | 0 | |
| `backend/mathbuzz/tools/abcjs/run.py` | converted | v3 | 74 | |
| `backend/mathbuzz/tools/anki/run.py` | converted | v3 | 104 | |
| `backend/mathbuzz/tools/anki/worker.py` | converted | v3 | 38 | |
| `backend/mathbuzz/tools/artifacts.py` | converted | v3 | 175 | |
| `backend/mathbuzz/tools/blender/run.py` | converted | v3 | 69 | |
| `backend/mathbuzz/tools/browser.py` | converted | v3 | 142 | |
| `backend/mathbuzz/tools/cache.py` | converted | v3 | 55 | |
| `backend/mathbuzz/tools/detect.py` | converted | v3 | 172 | |
| `backend/mathbuzz/tools/excalidraw/run.py` | converted | v3 | 33 | |
| `backend/mathbuzz/tools/execute.py` | converted | v3 | 181 | |
| `backend/mathbuzz/tools/fakes.py` | converted | v3 | 43 | |
| `backend/mathbuzz/tools/ffmpeg/run.py` | converted | v3 | 99 | |
| `backend/mathbuzz/tools/graphviz/run.py` | converted | v3 | 119 | |
| `backend/mathbuzz/tools/guide.py` | converted | v3 | 27 | |
| `backend/mathbuzz/tools/jsxgraph/run.py` | converted | v3 | 59 | |
| `backend/mathbuzz/tools/jupyter/run.py` | converted | v3 | 50 | |
| `backend/mathbuzz/tools/jupyter/worker.py` | converted | v3 | 96 | |
| `backend/mathbuzz/tools/kiwix/fetch.py` | converted | v3 | 125 | |
| `backend/mathbuzz/tools/kiwix/run.py` | converted | v3 | 43 | |
| `backend/mathbuzz/tools/languagetool/check.py` | converted | v3 | 96 | |
| `backend/mathbuzz/tools/languagetool/run.py` | converted | v3 | 30 | |
| `backend/mathbuzz/tools/leaflet/run.py` | converted | v3 | 95 | |
| `backend/mathbuzz/tools/libreoffice/run.py` | converted | v3 | 55 | |
| `backend/mathbuzz/tools/lilypond/run.py` | converted | v3 | 87 | |
| `backend/mathbuzz/tools/manifest.py` | converted | v3 | 110 | |
| `backend/mathbuzz/tools/manim/run.py` | converted | v3 | 95 | |
| `backend/mathbuzz/tools/mermaid/run.py` | converted | v3 | 121 | |
| `backend/mathbuzz/tools/mol3d/run.py` | converted | v3 | 85 | |
| `backend/mathbuzz/tools/obsidian/run.py` | converted | v3 | 97 | |
| `backend/mathbuzz/tools/obsidian/worker.py` | converted | v3 | 113 | |
| `backend/mathbuzz/tools/octave/run.py` | converted | v3 | 92 | |
| `backend/mathbuzz/tools/pandoc/pdf.py` | converted | v3 | 25 | |
| `backend/mathbuzz/tools/pandoc/run.py` | converted | v3 | 95 | |
| `backend/mathbuzz/tools/process.py` | converted | v3 | 145 | |
| `backend/mathbuzz/tools/rdkit/run.py` | converted | v3 | 50 | |
| `backend/mathbuzz/tools/rdkit/worker.py` | converted | v3 | 58 | |
| `backend/mathbuzz/tools/registry.py` | converted | v3 | 285 | |
| `backend/mathbuzz/tools/rlang/run.py` | converted | v3 | 52 | |
| `backend/mathbuzz/tools/router.py` | converted | v3 | 260 | |
| `backend/mathbuzz/tools/runkit.py` | converted | v3 | 188 | |
| `backend/mathbuzz/tools/runner.py` | converted | v3 | 268 | |
| `backend/mathbuzz/tools/safety.py` | converted | v3 | 75 | |
| `backend/mathbuzz/tools/service.py` | converted | v3 | 126 | |
| `backend/mathbuzz/tools/sympy/run.py` | converted | v3 | 53 | |
| `backend/mathbuzz/tools/sympy/worker.py` | converted | v3 | 39 | |
| `backend/mathbuzz/tools/tesseract/run.py` | converted | v3 | 66 | |
| `backend/mathbuzz/tools/typst/run.py` | converted | v3 | 52 | |
| `backend/mathbuzz/tools/whisper/run.py` | converted | v3 | 53 | |
| `backend/mathbuzz/tools/whisper/transcribe.py` | converted | v3 | 77 | |
| `backend/tests/browserfixtures.py` | converted | v3 | 105 | |
| `backend/tests/test_assistants_api.py` | converted | v3 | 182 | |
| `backend/tests/test_assistants_compile.py` | converted | v3 | 212 | |
| `backend/tests/test_assistants_profiles.py` | converted | v3 | 148 | |
| `backend/tests/test_assistants_quality.py` | converted | v3 | 266 | |
| `backend/tests/test_assistants_select.py` | converted | v3 | 256 | |
| `backend/tests/test_integration_wiring.py` | converted | v3 | 250 | |
| `backend/tests/test_tools_anki.py` | converted | v3 | 166 | |
| `backend/tests/test_tools_api.py` | converted | v3 | 125 | |
| `backend/tests/test_tools_batch2.py` | converted | v3 | 75 | |
| `backend/tests/test_tools_blender_octave.py` | converted | v3 | 120 | |
| `backend/tests/test_tools_browser.py` | converted | v3 | 166 | |
| `backend/tests/test_tools_browser_shipped.py` | converted | v3 | 146 | |
| `backend/tests/test_tools_ffmpeg.py` | converted | v3 | 89 | |
| `backend/tests/test_tools_graphviz.py` | converted | v3 | 86 | |
| `backend/tests/test_tools_jupyter.py` | converted | v3 | 51 | |
| `backend/tests/test_tools_libreoffice.py` | converted | v3 | 65 | |
| `backend/tests/test_tools_lilypond.py` | converted | v3 | 94 | |
| `backend/tests/test_tools_manim.py` | converted | v3 | 76 | |
| `backend/tests/test_tools_obsidian.py` | converted | v3 | 191 | |
| `backend/tests/test_tools_pandoc.py` | converted | v3 | 83 | |
| `backend/tests/test_tools_r.py` | converted | v3 | 80 | |
| `backend/tests/test_tools_rdkit.py` | converted | v3 | 61 | |
| `backend/tests/test_tools_registry.py` | converted | v3 | 151 | |
| `backend/tests/test_tools_router.py` | converted | v3 | 203 | |
| `backend/tests/test_tools_runner.py` | converted | v3 | 206 | |
| `backend/tests/test_tools_safety.py` | converted | v3 | 43 | |
| `backend/tests/test_tools_servers.py` | converted | v3 | 173 | |
| `backend/tests/test_tools_service.py` | converted | v3 | 81 | |
| `backend/tests/test_tools_store.py` | converted | v3 | 137 | |
| `backend/tests/test_tools_sympy.py` | converted | v3 | 129 | |
| `backend/tests/test_tools_tesseract.py` | converted | v3 | 89 | |
| `backend/tests/test_tools_typst.py` | converted | v3 | 57 | |
| `backend/tests/test_tools_whisper.py` | converted | v3 | 90 | |
| `backend/tests/toolfixtures.py` | converted | v3 | 300 | |
| `backend/tests/toolfixtures_more.py` | converted | v3 | 178 | |
| `backend/mathbuzz/ai/fake/assistants.py` | converted | v3 | 11 | |
