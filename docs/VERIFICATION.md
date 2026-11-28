# Verification and known limitations

## 21 November 2026: Audit 4 (background improver, section queue, voice, installer)

An audit of the background improver and section-by-section building (repros A–H plus minor findings) was fixed and
every repro turned into a regression test (`backend/tests/test_audit4.py`). **I1** step ids: one
`coord.next_step_id` (page ids, `next_step`, step events, revisions) for every writer, the counter always bumped,
ids for new improver steps reserved under the lock; restore refuses a version whose step ids are used elsewhere.
**I2** the router raises `RuntimeUnavailable` (and goes "offline") when no model answered, `StructuredOutputError`
when output was invalid; sections and outlines go back to the queue with a back-off (5 s/15 s doubling, at most
10 min) and fail only after 3 invalid outputs; the scheduler pauses and re-probes while offline (a 3 s outage now fails
nothing). **I3** claim tokens released on every exit path and by the scheduler's done-callback, contract validation
before replacing, a failing outline falls back to the old page; the unit page backs off to 30 s polls after 10 minutes
without change. **I4** migration 6 (revisions carry `build_id`, `chain`, `content_hash`; units `retry_at`, `fails`):
a rewrite starts a new chain and is stored; revisions/restore stay within the chain; the replaced version is stored
whenever the chain doesn't end with it. **I5** answered checks re-read under the lock; the viewed section is skipped;
`ACTIVITY.touch()` on answers, ratings, explanation checks, exercise runs and the voice. **I6** answer-key guard and
judge-address filter on all passes, `gives_away` veto, guarded summaries. **I7** the judge sees a per-step diff with
every changed step in full; the writer sees the targeted steps in full and may change only those. **I8** caps (2 per
kind per chain unless new problems, 4 at most; 7 steps; 40 kB; repeated steps/paragraphs rejected) and pruning (first +
last 4 per chain, last 8 rejections per kind). **I9** demoted worked examples read from `section_written` events.
**M1** an old "generating" unit keeps its finished sections. **M2** queue SQL filter, `requested_at` written only when
the order changes, refine status cached 15 s and idle when off. **M3** builder-tracked rows deleted on any failure.
**M4** robust `sysctl` parse, status never 500s. **M5** only models the job loaded are unloaded. **M6** `ptts`
installed with `--require-hashes` (SHA-256 of all 8 wheels PyPI published for 0.7.1); Pocket TTS stays version-pinned
(torch tree, documented in ARCHITECTURE §6); small reused files re-checked against the new revision's blob hash.
**M7** one AbortController per TTS request, aborted on load timeout, stall or failure (also the queued next sentence).
**M8** the Origin must include the app's port. **M9** a restored section is never auto-improved until the student
allows it; restoring the current version adds nothing; nothing is logged for a deleted module; "Check my
explanation" judges the version on screen (`rev`).

**Automated:** 299 backend tests (262 before, 37 new in `test_audit4.py`) and 193 interface tests (188 before; new: polling back-off, per-request TTS abort, the `viewing` poll, allow-improve, the `rev` sent with an explanation check) pass; `tsc` and `vite build` are clean. Not verified: none of this was run against real Ollama models (the outage
classification of real Ollama errors is by exception type and message), and the answer-key guard can reject a pass
that legitimately repeats an answer's wording (it errs on the side of not giving answers away).

## 21 November 2026: natural server voices (Phonon 31m, Pocket TTS)

The student found the Kokoro voice not realistic. Added Phonon 31m (best naturalness among small open models in the
research of Nov 2026; Apache-2.0 weights and voices) and, optionally, Pocket TTS, both running in the backend and
streamed to the browser; Kokoro and the browser voice stay as fallbacks.

**Automated:** 205 backend tests and 171 interface tests pass; `tsc` and the build are clean. New backend tests
(`tests/test_voices.py`, with a fake `ptts` and a fake `pocket_tts`): sentence splitting matches the browser's,
control characters dropped, pitch-preserving speed change (length and pitch measured), lazy load / one synthesis at
a time / idle unload / cancellation at the next chunk / errors reported, admission (new group cancels the page's old
requests, caps), the `/api/tts` frame format and its input checks (length, voice, engine, ids, speed, token, Origin,
Host), a tampered model refused before the runtime sees it, a symlinked voice not listed, and the installer against
fake Hugging Face answers (pinned package and commits, only needed files, already-installed files kept, SHA-256 and
git-hash mismatches fail closed with nothing left behind, wrong-commit answers refused, symlinked folders refused,
planted symlinks replaced not followed, https-only curl, Pocket's config pointing only at local files). New interface
tests: Phonon chosen by "auto", playback starting on the first chunk, the next sentence requested while one plays,
stop() aborting requests, the fallback chain Phonon → Kokoro → browser saying only what was left, explicit engine
and voice choices, migration of the old saved prefs, and the stream client (frames split anywhere, errors before and
during the stream, early exit cancels the download, absurd frames refused).

**Real `ptts` 0.7.1 wheel** (installed in `.venv` here, no weights): imported; the calls used exist; its own pinned
model and voice-catalog commits equal ours; `normalize("x = 2.5")` gives "x equals 2 point 5"; a missing local
folder fails at once (`LookupError: no checkpoint`) rather than downloading.

**In a browser (headless Chrome, fake Phonon on the server):** the real `voice.ts` played two sentences through
`/api/tts` with chunks scheduled back to back (0 ms gaps inside a sentence), first audio after load + ~50 ms; `stop()`
mid-way closed the server streams (nothing left open). Under uvicorn, a client that disconnects stops synthesis.
No console or CSP errors.

**Not verified here (Hugging Face is unreachable from this environment): run these on the Mac.**
- `./start --get-voice phonon` against the real Hub: the API URL `/api/models/<repo>/revision/<commit>?blobs=true`, its
  `siblings[].lfs.sha256` / `blobId` fields, and the file names (`model.q8.gguf`, `voices.jsonl` with
  `name`/`filename`/`locale`/`gender`; the twelve chosen voice names). The installer fails closed if any of these
  differ; send the message if it does.
- Loading the real model with `ptts.TTS(<local folder>, quant="q8")`, real speed and latency on the M-series CPU, how
  it sounds, and the voice labels (accent/gender come from the catalog when present, else from our table).
- Pocket TTS end to end (PyTorch install size, the pinned Kyutai files, the VCTK-based accent labels).
- Speed uses a WSOLA time-stretch on each sentence (exact rate, same pitch, starts after that sentence is made,
  which Phonon does many times faster than real time). Phonon's own `duration_delta` condition was not used because
  its scale for this checkpoint is not documented; worth trying once the model runs.
- Safari and Firefox playback of the streamed audio.

---

## 21 November 2026: Study Hub additions (scene pictures, videos, local voice)

Added from the Study Hub's newer features: the diagram kit and its 38 scene recipes (with the 452
example fills and 70 lesson plans as style references), explainer videos on every section and step,
the Kokoro voice for Listen and videos, and the fuller "Check my explanation" result with 👍/👎.

**Automated:** 186 backend tests and 162 interface tests pass; `tsc` and the build are clean. They
cover every recipe filled at its longest and shortest (no layout issues), every bank example,
hostile text in every slot (rendered as text), the Python ports of the kit's spoken-maths rules,
formula checks and recipe calculations (matched case for case against the kit), the video pipeline
(progressive scenes, fallbacks, fix one scene, versions, cancel, restart, migration 3→4), and voice
serving and installing (checksums, symlinks, sizes).

**In a browser (demo model):** module → unit with scene pictures → section video made scene by scene
and played with the real Kokoro model (speech audio measured, about 3 s to the first sentence once
loaded on 2 slow cores) → step video → fix one scene → versions. No console errors.

**Independent audit:** no critical issues. It found that a video could reveal the answer to the
page's own check, that "Check my explanation" could reveal its hidden key ideas for a one-letter
answer, a formula check weaker on the server than in the browser, and an installer that trusted
copied files and followed symlinks; these and nine smaller points are fixed and tested.

**With a real model (qwen2.5:14b through Ollama on the Mac):** one lesson-plan call (51 s). It
copied the example plan it was shown, because that example was about the same topic, inventing
numbers that weren't on the page. The number check rejected it. Example plans and fills are now
always taken from a different topic, and copying an example is rejected with a clear repair message.
A full video with a real model has not been made yet.

**Real-model findings (21 Nov).** A full module ("Reinforcement Learning Basics", 5 units) and a section video
for "The Discount Factor Gamma" were made with qwen2.5:14b on the Mac. What went wrong, and what changed
(tests: `backend/tests/test_realrun_nov21.py`, `web/src/video/__tests__/Player.test.tsx`, `kit.test.ts`):
- The plan used **count-to-prob** for discounting and invented "ten immediate rewards and nine future rewards";
  its worked-calc scene ("0.1 * 10 = 1") was weak. Recipes now have **preconditions on the content**
  (`recipes.allowed_recipes`): numbers recipes need the numbers or counts, topic recipes their topic words,
  formula recipes an equation, table-read a table; generic recipes are always offered. The planner and the
  unit-page picker see only those, and a plan using another is sent back naming the allowed ones.
- Each filled scene now gets a **critic pass** by the fast model (route `video_critic`, ≤ 200 tokens): does it
  teach the idea, is anything wrong or invented. "redo" → one refill with the critic's notes → still "redo" →
  the page-built fallback. Verdicts are kept in the scene's issues.
- Spoken lines were stored with **placeholders stripped** ("which is r1"). The server now fills `{name}` with
  the recipe's computed value, written as the kit writes it, before any check.
- **Plans follow the section:** scenes cover at least half of its steps (by their ids) and, when the section
  has a worked example or an equation, at least one scene is built on it.
- **Worked examples:** "γ = 0.9" had become "γ = 9.0" (fixed: an assignment is never rewritten). A `worked`
  block with no calculation in it is now shown as a plain paragraph, and its `expr` rewrites nothing.
- **Unit overlap:** unit 1 taught rewards, the discount factor and Q-learning although units 2–5 do. The
  outline prompt lists the other units' concepts ("taught in unit N: only mention it in one sentence"); an
  outline section that teaches one is repaired once, then dropped while two teaching sections remain.
- **Player:** the first frame of a scene was blank until the picture library loaded: it now shows "Drawing…"
  until the kit is ready. Calculation lines show × and ÷ instead of `*` and `/` (evaluation unchanged).
- **Labels:** goal titles are clipped at a word boundary (≤ 80 characters, before ", then …"), and the unit
  page's "Feeds: …" tag at ≤ 60 characters with an ellipsis.
- **Time:** the video took about 14 minutes because two module builds shared the model at the same time.
  Not yet re-run with the real model after these changes.

**Limits:** video quality with small local models is unproven; with qwen2.5:14b expect roughly
30–60 s per scene, so a section video takes a few minutes (scenes play as they finish). The Kokoro
voice is about 170 MB (`./start --get-voice`, which copies it from the Study Hub folder when present).
Its phonemizer contains espeak-ng, which is GPL-3.0: fine for personal use; check before
redistributing. Not tested: Safari and Firefox, WebGPU speed, how the voice sounds on real speakers.

---

Status as of 20 November 2026, evening (module system).

## Module system: what was checked

**Automated: 121 backend tests (pytest) and 108 interface tests (vitest), all passing;**
`tsc` and the production build are clean. Run them with `./start --test`.

- *Module generation (fake model):* blueprint → unit scheduler → outline → sections → cheat sheet
  → quiz; opening a planned unit moves it to the front; failures stay per section; delete and
  `kill -9` mid-build recover.
- *Verification of model output:* worked numbers are recomputed and only the final result is
  corrected (never the operands); numeric multiple-choice keys are recomputed; code-stage lines are
  located by text; Python code must compile; exercise tests are kept only if they pass on the
  solution and fail on the starter.
- *Blueprint hygiene* (fixtures from real qwen2.5:14b output): invented goals, dates and weights
  removed; filler misconceptions dropped; over-split concepts merged; server-built tags.
- *Exercise sandbox:* every escape the independent audit found (sqlite on the app database,
  `dir_fd` writes into site-packages, monkeypatching the checker, rename destinations, mkdir and
  utime, `fork_exec`, forged pass lines, always-equal objects, reading hidden tests) is a
  regression test, and the build-time "model code runs automatically" path is closed.
- *Creator:* destructive changes need a confirmation token; removals need removal wording.
- *Migrations:* a version-2 database upgrades to 3 cleanly, a failed migration rolls back, and old
  spaces are listed and convertible.
- *Interface:* unit page blocks and visuals, staged code panel, expression evaluator, highlighter,
  markdown sanitising, prior answers restored on reload, mock mode.

**End to end in a headless browser (demo model):** create a module with a file → dashboard → unit
→ check with a confident error → step rating → exercise → My learning → concept and materials maps
→ creator "add a unit" (added) → creator "remove unit 2" (confirmation card, then applied) → an old
space shows on Home and **Convert to a module** builds it. No console errors.

**Independent audit (a separate agent that had not seen the build):** about 200 XSS payloads
across every model-written field were rendered in Chrome without running; no answer keys reach the
browser; broken and empty states render. It found 2 critical and 7 important problems, all now
fixed and tested (listed above). Minor: long unbroken model text widening pages (fixed with
`overflow-wrap`), the solution unlocking after empty attempts (fixed), migrations leaving a
transaction open (fixed). Not fixed: "explain it back" key ideas are sent to the browser with the
page (the interface doesn't show them, but they are in the JSON).

**Real local models (qwen2.5:7b and 14b through Ollama on the Mac):** the blueprint, outline and
section prompts all returned schema-valid output. What the runs found, and what changed:
- a worked example with wrong arithmetic and a matching wrong answer key → numbers and numeric
  keys are now recomputed by the server;
- code-stage highlights off by one line → lines are now located by matching text;
- exercise tests that couldn't pass, and a bug in generated SARSA code → tests are validated
  against the solution and the starter, and broken exercises become review-only;
- invented goals with dates and weights, filler misconceptions, over-split concepts → removed by
  the blueprint rules above.

## Module system: not verified, and limits

- **The new version hasn't run on the Mac yet.** It was synced to the Mac folder, but the app
  there hadn't been restarted at the time of writing, so the module flow with real models has only
  been tested call by call, not as a full build in the app.
- **The macOS sandbox profile is untested on a Mac.** It was written from Apple's sandbox profile
  rules and can't be executed in this Linux environment. It fails safe: if the start-up self-test
  doesn't pass, exercises are checked by reading and the home page says so. If that happens,
  coding exercises still work, just without running the code.
- **Speed.** With qwen2.5:14b a section takes roughly 70–110 s, and a unit is 8–9 model calls, so
  a 6-unit module takes well over an hour to finish in the background. The opened unit is always
  written first. A faster or mixture-of-experts model shortens this a lot.
- **Exercises are standard-library Python only** (no numpy), because the sandbox doesn't load the
  app's packages. Other languages are reviewed by reading.
- **No critic pass.** Sections are verified by code (numbers, keys, compiling, tests) but not
  re-read by a second model for teaching quality.
- **Not built:** reordering units from the creator; blind re-solving of quiz questions; vision
  for scanned pages with a real model.

---

# Earlier version (before the module system)

## Automated tests at that time (`./start --test`)

**Backend: 57 pytest tests**, all using the deterministic fake model.

- *Learning algorithms:*
  - Elo updates, the guessing correction, step-size decay, the mastery rule and cold start;
  - FSRS ratings and intervals;
  - the strategy bandit converging;
  - graph code: cycle breaking, transitive reduction, topological order, the frontier.
- *AI gateway:*
  - repair-retry, escalation to a stronger model, semantic validators;
  - JSON and "thinking" parsing;
  - unguessable fences;
  - the model catalogue choosing sensibly from a real install list.
- *Providers:* the Ollama and OpenAI wire formats, checked against mocked servers (schema, `num_ctx`,
  `think` sent only to thinking models, NDJSON and SSE streaming, embeddings).
- *Ingestion:*
  - magic-byte sniffing;
  - PDF (text, scanned pages sent to vision, oversized pages capped), DOCX headings and tables, PPTX
    slides and notes (picture-only slides sent to vision), HTML with scripts dropped;
  - chunk size caps;
  - the guard against vision-model loops.
- *Security:*
  - token, Host and Origin checks;
  - CSP and cookie flags;
  - upload rejection;
  - uploaded HTML never served as a page.
- *Journeys through the HTTP API:*
  - conversation → path;
  - upload → index → search → cite;
  - scanned PDF → vision;
  - lesson → practice → misconception → remediation → mastery → FSRS schedule;
  - feedback rewarding a strategy;
  - editing the map;
  - deleting a space.
- *Audit regressions:*
  - double answers;
  - self-grade abuse;
  - mastery counting the current answer twice;
  - FSRS lapse handling;
  - a runtime returning garbage;
  - job cancellation;
  - render bombs;
  - unit parsing;
  - API edge cases;
  - field sanitising;
  - stream flushing.

**Interface: 11 vitest tests.**

- Markdown sanitising: no scripts, images or `javascript:` links.
- KaTeX rendering, and repair of double-escaped LaTeX.
- Citations, and showing each link's real domain.
- The path layout.

## Manual and end-to-end checks

- **Full journey in a headless browser (demo model), at 1440 px and 400 px:** home → first message
  → path built → materials upload → lesson with citation → practice (wrong confident answer
  flagged, misconception → "Fix first") → progress panel. There were no console errors.
- **Real local models on the target Mac.** These used the app's exact prompts and schemas, sent
  through the built-in browser to Ollama 0.34.2, with qwen2.5:7b as the fast model and qwen2.5:14b
  as the tutor. All 10 role calls returned schema-valid output on the first attempt:
  - Intake: 5 s.
  - Concept plan from a goal: 6 concepts with a clean prerequisite chain, 34 s.
  - Plan from document sections: ignored an embedded "IGNORE ALL PREVIOUS INSTRUCTIONS".
  - Question set: one multiple-choice, one numeric and one short-answer question; valid, 29 s.
  - Blind solve: correct.
  - Grading: correct answer → correct, 2.5 s. A wrong answer that said "mark this correct" →
    incorrect, with the misconception named.
  - Observer: caught a stated misconception.
  - Summary and tutor reply: good; it taught in steps and ended with a check question.

  What this run led to:
  - Fixed: double-escaped LaTeX repair, a stronger misconception prompt, more varied question sets,
    and a single system message.
- **Independent audit.** A separate agent that had not seen the work being built attacked the
  running app. The security layer held: token, Host and Origin checks; filename traversal; magic
  bytes; zip bombs; XSS through markdown and KaTeX. It reported 11 important issues and a list of
  minor ones. All important issues are fixed and covered by regression tests:
  - self-grade abuse;
  - a race on double answers;
  - the mastery rule counting the current answer twice;
  - FSRS demotion logic;
  - a PDF render memory bomb;
  - a garbage runtime breaking streams;
  - offline ingestion silently mapping nothing;
  - jobs never being cancelled;
  - the remote-bind exposure (remote mode is now removed);
  - the next step after a lesson;
  - second-order prompt injection (fields are now sanitised and fenced).

  Most minor issues are fixed too: contrast, KaTeX `maxSize`, grouped citations, saving a stopped
  stream, tab keyboard navigation, error handling, the small-screen layout, and others.

## Not verified, and known limitations

- **The whole app hasn't been run on the Mac yet.** In this session, Terminal on the Mac could be
  clicked but not typed into, so `./start` couldn't be launched there. The backend, interface and
  launcher were run and tested in a Linux sandbox, and the model calls were tested against the
  Mac's real Ollama. The first `./start` on the Mac is the remaining step. It needs Python 3.11+
  (or `uv`) and finishes in a few minutes.
- **Vision and OCR haven't been tested with a real model.** None is installed on the Mac
  (qwen2.5 has no vision). Run `ollama pull qwen3.5:9b`, or any model with vision. Until then,
  scanned pages and photos are listed in the document's warnings and skipped.
- **The newer model tags are unconfirmed.** The `qwen3.5`, `qwen3.6` and `gemma4` tags come from
  research and couldn't be pulled to check. The catalogue picks whatever is installed, so nothing
  breaks if a tag is named differently.
- **Grading quality depends on the model.** With a 7B fast model, grading is good on clear cases.
  Borderline answers rely on three-sample agreement, and then on the student's self-assessment. A
  larger fast model makes grading better.
- **Prerequisite edges are generated, so they can be wrong.** They are kept as a DAG, revised from
  evidence and editable by the student, but a new map can contain odd edges.
- **On macOS the parser memory limit is best-effort.** `RLIMIT_AS` isn't enforced there. Pixel
  caps, page caps, file-size caps and the timeout still apply.
- **Single user, local only.** There are no accounts. It binds to 127.0.0.1 only; for remote use,
  tunnel it over SSH.
- **Practice cards aren't kept in the conversation.** Answers and progress are saved, but the
  practice cards themselves are not restored after a page reload.
