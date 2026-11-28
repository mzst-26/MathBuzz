# v3 integration to-do (orchestrator's list, filled from agent reports)

Done items are deleted when the integration agent finishes them.

## Last check results (22 Nov, after integration and cleanup)
Backend unittest 794 tests OK (1 skipped, 11 min); pytest 793 passed, 1 skipped, 3054 subtests (11 min); stylecheck
0 violations on all 327 backend Python files; no file over 500 lines; web `tsc --noEmit` clean, vitest 33 files /
309 tests passed, `npm run build` ok, `npm run check:layout` no findings. `ruff --select F` finds no undefined names
but about 130 unused imports (F401, mostly re-exports): not cleaned.

## Done in the integration pass (22 Nov, integration agent)
Blueprint subject + settleAtBlueprint; saveProfile merges keys; rulesBlock in blueprint, outline, section, tutor,
video, creator and improver (with lint marks) prompts (`assistants/prompting.py`); tool ids, actions and templates
now read from `tools/*/tool.json` (`assistants/toolref.py`), every profile aligned (r -> rlang, 3dmol -> mol3d,
circuitjs dropped; tool `roles` were reconstructed by category: export tools creator only, anki tutor+creator);
tutor tool buttons (Draw a diagram, Run this, Show in 3D, Make flashcards) via suggest then run; artifact visual
kind (draft `request` line -> `modules/toolvisuals.py` -> page visual with `tool/action/template/toolParams/artifact`,
rendered by ArtifactView); improver design pass falls back to a tool picture; Tools page `/m/:id/tools`
(ToolsPanel); AssistantBadge on the dashboard; ctx.tools lifecycle; demo fakes `ai/fake/tools.py`; mimeTypes;
`call["dataDir"]`; tool sandbox status in the Tools panel; misconception memory from Check my explanation; mol3d
line length. Tests: `backend/tests/test_integration_wiring.py`, `web/src/tutor/__tests__/toolactions.test.tsx`.

## Wiring still open
- Tutor quick actions already come from `compile.quickActions` (tutor/quick.py); `quality.assessedProseGuard` is not
  wired into the tutor reply path yet.
- Optional `<AssistantPanel />` on the dashboard not mounted (badge only).
- Missing Manim templates wanted by physics: free-body diagram, field lines, ray diagram, energy profile.
- New block shapes for language lints: `vocab` block `{words: [{word, meaning, audio}]}`; `terms` with `say`/`audio`.
- Not exercised in a browser: drags, sliders, quiz clicks, abcjs audio, the new tutor tool row and Tools page.
- Not built: "Ask about this" on a text selection, float move/clamp/keyboard nudge. CircuitJS1 skipped.
- Real models never asked for an artifact visual here (demo fakes only): check on the Mac that qwen2.5:14b uses the
  `request` line well, and that the tool roles reconstructed in the profiles are sensible.

## Cleanup pass: done (22 Nov)
Every compat block and compat file is gone (list in STYLE_PROGRESS.md phase 3), fastapi and pydantic dropped from
pyproject, all backend Python files are converted rows with 0 style violations.
- Left: `starlette.testclient` warns that httpx is deprecated for it (install `httpx2` later, not a failure).

## From wave D (21 Nov)
- Kitten/Piper HF revision pins empty (HF blocked here): first install on the Mac records the commit in lock.json.
- macOS tool sandbox only runs programs under read roots: Octave/Manim may need /bin/sh etc. Verify on the Mac.

## From waves A and C, and tools batch 2 (22 Nov)
- Full backend pytest took 9 min 49 s here (796 tests) before the cleanup; the two slowest tests (47 s each) are
  test_section_queue testOneFailingSectionDoesNotBlockTheQueue and test_modules_build testFailedSectionAndRegeneration.

## From the integration pass (22 Nov)
- Assistant profiles (`assistants/profiles/*.json`): the per-tool `roles` lists were rebuilt by category after an
  editing slip (exports: creator; anki, whisper, tesseract: tutor and creator; kiwix: tutor, creator, section;
  languagetool: tutor and improver; ffmpeg: video and creator; others: all roles). Review them per subject.
- Improver timing constants in refine/loop.py were checked against the v2 originals (match).

## From the audit (22 Nov)
Fixed in the audit (tests in `backend/tests/test_tools_audit.py`, nosniff check in `test_tools_api.py`): a crash in a
run file hook, the sandbox wrapper or the artefact store left medium jobs "running" for ever and made fast runs answer
500 (runner.execute now fails the job); a crashing run file `check` now gives a 500 refusal, not a trace; artefact
saves (copy and sha256 of files up to 200 MB) now run on a worker thread; a failed tool detection is retried instead of
failing every later call; `makeVisual` no longer waits 25 s per section for a slow-lane job that cannot start while the
models generate; `app.py` stops `ctx.tools` after the schedulers and jobs so none restarts the lanes during shutdown;
artefact files are served with `X-Content-Type-Options: nosniff`.
Not fixed (low):
- `POST /api/tools/run` with `wait: true` on a slow tool holds the request open up to 630 s. Consider capping `wait`
  to fast and medium tools.
- `ToolRunner.stop()` cancels workers without failing their queued or running jobs, so a waiter waits out its timeout
  (shutdown only).
- A slow visual dropped by `makeVisual` still runs later in the slow lane; its artefact is only reused through the
  cache. Decide whether to cancel it or attach it to the section when it finishes.
- `toolProfile` (assistants/prompting.py) runs a synchronous SQLite read inside async handlers (`suggestTool`,
  `toolvisuals.makeOne`); cheap today, move to a thread if the assistant pick grows.
- Mermaid renderer: on a render error some Mermaid versions leave their temporary element in `document.body`;
  not verified here.
- No test covers the shutdown order in `AppStarter.__aexit__` directly (test_core_app still passes).
