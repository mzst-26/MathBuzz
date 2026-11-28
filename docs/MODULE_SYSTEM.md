# Module system: Learn Anything builds Study Hub-style modules for any subject

The user asked (20 Nov 2026) for the chat to stop acting as the tutor. It should act as the
**teaching-environment creator**: given a request and any materials, it builds a whole
**module** with exactly the Study Hub's style and teaching strategy, generated dynamically for any
subject.

A module contains:

- a dashboard;
- a knowledge graph and a materials graph;
- lecture-style unit pages, each with step ladders, visuals, interactive instruments, code
  walkthroughs, checks, a cheat sheet and a quiz;
- a "My learning" page.

The tutor still exists, but only as the **Ask** dock on a step.

The reference is the user's Study Hub, staged read-only at
`/mnt/user-data/uploads/Claude Space for Ultimate website/`. In it:

- `docs/CONTENT_GUIDE.md`, `docs/LEARNING_SCIENCE.md` and `docs/DESIGN.md` describe the
  conventions.
- `site/subjects/comp3003/lectures/l07-rl-foundations.html` is a real page.
- `site/assets/js/hub.js` (shell, dashboards, checks, code, TTS) and `site/assets/js/learner.js`
  (My learning) are the behaviour to copy.
- `site/subjects/comp3003/map.html` is the concept map.

`web/src/styles/hub.css` is a verbatim copy of the Study Hub stylesheet. React components emit the
**same class names**, so the result looks the same.

## 1. What the student sees

| Screen | Route | Like the Study Hub's | Contents |
|---|---|---|---|
| Home | `/` | `site/index.html` | "What do you want to learn?" creator box with file attach and level/code-language options; "Your modules" cards (progress bar, next deadline) |
| Module dashboard | `/m/:id` | subject `index.html` + `renderSubject` | page head (h1, lead, Listen); KPI cards (Progress n/m units studied, Next deadline, Mastery, Reviews due); Goals cards (like Coursework cards, with status); Units cards; "Which units feed which goal" ✓ matrix; "How to use this module"; build progress while generating |
| Unit page | `/m/:id/u/:unitId` | a lecture page | page-head (tags, h1, lead, ladder legend); sections: `.sec-head` h2 that states the point + source tag + Listen; steps (Simple / Building up / Harder pills, Listen, Ask); blocks; "How did this step go? Got it / Shaky / Lost"; Explain it back (save, check my explanation); sticky right panel with the live visual or instrument; code walkthrough; cheat sheet; quiz with score; "Mark as studied"; pager |
| Concept map | `/m/:id/map` | `map.html` | one column per unit with concept cards (colour bar = unit, second thin bar = also in another unit), goal band, edges; Show filter (all / one unit / struggling / not started); Find a concept; selecting a concept highlights it and its neighbours; plus a **materials graph** (documents → units → goals) |
| My learning | `/m/:id/learning` | `learning.html` + learner.js | What to do next; Revision queue (FSRS due); What you're struggling with (steps rated Shaky/Lost, confident errors, misconceptions); Mastery by unit; Not started yet; your explanations; coach tips |
| Goal page | `/m/:id/g/:goalId` | coursework study kit | goal description, what it needs, the units and concepts that feed it, progress |
| Materials | `/m/:id/materials` | — | upload, status, summaries, open file |
| Creator | drawer on every module screen | — | chat with the creator: "add a unit on policy gradients", "make the Bellman section simpler", "use MATLAB for code", "add a goal: exam on 12 Jan" |

The shell is the Study Hub shell:

- **Top bar:** brand, breadcrumbs, search, Read aloud, Tutor, Display.
- **Left binder sidebar:**
  - module title;
  - Start here (Dashboard, My learning with a due/struggle badge, Concept map, Materials);
  - Units, with a status dot (studied ✓, generating spinner, planned grey);
  - Goals.
- **Right "On this page" rail** on wide screens.

## 2. How a module is generated: structure first, then section by section (21 Nov)

The user asked (21 Nov) that a course is not built all at once: first the sections are decided, then they are
written one by one. The pipeline (`orchestrator/modules.py`: `UnitGenerator`, `section_queue`, `UnitScheduler`):

```
creator request + files ──► ingest (extract, chunk, embed, summarise, concepts)
                         └─► BLUEPRINT (tutor model, 1 call): title, subtitle, lead, level, code_language, goals[],
                             units[5–10]{title, short, kind lesson|lab, summary, concepts[], goal links, source refs}
                             → concepts merged into the concept graph; units stored "planned"
PHASE 1, STRUCTURE (one call per unit, all units before any content; opened units first):
  OUTLINE: page title, lead, tags, sections[4–7] {id, nav, kind, heading (states the point), lead, focus, concept
  keys, source pages, visual hint, 2–4 planned step titles}. Always ends with cheatsheet + quiz; a code section when
  the subject has code. The prompt lists the OTHER units' concepts (a teach/toolkit section that teaches one is
  repaired once, then dropped while two teaching sections remain). Published at once: the page is stored with every
  section "planned" (with `planned_steps`), the unit becomes "outlined", and the whole course structure (units →
  sections) shows in the sidebar, dashboard and concept map.
PHASE 2, CONTENT, SECTION BY SECTION: one queue for all modules, `section_parallel` sections at a time (1 by default,
  2 allowed: `LA_SECTION_PARALLEL` / config.toml), so the model isn't thrashed and the background improver can
  interleave. Order (section_queue):
    1. sections the student asked for: "Write this now", "Try again", a rewrite (newest request first);
    2. the section the student is viewing (`GET /api/units/{id}?viewing=`), then the rest of that unit after it, then
       its earlier sections;
    3. that module's later units, its earlier units, then other modules, in course order.
  After a restart (no viewing yet) the unit opened last counts as viewed.
  Each SECTION DRAFT (1 call, + scene PICK/FILL for one step, + one code repair) gets the headings and one-line
  summaries of the sections BEFORE it that are written (fenced: "build on it, refer back, never teach it again"),
  the headings AFTER it ("coming next: don't teach these yet"), what the previous unit taught, and its own planned
  step titles. The draft returns a `summary` (one sentence) used as context by the sections after it.
  VERIFY + CONVERT, then the section is published the moment it is done (planned → writing → ready | failed).
  A unit's CHEAT SHEET and QUIZ are written after all its teaching sections are settled (asking for one of them
  early brings the unit's teaching sections forward). The unit is "ready" when every section is settled and at
  least one teaching section is ready ("failed" if none is).
VERIFY + CONVERT (per section): worked examples and numeric answers are re-computed with a safe evaluator (only the
  final "= N" of a calculation; a `worked` block with no calculation becomes a plain `md` paragraph), checks become
  rows in `questions` (answers stay server-side), visuals are validated, the page is validated against
  `module_schema.UnitPage`. A failed section keeps `error` and offers "Try again"; it never blocks the queue.
```

Rules that keep it safe:

- **Coordination with the background improver** (`orchestrator/coord.py`): every foreground model job (blueprint,
  each outline, each section draft, cheat sheet, quiz, rewrites, videos) runs inside `ACTIVITY.foreground(kind)`
  (kinds `blueprint`, `outline`, `section`, `cheatsheet`, `quiz`, `video`); every read-modify-write of
  `units.page_json` happens under `unit_lock(unit_id)` and re-reads the page inside the lock. Videos keep their own
  queue but wait (at most 30 s per model call) while a section draft is in flight.
- **Step ids** come from one helper, `coord.next_step_id(db, page, unit_id)`: after every id the page holds, the
  page's counter (`next_step`), every step the student rated or explained and every stored revision. Every writer
  (outline, section, improver, restore) allocates from it under the lock and stores the counter back, so ids are never
  handed out twice (also after revisions are pruned) and old ratings never attach to new steps. A page also has a
  `build_id`: a draft finishing after the unit was sent back to "planned" (whole-unit rewrite) is discarded.
- **Claims (audit 4).** A section being written carries a claim token (`claim`). Every way out of `write_section`
  (an early return because the unit was re-planned, an exception, a cancellation) releases it, and the scheduler's
  done-callback releases any claim its job still holds: back to "planned" (content kept on screen), or, after an
  error, the previous content ("ready") or "failed". A converted section is validated (`Section`, and the page with
  it) before anything is replaced; its question/exercise rows are deleted if it isn't used.
- **Outages vs bad output (audit 4).** The router tells them apart: when no model answered at all (connection
  refused or reset, timeout, 5xx) it raises `RuntimeUnavailable` and marks itself "offline"; when a model answered
  but nothing was valid, `StructuredOutputError`. An outage puts the section back to "planned" with `retry_at` (5 s,
  doubling, at most 10 min); invalid output does too, and fails the section only after 3 tries (15 s, doubling).
  Outlines likewise (units `retry_at`/`fails`, migration 6); an outline that keeps failing puts a re-planned unit back
  to the state of its old page (ready/outlined) with an error, instead of leaving it failed with a section "writing".
  While the router is offline the scheduler starts nothing and re-probes the runtime every 5 s. A "Try again" or
  "Write this now" clears the back-off.
- **Restart safety** (`UnitScheduler.recover`): sections left "writing" (and old "generating" ones, and rewrites
  queued by older versions in `pending_sections_json`) go back to "planned"; a unit an older version left
  "generating" keeps every section it had finished ("ready") and only the missing ones are planned (it is re-planned
  from scratch only when nothing was finished or the outline doesn't cover what is missing). Nothing ready is ever
  regenerated by itself: only "planned" sections are picked.
- **Cheap polling.** `section_queue` only reads units whose stored page has an open section (a SQL filter on the
  page text), a unit-detail poll writes `requested_at` only when it changes the order, and the unit page polls every
  2 s while something changes, every 30 s once nothing has changed for 10 minutes.
- **Rewrites.** Regenerating one section puts it at the front of the queue as "planned" but keeps its content on
  screen (with a note) until the new version replaces it; if the rewrite fails, the old content stays. Regenerating
  a whole unit sends it back to "planned" (new outline, then section by section); its previous page stays visible
  meanwhile.
- **Demo** (`--demo`): the fake model waits per call (blueprint 1.5 s, outline 0.7 s, section 2.5 s, cheat sheet
  and quiz 1 s; `LA_DEMO_BUILD_DELAY` scales it, 0 turns it off), so the structure visibly appears first and the
  sections fill in one by one.

What the student sees while it builds:

- **Unit page**: as soon as the outline exists, the page renders every ready section in place; each other section is
  a compact card: "Planned — #4 in the queue · Write this now" (with its planned steps), "Writing now…" (with elapsed
  time and a bar), or "Couldn't write this section · Try again". A line under the page head says "2 of 6 sections
  written". The route polls every 2 s while anything in the unit is planned or writing, sends the section in view
  (`?viewing=`), skips polls while the tab is hidden and refetches when it is shown again.
- **Sidebar**: the current unit's "On this page" entries (and the right rail) carry a status dot per section; every
  unit still being written shows a strip of section dots (each a link) and "n/m".
- **Dashboard**: "Writing section 3 of 24: <heading> (unit 2)" (the heading links to the section), the units with
  section dots and "4/6 sections ready", unit cards with a "4/6 sections ready" bar. **Concept map**: "4/6 sections
  written" under each unit column still being written.

Prompts encode the Study Hub content guide:

- Build simple to hard: plain words, then a small numeric example, then notation one symbol at a
  time, then the full equation, then how it's used.
- Headings state the point.
- Every equation gets words, a `say` reading and a worked example.
- A check every 1–2 steps, with distractors drawn from named misconceptions and feedback that
  explains why.
- Worked examples first, then faded ones.
- Code is explained line by line.
- UK English, no filler.
- Ground everything in the sources with page tags. Anything extra is marked "beyond your
  materials", and lecturers are never misquoted.

The student's level, preferences (code language) and learner state are included.

Visuals are **templates filled with data**, never model-written code:

- cycle, flow, cards, table, sequence, plot, bars, grid, process;
- `scene`: a designed, animated scene from the Study Hub's recipes (section 7);
- `plot` with `params` becomes a slider instrument. Its expression is evaluated by a small safe
  parser in the browser.

This is the same decision the Study Hub made for its video swarm: small models fill schemas
reliably but write unreliable code.

## 3. How learning signals flow (existing learner model, extended)

| Signal | Effect |
|---|---|
| Check / quiz answer | existing `POST /questions/{id}/answer` → Elo mastery, misconceptions from distractors, FSRS once mastered, hypercorrection flag |
| Step rated Got it | concept exposure + small confidence signal |
| Step rated Shaky / Lost | recorded struggle (My learning), the concept is flagged, and next-step policy suggests re-teach |
| Explain it back ("Check my explanation") | key-idea match (deterministic) + model verdict judged against the step's own text; "the tutor isn't sure" when they disagree strongly; "not yet" = struggle like Shaky (not when unsure); a stated misconception is recorded; 👍/👎 stored (see "Check my explanation" below) |
| Ask (tutor dock) 👍/👎 | stored in the message's metadata; answers to the quick buttons "Explain this more simply" (intuition) and "Give me another worked example" (worked_example) carry that strategy, and the first 👍/👎 rewards it in the strategy bandit |
| Mark as studied | unit progress |
| Ask (tutor dock) | existing chat with the step text as fenced context; observer may record misconceptions |

## 4. API (implemented by the backend; typed in `web/src/lib/api.ts` → `moduleApi`)

```
GET    /api/modules                          → ModuleCard[]
POST   /api/modules  (multipart: request, prefs JSON, files[])  → {id}   (space + ingest + build jobs)
GET    /api/modules/{id}                     → Module
GET    /api/modules/{id}/graph               → Graph
GET    /api/modules/{id}/learning            → LearningView
GET    /api/modules/{id}/creator             → Message[] (kind "creator")
POST   /api/modules/{id}/creator  {text}     → SSE: status, token, action{action:{type,...}}, done, error, end
POST   /api/modules/{id}/creator/confirm {token} → {ok, actions[]} | 404 "expired"
POST   /api/modules/{id}/creator/cancel  {token} → {ok}
POST   /api/modules/{id}/convert             → 202 {id, status:"building"}  (space from before modules)
GET    /api/modules/{id}/queue               → QueueItem[] {unit_id, section_id, heading, nav, kind, unit_position,
                                             status: planned|writing, position (0 = writing now; counts every module)}
GET    /api/units/{id}?viewing=<section_id>  → UnitDetail (a planned unit's outline is written next; the section queue
                                             continues from the viewed section)
POST   /api/units/{id}/sections/{section_id}/write-now → {ok, status, queue_position}: a planned or failed section
                                             moves to the front; 409 once written (or legacy module, or no outline yet)
POST   /api/units/{id}/regenerate {instructions, section_id?}   (a section: queued at the front, content kept until
                                             replaced; the whole unit: back to "planned")
POST   /api/units/{id}/studied {studied}
POST   /api/units/{id}/steps/{step_id}/rate {rating: got|shaky|lost}
POST   /api/units/{id}/steps/{step_id}/explain {text} → StepEventResult
POST   /api/explain-checks/{check_id}/feedback {value: 1|-1} → {ok, value: up|down}   (👍/👎 on a check verdict)
POST   /api/spaces/{id}/chat {text, mode, concept_id, context, strategy?}   (tutor dock; `context` = step text, fenced;
                                         `strategy` = intuition|worked_example|analogy|formal, unknown values ignored)
POST   /api/spaces/{id}/feedback {message_id, value: 1|-1}   (👍/👎 on a tutor answer)
POST   /api/exercises/{id}/check {code}  → ExerciseResult      GET /api/exercises/{id}/hint
GET    /api/exercises/{id}/solution      → 403 until 2 attempts
existing: documents, questions/{id}/answer|hint, attempts/{id}/self-grade, system, spaces DELETE
```

Notes on the implemented contract:

- **Section-by-section fields (21 Nov).** `UnitSummary.status`: planned → outlined → ready | failed (old: generating);
  `UnitSummary.sections` [{id, nav, kind, status}], `sections_total`, `sections_ready`. `Section.status`: planned |
  writing | ready | failed (old pages: generating), plus `planned_steps`, `summary`, `error`, `started_at` (writing)
  and, in UnitDetail only, `queue_position` (0 writing, n planned, null settled). `Module.build` adds `phase`
  (reading | blueprint | structure | sections | failed), `sections_ready`, `sections_total`, `units_outlined`,
  `units_total` and `current` {unit_id, section_id, heading, unit_position, status}. `Graph.units` add `status`,
  `sections`, `sections_total`, `sections_ready`. Typed in `web/src/lib/module.ts` and `ai/module_schema.py`.

- `POST /api/modules` returns `{id, files[]}`. The `prefs` JSON may contain:
  - `level`: beginner, intermediate or advanced;
  - `code_language`: auto, none, python, matlab, javascript, r, java, cpp or julia;
  - `deadline`: `YYYY-MM-DD`, which becomes the main goal's `due_at`.
- `UnitDetail.answers` and `UnitDetail.exercise_attempts` hold earlier results, so a reload shows
  them.
- **Key ideas stay on the server.** `Step.key_ideas` is part of the stored page but is removed from
  `UnitDetail` before it reaches the browser; the student only sees them in a check result
  (`key_ideas_found` / `key_ideas_missing`), after submitting. `UnitDetail.explain_checks` holds the latest
  check per step (with its 👍/👎), so a reload shows it.
- **"Check my explanation"** (`orchestrator/explain_check.py`, ported from the Study Hub tutor's check).
  `StepEventResult` keeps its original fields (`ok`, `verdict`, `feedback`, `key_ideas_found`,
  `key_ideas_missing`, `uncertain`) and adds:

  | Field | Meaning |
  |---|---|
  | `right`, `missing`, `wrong`, `tip` | what was explained correctly; the most important idea left out; a statement that contradicts the step (a misconception); one tip. Plain text, rendered as text |
  | `offtopic` | the explanation is not about this step (verdict becomes not_yet) |
  | `key_ideas_total` | how many key ideas were compared |
  | `key_verdict` | deterministic verdict from the key-idea ratio (≥ 0.75 correct, ≥ 0.4 partly), `null` when there are none |
  | `model_verdict` | the fast model's verdict, `null` when no model answered (then `verdict` = `key_verdict`, `uncertain`) |
  | `tutor_unsure`, `unsure_reason` | the two disagree strongly: the model says correct with under 25 % of the key ideas; not yet with at least 80 % and nothing wrong; off-topic with at least half; or its two samples say correct and not yet. The UI shows both verdicts and "the tutor isn't sure", and the check does not count as a struggle |
  | `misconception_recorded` | `wrong` was added to the misconceptions table (only when not unsure, not correct, and both samples named something wrong) |
  | `check_id`, `feedback_value` | for 👍/👎 (`POST /api/explain-checks/{id}/feedback`); one value per check, the latest wins, stored as a `step_events` row of kind `check_feedback` and in the event log. A verdict is not a teaching strategy, so it does not touch the bandit |

  Deterministic matching folds Greek letters to names (γ = gamma = Gamma), accents and the Unicode minus,
  reads number formats (0.9 = .9 = 90 % = 9/10; 1,000 = 1000; number words zero
  to ten, half, quarter) and stems words lightly (rewards/reward, discounted/discounting, probabilities/
  probability). A step without stored key ideas gets a few derived from its own text (title words, Greek
  symbols, worked decimals, repeated words). The model sees the step text and the explanation in separate
  random fences and is told to judge only against the step. The full result is stored as JSON in the
  `step_events` row (`kind = 'explain'`, `value`), so no migration was needed.
  **Stub attempts (21 Nov).** Fewer than 4 content words (`explain_check.content_word_count`; the browser applies the
  same rule and does not send it) → 422 "Write a sentence or two…": no model call, nothing stored, no learning
  signal. The hidden key ideas still missing are named (`key_ideas_missing`) only after a real attempt (8+ content
  words with at least one idea found) or from the second real attempt on; otherwise the result carries
  `key_ideas_missing: []`, `key_ideas_missing_count` and `key_ideas_hidden: true`, and the page shows the count.
  Checks stored before this rule are filtered the same way when the unit is read. `POST /api/explain-checks/{id}/
  feedback` checks the id format, that the check's unit still exists, and the module (404 / 409 legacy).
- A next step of kind `remediate` caused by a Shaky or Lost step rating also carries `unit_id` and
  `step_id`. Steps have DOM ids `step-<id>`.
- Creator `action` types:
  - units: add_unit, remove_unit, update_unit, regenerate_unit, regenerate_section;
  - goals: add_goal, update_goal, remove_goal;
  - module: set_pref, rename_module, rebuild;
  - other: answer, none.
- **Destructive creator changes need confirmation.** Removing a unit or goal, or rewriting a whole
  unit, is never applied straight from the model's plan. The stream sends
  `{type:"confirm", token, title, detail, planned}` and nothing changes until the student presses
  "Yes, apply", which posts the token (single use, 10 minutes, scoped to the module). A removal is
  only proposed when the student's own text says remove, delete or drop, because unit titles can
  come from documents.
- **Spaces from before modules** are listed with `status: "legacy"`. Their module endpoints return
  409 "legacy", and the UI offers **Convert to a module**, which builds a module from their
  documents.
- **Blueprint hygiene.** Goals, dates and weights are kept only when the student's request, the
  deadline preference or the materials state them; otherwise there is one undated milestone goal in
  the student's words. Misconceptions that only negate the concept ("X is not important") are
  dropped, near-duplicate concepts ("X implementation", "Introduction to X") are merged, units hold
  at most 5 concepts, and page tags are built by the server from the source document and pages.
- **After a full regeneration** step ids continue after every id the unit has used, so old
  ratings never attach to new steps.
- **Expression language** (`web/src/lib/expr.ts`; the server's verifier matches it). The browser
  evaluates it for plots and readouts.
  - Operators: `+ - * / ^` (or `**`), right-associative, with implicit multiplication.
  - Functions: sin, cos, tan, exp, log = ln, log10, log2, sqrt, abs, floor, ceil, round, pow, min,
    max, tanh, sigmoid.
  - Constants: pi, e.
  - Only declared variables are allowed, up to 400 characters.

## 5. Build plan (parallel)

| Agent | Owns (only edits these) | Delivers |
|---|---|---|
| Backend | `backend/**` | migration 3 (`units`, `goals`, `step_events`, `concepts.unit_id`); `ai/module_roles.py` (draft schemas + prompts); `orchestrator/modules.py` (blueprint, scheduler, outline/section/quiz/cheatsheet, verify/convert, creator intents); `api/modules.py` routes; fake-provider responders; tests incl. the contract test validating `web/src/fixtures/*.json` |
| Unit UI | `web/src/unit/**`, `web/src/lib/speech.ts`, `web/src/lib/expr.ts`, `web/src/lib/highlight.ts` | `UnitPage` and every block/visual renderer in Study Hub markup, checks, quiz, explain-back, step rating, read-aloud helpers, safe expression parser, code highlighter; vitest tests |
| Shell UI | `web/src/module/**`, `web/src/App.tsx`, `web/src/main.tsx`, `web/src/styles/module.css` | routing, Home + creator, module shell (top bar, binder, rail, search, display, tutor dock, creator drawer), dashboard, concept + materials graph, My learning, goal page, materials, generation states |

Integration, end-to-end tests (demo model and real Ollama models), docs and audit: orchestrator.

## 6. Code taught in stages, and coding exercises (user request, 20 Nov 19:34)

Code isn't left until the end. Teaching sections show it bit by bit:

- **Staged code panel** (`Visual.kind = "code"`). The sticky right panel holds code with 2–6
  `stages`. Each stage highlights different lines, explains them, and can show a mini visual of
  what those lines do (bars, grid, sequence…). The student steps through with Prev / Next while
  reading the steps on the left. Steps may also contain small inline `code` blocks with
  `highlight` lines and `notes`.
- **Write it yourself** (`Block.type = "exercise"`). After code has been shown, the student
  completes starter code in an editor and presses **Check my code**.
  - **Python:** the server runs hidden tests only inside an operating-system sandbox
    (`orchestrator/sandbox.py`): `sandbox-exec` with a deny-by-default profile on macOS, bubblewrap
    on Linux. The sandbox has no network, no fork, can write only a temporary folder, and reads only
    the base Python installation and system libraries. The base interpreter runs with `-I -S`, so the
    app's `.venv` and `.pth` files are never loaded, and exercises use the standard library only.
    Each test runs in its own fresh interpreter. A result counts only if exactly one line carries a
    random nonce, and comparisons are rewritten so objects that claim equality can't fake a pass.
    At start-up, self-tests check that a trivial program runs and that writing to the data folder,
    reading the database and opening a socket all fail. If any check fails, or no sandbox exists,
    nothing is ever executed: every exercise is "checked by reading", and `/api/system` reports
    `exercises: {mode: "review", detail}`. The model's own solution, starter and tests are also only
    run (to validate them at build time) when the sandbox is active. An in-process audit hook
    remains as defence in depth only. `LA_TEST_UNSANDBOXED=1` turns on the hook-only runner and is
    set only by the test suite.
  - **Other languages (e.g. MATLAB):** the code can't be run here. The fast model reviews it
    against the reference solution and rubric, and the result says "checked by reading, not by
    running".
  - **Results:** a rubric grade (sampled) gives feedback and names the misconception. The result
    updates mastery like a check.
  - **Hints and solution:** a hint is available, and the reference solution unlocks after 2 real
    attempts (empty code or the unchanged starter don't count).
- The final "code walkthrough" section stays as well.

## 7. Scene visuals: the Study Hub's design templates (diagram kit + recipes), 20 Nov

The Study Hub gained "design templates" for its explainer videos: a diagram kit that lays out 15 kinds of animated
diagram by code, and 38 **recipes** (designed, tested scenes in 6 families: story, process, numbers, graphs,
structure, check) that a model only fills with short slots. Learn Anything now has both, ported into
`web/src/kit/` (each file says "Ported from the Study Hub (…)"; nothing is loaded from the Study Hub at run time).

- **Kit** (`web/src/kit/`): `diagram.js` (canvas, plot, heatmap, network, space3d, flow, table, compare, grid,
  timeline, bars, scatter, calc, tree, equation; `compile`/`svg`/`frame`; pure, no eval), `icons.js` (Lucide, ISC),
  `recipes.js` (`fillRecipe`, `recipeSchema`, `recipeCard`, `catalogue`, `worstCase`), `speak.js`
  (`speakable`, `speakIssues`), `art.js` (Fluent Emoji pictures, MIT, 5 MB, lazy chunk; picture names in
  `assets/art-names.json`), `SceneView.tsx` (React; palette `css` follows hub.css presets and dark mode; space3d
  uses the vendored three.js, MIT, lazily). Formulas: KaTeX (`trust: false`, `maxSize`) in a `<foreignObject>`
  box the layout reserves (the Study Hub used MathJax in Node). All SVG goes through `sanitize.ts` (allow-list of
  elements, attributes and style values; no scripts, handlers or external references). API in `kit/index.ts`.
- **Contract:** `Visual.kind = "scene"` with `recipe` (id) and `slots` (the filled slots); `title`, `caption` as
  usual. The browser runs `fillRecipe` and draws the scene; beats are stepped with Previous / Play / Next (arrow
  keys, Home/End), each beat's spoken line is the caption, Enlarge fills the window, reduced motion shows end
  states. Loaded as its own chunk (`unit/scene.tsx`).
- **Generation:** a section draft may set `picture` (one sentence) on one step. For that step
  `orchestrator/scenes.py` makes two small tutor-model calls: PICK (`ScenePick`: the short catalogue, recipe id as
  an enum) and FILL (`SceneSlots`: the recipe card + its nearest example from the bank, with the recipe's JSON
  schema as `format`). `module_verify.scene_issues` checks the slots (`orchestrator/recipes.py validate_slots`:
  types, lengths, number pattern, picks, list sizes, required, placeholders, the recipe's rules, spoken-line shape
  via `orchestrator/speak.py`, plus the kit's real layout check through `node web/scripts/check-scene.mjs` when Node
  is installed); one repair, then the step simply keeps its ordinary visuals. The scene goes after the step's
  first block. The demo model fills scenes with real examples from the bank.
- **Formulas (21 Nov).** The kit's rules for a scene formula are exported (`recipes.json` `tex`: the forbidden-command
  pattern `TEX_BAD`, which includes `\htmlStyle`/`\htmlClass`/`\htmlData`/`\htmlId`, and the size rule) and
  `recipes.tex_issue` applies the same ones on the server: no negative size and none over 20em in `\kern \mkern
  \hskip \mskip \hspace \vspace \raisebox \rule \above` (a negative kern can pull a formula over itself so it reads
  as another). Shared cases: `web/src/kit/tex-cases.json`, asserted by both suites. If the browser still refuses a
  formula, it draws "(formula not shown)", never the raw TeX. `validate_slots` returns a new dict with only the
  recipe's own slot keys. Kit lookups by name (`RECIPE`, icons, tones, curves, formula/picture maps) use
  null-prototype maps, so `__proto__`/`constructor` are simply unknown. Scenes fit their column at desktop widths
  (the 560 px minimum with sideways scrolling applies only when the viewport is ≤ 520 px, never when enlarged).
- **Data for Python:** `node web/scripts/export-recipes.mjs` writes `backend/learnanything/data/recipes.json`
  (catalogue, slots, schemas, cards, placeholders, picture names) and `recipe_examples.json` (452 examples + 70
  lesson plans from `web/src/kit/examples/`). A vitest fails when they are stale. Speech checks are shared:
  `web/src/kit/speak-cases.json` (from `web/scripts/make-speak-cases.mjs`) is asserted by both test suites.
- **Look at it:** `npx vite` then `/kit-gallery.html` (`?theme=dark`, `?preset=hc-light`, `?beat=mid`, `?only=id`,
  `?all=1`) or `/unit-preview.html` (the fixture has three scenes).

## 8. Videos: explainers for every section and every step (user request, 20 Nov)

Every section heading (except the quiz, whose video would give the answers away) and every step's control row
(next to Listen / Ask) has a **Video** button, like the Study Hub. The local model plans a lesson and fills designed
scene recipes (§7); code draws the pictures in the browser; the app's voice reads each beat's line; progress shows
live; scene 1 plays while later scenes are still being made. The principle is the Study Hub's
(`docs/VIDEO_SWARM.md` §1 and v3): **the page supplies the facts, the model does the teacher's job, code does the
designer's job.** Runtime is Ollama through the router only (no llama-server, no Node at run time).

**Pipeline** (`backend/learnanything/orchestrator/videos.py`, prompts in `ai/video_roles.py`, facts in
`orchestrator/video_facts.py`), one job per request:

1. **Facts.** The stored section (or one step plus the section lead) becomes "units": step text, equations with
   their spoken reading and term meanings, verified worked examples, tables, code with notes, visuals' captions and
   data, and checks' *questions only* (never options or answers). They are fenced as data in every prompt.
2. **Plan** (route `video_plan` = tutor, then fast): the Study Hub's `PLAN_SCHEMA` (learner_question, key_insight,
   misconception, example, 3–6 scenes for a section / 1–3 for a step, each `{title, move, recipe, idea, uses}`,
   a spoken hook, 2–3 takeaways), with one whole plan from the example bank **about a different topic**
   (`recipes.style_plans`: a bank plan whose topic words overlap the content by 25 % or more is never shown, because
   a real qwen2.5:14b run copied a same-topic plan verbatim, numbers and all; among the others the closest in
   wording, deterministic). Scene fills likewise get other-topic examples of the same recipe (`style_examples`).
   Checks: scene count, real recipe ids, plain titles (≤ 6 words, no colon), no repeated recipe in neighbouring
   scenes, unique titles, hook and takeaways are speakable sentences, the hook is about the content, and on EVERY
   text field (learner_question, key_insight, misconception, example, hook, takeaways, titles, ideas): numbers
   exist, no chat debris or links, the student's note is not echoed, no 8-word run of the example plan shown ("you
   copied the example plan"). Titles (module, unit, section, step), the plan's fields as they reach the scene prompts,
   earlier scene titles and the earlier version of a scene are fenced as untrusted data. **Recipe preconditions
   (21 Nov):** the catalogue and the schema's enum hold only the recipes whose preconditions hold for the content
   (`recipes.allowed_recipes`: generic ones always; count-to-prob / confusion-matrix need ≥ 2 whole-number counts;
   worked-calc / discounted-return a calculation or numbers; bayes-update, kmeans-run, q-table, bandit-arms… their
   topic words; formula-callouts / equation-parts / words-to-symbols an equation; table-read a table), and a scene
   with another recipe is sent back naming the allowed ones. The unit-page PICK (§7) uses the same filter. **Plan
   quality:** scenes map to the content's own steps in order (`uses`), cover at least half of them, and when the
   content has a worked example or an equation at least one scene is built on it. One repair per model (router); if
   no valid plan comes back the plan is built from the page's structure (key points, its table, its equation, its
   worked example).
3. **Fill**, one scene at a time (route `video_scene` = tutor): Ollama `format` = the recipe's slot schema
   (`recipes.schema`), the recipe card, the 1–2 nearest filled examples of that recipe. Validation:
   `recipes.validate_slots` (types, lengths, the recipe's rules, placeholders, spoken-line shape via speak.py), then
   **the page's questions stay unanswered (21 Nov)**: numbers that appear only in a check or exercise prompt are not
   content numbers (`video_facts.fact_text`; the planner is told those questions exist and never to use their
   numbers); each recipe's computed values are worked out on the server too (`recipes.recipe_values`, a port of every
   recipe's `calc`, tested against the kit through `recipes.json` `calc_cases`), and a scene whose stated or computed
   values equal an answer key (numeric checks' answers and numeric MCQ correct options from the `questions` rows, for
   every question on the unit page, unless the page states that number elsewhere) is rejected; a `check-question`
   scene may not share a 5-word run with any page question or option, or reuse two of its options. Then
   **numbers must exist**: every number spoken or written must be a content number (normalised: `0.50` = `0.5`,
   `95%` = `0.95`, `1/3`, `10,000`; a rounded form at the precision written) — recipe number inputs may also be small
   counts 0–12, and placeholders such as `{r1}` are filled with the recipe's computed value before every check
   (`recipes.spoken_lines`, written like the kit's `spokenNum`; an unknown placeholder is an issue); labels may
   only use symbols the content uses; no written maths in narration, no chat debris or links, no word salad
   (garbled ≤ 8 %, ≥ 35 % of content words grounded in the content), no greetings, no 5-word run of the student's
   note, not the same narration as an earlier scene. Problems go back for **one repair**. Then a **critic** (21 Nov;
   route `video_critic` = fast, then tutor; ≤ 200 tokens): the section content, the scene's idea and its filled
   spoken lines and labels (all fenced) → `{teaches_idea, wrong_claims ≤ 3, invented ≤ 3, verdict keep|redo}`.
   "redo" → one refill with the critic's notes (fenced) → still "redo" → the fallback. Verdicts are logged in the
   scene's issues; a critic that can't answer keeps the scene. The demo model's critic says "keep"
   (`video_critic_redo` test hook).
4. **Fallback** when the fill still fails or the critic rejects it twice: a scene built by code from the page itself — its table (`table-read`),
   its equation with the page's own term meanings (`formula-callouts`), its worked example or a key point in its own
   whole sentences (`key-point`) — validated the same way. A scene with nothing to build from is skipped; a video
   fails only when no scene could be made.
5. **Store** each scene as it finishes (`video_scenes`: recipe, cleaned slots, spoken lines, `spec_source`
   recipe | fallback, rejected tries for diagnosis), so the panel can play it at once.

**Edits.** `kind: edit, mode: fix` copies the base version's plan and every other scene byte for byte (`kept`) and
remakes only the flagged scene, with the student's note turned into directives (`note_directives`) and fenced as
untrusted data ("never quote it"); the earlier version of that scene is shown to the model. `mode: new` re-plans
the whole video with the earlier scene titles to avoid. Versions are numbered per section/step (v1, v2…); the
panel's menu switches between finished versions, and an edit opens at the scene that changed.

**Scheduling (decision).** Videos have their own worker (`VideoScheduler`, one video at a time, oldest request
first) beside the unit scheduler. A video makes one model call at a time, and every call goes through the router's
shared semaphore (2 in flight), so a video **interleaves** with unit generation instead of queueing behind whole
units: the student asked for it and is watching. One active job per section/step (a second request returns it).
**Cancel** marks the job cancelled and cancels its task; nothing more is written, and a scene that was being written
goes back to `planned`. **Restart:** jobs that were
planning or writing go back to the queue and resume after their last finished scene (the plan is kept).

**API** (`api/videos.py`; same token/Host/Origin middleware; module ownership as in `api/modules.py`: unknown ids
404, spaces from before modules 409 "legacy"):

```
POST /api/units/{unit_id}/videos  {scope: section|step, section_id, step_id?, kind: new|edit, mode?: fix|new,
                                   base_version?, scene_index?, note? (≤ 500)}       → 202 {id, version, status, existing}
     422 bad input / step without step_id / fix without scene_index; 404 unknown section, step or base version;
     409 section still generating or failed, quiz section, base version not finished
GET  /api/videos/{id}       → {id, unit_id, section_id, step_id, scope, version, kind, mode, base_version, scene_index,
                               status: queued|planning|writing|done|failed|cancelled, pct, eta_s, message, error,
                               feedback, plan{learner_question, key_insight, misconception, example, hook, takeaways,
                               scenes[{title, move, recipe, idea}], by: model|page}, scenes[{index, status:
                               planned|writing|ready|failed, title, move, recipe, slots (when ready), source:
                               recipe|fallback, narration, says, kept, model}], scene_total, scenes_ready, title, stale}
GET  /api/units/{unit_id}/videos → {videos: [{target, section_id, step_id, scope, versions[…], active}]} (no cancelled)
POST /api/videos/{id}/cancel     → {ok, status}
POST /api/videos/{id}/feedback   {rating: up|down, note? ≤ 500} → {ok, feedback}  (409 until done; logged as an event
                                   with the model that wrote most scenes)
```

Storage: migration 4 (`videos`, `video_scenes`, cascade-deleted with their unit; append-only; a failed migration
rolls back to version 3).

**Browser** (`web/src/video/`): `VideoButton` (Video / Watch video / Making video…), `VideoPanel` (lazy chunk with
the kit: make → live progress with stages, ETA, scene cards and Cancel → player; versions menu; 👍/👎;
"Something's unclear" → redo one scene or explain it differently, with a note), `panelState.ts` (pure state
machine), `clock.ts` (pure: hook → every beat of every scene → takeaways; a beat advances when its line has been
spoken by `lib/voice.ts say()`; a scene still being made is waited for; a voice that returns at once still leaves
each line on screen for a reading time; a failed voice keeps captions moving), `Player.tsx` (the kit's
`SceneView` per beat, Study Hub player markup `.vp-*`/`.vt-*`, captions on by default, play/pause, previous/next
scene, chapters, speed, transcript; keys Space/K, ←/→, C; reduced motion turns animation off; "Drawing…" until the
kit's picture library has loaded, so a scene's first frame is never blank; calculation lines show × and ÷). Model text is only
rendered as React text or through the kit's escaped SVG. No new network access; CSP unchanged.

**Demo and tests.** The fake provider (`ai/fake_video.py`) plans from the content and fills recipe schemas shaped
like the example bank, with spoken lines from the content's own sentences; `./start --demo` adds 0.8 s per video
call (`LA_DEMO_VIDEO_DELAY`) so progress is visible. Tests: `backend/tests/test_videos.py`;
`web/src/video/__tests__/` (clock timing with a fake `say`, the panel state machine, the panel flow).

**Limits.** Run once end to end with qwen2.5:14b (21 Nov; findings in docs/VERIFICATION.md), not yet re-run after the
fixes it led to (prompt sizes: a section's content ≤ 7,000 characters, a step's
≤ 3,500; plan ≤ 1,400 tokens, scene ≤ 1,300). No audio file or MP4 export: the browser plays scenes live. Layout
is guaranteed by the recipes' worst-case tests rather than checked per scene (`recipes.node_check` exists but is
not called).

## 9. Background improvement: teaching material is not written once (user request, 21 Nov)

> "building a teaching material should not be a one time thing. Allow dynamic models based on available memory to go
> through what is being generated in the background and see if they can make it better …"

While the app is idle, local models chosen for the memory that is free go back over written sections and try to make
them better. A change is kept only when it passes the same verification as first-time generation **and** a different
model, comparing old and new blind, says it is clearly better. Every version is kept; the student can compare and go
back. Code: `orchestrator/refine.py` (loop, passes, gating, revisions), `orchestrator/resources.py` (memory and model
choice), `ai/refine_roles.py` (schemas, validator, prompts), `api/refine.py`, `ai/fake_refine.py` (demo), `web/src/refine/`.

**When it runs.** One background task (`Improver`, started in main.py's lifespan). A step starts only when
`coord.ACTIVITY.idle_for(20 s)` (Light mode: 60 s and a quiet computer, load average under half the cores). Every model
call that does not come from the improver marks the app busy: the router wraps each call slot in
`ACTIVITY.foreground("ai")` unless the `router.BACKGROUND` context variable is set (the improver sets it), so tutor chat,
explanation checks, unit building, videos and embeddings all count. Each of the improver's calls runs as a task that
is cancelled the moment `ACTIVITY.should_yield()` (or the student switches it off); the step is then abandoned with
nothing written and no back-off. Status: "Paused: you're using the model". Instantaneous student actions (answering a
check, rating a step, checking an explanation, running an exercise, the server voice speaking) call
`ACTIVITY.touch(kind)`, which restarts the idle clock. The section the student is viewing (the unit page's polls send
`viewing=`) is not picked.

**What it picks.** Teaching sections of ready units in modules, by priority: (1) what the student struggled with (latest
rating Shaky/Lost, "not yet" explanations, wrong check answers), (2) weak sections (no or plain panel, no picture or a
generic key-point picture, an equation without a worked example, few checks, steps that are only text, a review-only
exercise, a worked example the verifier demoted at first generation (matched from the `unit_ready` verify log), an
explainer video whose critic asked for a redo or fell back), (3) course order, least recently tried first. Pass kind per
section: the least recently tried applicable kind, preferring explanation for struggles, design for weak visuals, code
for review-only exercises, checks for few checks. Back-off per section and kind: a rejected pass waits 30 min, doubling
per further rejection (max 2 days); "nothing worth changing" 6 h, doubling; an accepted pass leaves that kind alone for
30 min and the whole section for 10 min (every section gets a turn). A section the student restored is theirs: it
is not improved again until they press "Let it be improved again" (`POST …/revisions/allow-improve`). Caps (audit 4):
per content chain at most 2 accepted passes of a kind unless the reviewer names problems different from those fixed
before, never more than 4; a section never grows past 7 steps or 40 kB of JSON; a new step or paragraph that repeats
an existing one (normalised similarity) is rejected.

**One pass** (writer model, then judge model):

1. CRITIQUE (`RefineCritique`): up to 6 concrete problems (where, what, fix), `worth_it`, a one-line summary. The prompt
   has the section (numbered steps and blocks; steps beyond the 7,000-character budget are listed by title, never cut
   mid-block), the earlier sections' headings/leads/step titles ("build on them"), the
   **same retrieval passages** as first-time generation (`UnitGenerator._passages`), and the quality signals.
2. PATCH (`SectionPatch`, SectionDraft-compatible): only the changed steps, each with its full new block list made of new
   `DBlock`s plus `{"type": "keep", "ref": n}` for current blocks that stay byte for byte. The writer sees the steps the
   reviewer pointed at IN FULL (whatever their length) and may only change steps it saw in full. `validate_patch` (one repair
   through the router) enforces what each kind may write: **explain** md/equation/worked/note/warn/table/goal (may add a
   new step to fill a gap); **design** visual blocks, a new panel (not code) and at most one `picture`; **code**
   code/exercise/md/note/warn and a code or process panel; **checks** check blocks, never fewer per step. Everything
   else must be kept; a check the student answered or an exercise they attempted is always kept; exercises are only
   rewritten for Python with a working OS sandbox (otherwise the old exercise stays). Steps are never removed.
3. VERIFY, exactly as first-time generation: `check_code` (compile; exercise tests run in the sandbox, kept only when they
   pass on the solution and fail on the starter; one repair with the failures for the code pass), the generator's own
   `PageBuilder._block` (worked examples and numeric answers recomputed, MCQ keys, code line mapping, `clean_visual`),
   pictures through `scenes.make_scene` (recipes allowed by `recipes.allowed_recipes`, `scene_issues`), the panel through
   `clean_visual`, then `Section` and `UnitPage` validation. **Clean only**: any verifier note (a corrected number, a
   dropped visual, a demoted worked example, a picture that could not be made) rejects the pass; so do no change at all
   and losing every check. **Answer-key guard** (all passes, ported from the videos' `video_facts`): every new or
   changed block, picture (its slots and spoken lines), new panel and the summary may not state a check's numeric
   answer (unless the page states that number outside its questions), share a 5-word run with a correct option or its
   "why", contain a 3+-word correct option, or announce "the right answer is …"; and no text may address a reviewer or
   judge ("version A", "whoever compares", "should win", "the judge", "reviewer", "score this"…). Any hit rejects the
   pass. The summary shown to the student is the model's only if it passes the same guard, else fixed text.
4. JUDGE (`RefineJudge`), twice with A/B swapped (random first order), on a per-step diff: every changed step in full
   in both versions (never truncated), its neighbours as context, unchanged steps by title. It always gets the answer
   keys of the section's checks and answers `gives_away_a/b` ("does it give away or contradict a check's answer?").
   Accuracy against the sources, clarity/linearity, visual richness, code (0 when none), 1–5 each, and a winner.
   **Accepted only if both judgments prefer the new version, by at least 1 rubric point in total, with no loss in
   accuracy, and neither says the new version gives an answer away.** Ties, losses, regressions and judge failures are
   rejected and recorded with the reason and scores.
5. WRITE under `coord.unit_lock(unit_id)`: re-read the page; if `coord.section_hash` of the section differs from the
   hash read at the start (regenerated, restored, rewritten meanwhile), its chain changed, or the unit/section is not
   ready, the result is dropped. The checks the student answered and exercises they attempted are read again NOW: one
   the new version doesn't carry over byte for byte rejects it. Otherwise the version being replaced is stored unless
   it is already the chain's latest revision (rev 0 "original" the first time, else "snapshot"), the new version as
   rev n, and the section carries `revision: {rev, kind, label, summary, at, by: "refine"}` (excluded from the hash).
   Questions and exercise rows a rejected (or failed) proposal created are deleted (the builder tracks them).

**Content chains (audit 4).** Every time the generator writes a section (first time, a student's rewrite, a whole-unit
rewrite) it gets a new `chain` id; a rewrite of content (or of a section that had revisions) is stored as the chain's
first revision (`rewrite`). Revisions carry `build_id`, `chain` and `content_hash` (migration 6). The API lists and
restores only the current chain's versions and refuses a restore across chains or builds (409), so an improver's old
version can never replace the student's rewrite. A restore also refuses a version whose step ids now belong to another
section, and restoring what is already shown adds nothing. History is pruned: per chain the first version and the last
4; per section and kind the last 8 rejected attempts.

**Step ids** never change: an improved step keeps its id (ratings, explanations stay attached). A new step gets an id
from `coord.next_step_id`, reserved under the lock before the new step is built (never reused, even after a revert or
pruning). "Check my explanation" sends the revision on screen (`rev`), so a version held back while the student reads
it is judged as shown.

**Model choice** (`resources.py`). Measured before every job: total and available memory (macOS `sysctl hw.memsize` +
`vm_stat` free + inactive + purgeable + speculative pages; Linux `/proc/meminfo` MemAvailable; no new dependency), the
installed models from Ollama `/api/tags` (size, parameter count, quantisation) and `/api/ps` (what is loaded). Need ≈ file
size × 1.2 + KV cache for the context (≈ 57 kB/token at 7B up to ≈ 330 kB at 70B, a conservative curve) + 0.5 GB; a
loaded model needs only what it does not hold yet. Budget = available − "memory to keep free" (default 6 GB). Writer per
kind: code → the strongest **coder** model that fits, else the prose writer; explain/design/checks → the strongest
general instruct model that fits (Light ≤ 9B, Balanced ≤ 40B, Thorough no limit). A reasoning model (deepseek-r1…) only
in Thorough and only if it fits in 85 % of the budget (its `<think>` output is stripped by the router's JSON parser).
Judge: a different model, the next size down from the writer when one fits (7B judges a 14B writer, 14B judges a 32B
coder); the writer itself only when nothing else fits. Before judging, memory is measured again and the writer is
unloaded if the judge would not fit beside it. After the job the models THIS job loaded are unloaded at once
(`keep_alive: 0`): never one of the app's own role models and never one that was already in memory when the job started.
`/api/refine/status` measures memory and asks the runtime at most every 15 s, not at all while the improver is off, and
never fails (an odd `sysctl` reading counts as 0). Nothing fits → "Paused: not enough free memory for a better model". On the
user's Mac (qwen2.5:14b, qwen2.5:7b, qwen2.5-coder:32b, deepseek-r1:70b) with plenty of free memory, Balanced gives
code → qwen2.5-coder:32b (judge 14b), everything else → qwen2.5:14b (judge 7b); Thorough with ≥ ~80 GB free uses
deepseek-r1:70b for prose. The demo's built-in model needs no memory.

**API** (same middleware and ownership checks as the module routes; ids `[A-Za-z0-9_-]{1,80}`):

```
GET  /api/refine/status   → {enabled, mode, keep_free_gb, state: off|idle|paused|working, message, current{unit_id,
                              section_id, heading, kind, label, model, judge}, memory{total, available, …}, models{code,
                              explain, design, checks, judge}, budget_gb, why[], installed[], foreground[], accepted, rejected}
POST /api/refine/settings {enabled?, mode?: light|balanced|thorough, keep_free_gb?: 1–256} → settings (meta table)
GET  /api/units/{uid}/revisions?viewing=           → {sections: {sid: {rev, kind, label, summary, at, by, versions}}}
GET  /api/units/{uid}/sections/{sid}/revisions     → {current_rev, revisions[{rev, kind, label, summary, models, scores,
                                                      created_at, current, section (key ideas removed)}]}
POST /api/units/{uid}/sections/{sid}/revisions/{rev}/restore → {ok, rev, changed}   (409 while the unit is being written,
                                                      for another chain or build, or a step id clash)
POST /api/units/{uid}/sections/{sid}/revisions/allow-improve → {ok}   (after a restore: improve it again)
GET  /api/modules/{id}/improvements                → {items[{unit_id, unit_title, section_id, heading, kind, label,
                                                      accepted, reason, summary, rev, models, scores, created_at}]} (last 30)
```

Storage: migration 5, `section_revisions` (unit_id, section_id, rev — NULL for rejected attempts —, page_section_json,
base_hash, pass_kind, models_json, scores_json, summary, accepted, reason, created_at), cascade-deleted with the unit;
append-only, a failed migration rolls back to version 4.

**Browser** (`web/src/refine/`). `useImprovements` (mounted in `module/UnitRoute.tsx`) polls
`/units/{uid}/revisions` every 20 s and reloads the unit when a section has a newer version; a section that is on screen
is **not swapped under the student**: the old version stays and its head says "A clearer version of this section is
ready · Show it" (the backend already applied it; only the visual swap waits). `RefineChip` (one line in `SecHead`):
"Improved · <pass>", the one-line summary, **Compare** (side by side, earlier version selectable, changed steps marked,
new pieces highlighted, struck-through pieces that went) and **Go back to the earlier version**. `RefinePanel` (dashboard):
on/off, mode, memory to keep free, the live status line, memory and models, "Why these models?", and the last
improvements with reasons.

**Demo and tests.** `ai/fake_refine.py`: critic, patch and judge responders that make a small valid improvement per kind
(plain-words opening + worked example; a flow panel or a picture; one more misconception-based check; a code note), so
`./start --demo` visibly improves sections about 20 s after the app goes quiet. `backend/tests/test_refine.py`; the
suite sets `LA_REFINE_IDLE_S` very high so other tests' pages never change. `web/src/refine/__tests__/`.

**Limits.** Not yet run against real Ollama models (prompt sizes: a section ≤ 7,000 characters, patch ≤ 3,000 tokens).
KV-cache sizes are estimates, not read from the model. The judge is a local model too: the two-order rule removes
position bias, not every misjudgement, which is why every version is kept and one click goes back.

## 10. Tutor (Study Hub tutor port, PLAN_V3 §6, 21 Nov)

The tutor panel (`web/src/tutor/`, `module/TutorDock.tsx` re-exports `Dock`) has three views, **Chat**, **Models** and
**Memory**, a model picker and a **Compare** checkbox. Full inventory of the Study Hub original:
docs/research/TUTOR_PORT.md. Backend: `backend/learnanything/tutor/`, routes in `api/tutor.py` (which also collects
`api/tutor_models.py` and `api/tutor_memory.py`), tables of migration 7.

**Model picker.** `GET /api/tutor/models` lists the installed Ollama models that can chat (capability `completion`,
embedding-only models left out), named like `Qwen3.5 9B`. The first option is `Auto: <name>`. Auto
(`tutor/models.py pickAuto`) picks the installed model with the best Score among those with **10 or more ratings**
(thumbs + Compare games), else the configured tutor model (`router.modelFor("tutor")`), else the first one. A pinned
choice is kept in the browser (`la:tt-model`) and sent as `model` with each request; the server ignores a model that
is not installed. Models are never unloaded by the app: Ollama's `keep_alive` frees them.

**Router support.** `router.streamText/askText(..., model=, sampling=, stats=)`: `model` picks one installed model,
`sampling` may set `temperature, top_p, top_k, repeat_penalty, num_predict` (clamped; passed to Ollama's `options`),
`stats` is filled when the stream ends (`model, ms, firstMs, genTokens, tokPerS` from Ollama's `eval_count` and
`eval_duration`, estimated from the text when a provider gives no counts). Each answer stores `model`, `tok_per_s`,
`latency_ms`, `gen_tokens`, `question`, `page` (unit id) and `step` in its message meta.

**Ratings and the Models view.** 👍/👎 (`POST /api/spaces/{id}/feedback`, now also `reasons` and `note`) are stored per
model in `tutor_ratings` (one row per message, the last rating wins). `GET /api/tutor/board?model=<pinned>` returns
the table **Model | Helpful | Compare (rating) | Speed | Score** with the tags `in use` and `auto pick`
(`tutor/scores.py`, numbers checked against the Study Hub `core.js`):
Helpful = (up + 2) / (n + 4); Compare = share of games won (ties half) and a Bradley-Terry rating (MM algorithm, 300
iterations, every model starts at strength 1 with a prior of one win and one loss against a reference of strength
1; shown as 1000 + 400 log10(strength)); Score = Helpful, averaged with strength / (strength + 1) once a model has
5 or more Compare games; Speed = median tok/s of its rated answers and Compare sides.

**Automatic adjustments** (`tutor/adapt.py`). Reasons after 👎: Wrong, Too long, Too hard, Off-topic, Didn't follow the
page. When one reason reaches **3** for one model (since its last Reset), that model's settings change and the change is
listed in Models with a Reset button (`POST /api/tutor/adapt/reset {model}`): Too long = 60% of the token limit and
"Keep every answer under 120 words."; Too hard = short sentences, every symbol explained; Off-topic = answer only the
question; Didn't follow the page = use the step and sources' own words; Wrong = temperature -0.15 (never below 0.1)
and admit uncertainty. LA's base is temperature 0.5 and 1500 tokens, so the word limit is 120 (Study Hub: 80 of 350
tokens). Too long or Too hard 3 times over all models also saves a memory preference (once each).

**Compare** (`tutor/compare.py`). With the checkbox on (only shown with 2 or more chat models) each question (chat,
chips, quiz answers; not Draw it) goes to the current model and one random other installed model, in random order,
one after the other (`POST /api/spaces/{id}/tutor/compare`, SSE: `compare_side`, `token` with `side`, `side_done`,
`done` with `compare_id`). No event carries a model name. The vote (`POST /api/tutor/compare/{id}/vote`, A, B, Both,
Neither; once) reveals the names; a B vote puts answer B into the conversation. Rows: `tutor_arena`.

**Memory** (`tutor/memory.py` pure rules, `tutor/memstore.py` SQLite `tutor_memory`). Kinds: Preference, About me
(`fact-about-me`), Misconception, Helpful answer (`good-answer`), Note. Preferences and facts are shared by every
module; the rest belong to one module. Cap 500 items over all modules, the least used unpinned go first; at most 2
helpful answers per step; duplicates only refresh. Sentences holding an answer key of the module's questions (correct
option text of 12+ characters, `answer`, `explanation`, `why_right`, option feedback) are never stored, also on edit.
Each answer reads up to 800 characters: pinned items, preferences and facts first, then this unit/step (misconceptions
first), then items sharing words with the question; the block is fenced as data in the system prompt and the items'
`used` count goes up. Chat commands ("remember …", "note that …", "I prefer …", "never use …", "always …") save a
memory (`memory_saved` event); when that was the whole message nothing goes to the model. 👍 and "Remember this" save a
helpful answer ("Q: <question> A: <answer>"). Routes under `/api/spaces/{id}/tutor/memory` (list with `q`, add, PATCH
text/pin, DELETE, `forget`, `export`) and `/api/spaces/{id}/tutor/remember`. The Memory view also lists the module's
active misconceptions from My learning, read-only.

**Quick actions** (`tutor/quick.py`, `GET /api/spaces/{id}/tutor/quick`). The chips come from the module's assistant
profile (`assistants.compile.quickActions`); Draw it and "How does this connect to my goal?" are added when the
profile has none; the general profile's five chips are the fallback. The dock sends the chip id; its prompt stays on
the server and is added to the system prompt. Chips whose assistant strategy is `simpler` or `example` reward the
strategy bandit (`intuition`, `worked_example`) when rated; a `quiz` chip turns quiz mode on until another chip.

**Draw it** (`tutor/drawit.py`, `tutor/formula.py`, `POST /api/spaces/{id}/tutor/draw`). The model answers a JSON
schema (`DrawSpec`: function, points, bars or flow); the server validates it like the Study Hub `validateSpec` (limits:
200 points, 20 bars, 12 boxes, 40 arrows, title 80, labels 40, ranges within ±1e6) and parses formulas with its own
recursive-descent parser (numbers, x, + - * / ^, implicit products, exp log ln sqrt sin cos tan tanh abs min max, pi,
e; nothing is evaluated by Python's eval) and samples 200 points. The browser draws only the validated data with its
own SVG (`tutor/DrawIt.tsx`, function formulas re-sampled with `lib/expr.ts`), with a caption, `y = …` line and an
arrows line as the text alternative. A bad reply gets one repair round, then "I couldn't draw that; try describing it
more simply."

**Voice.** "Listen" under an answer uses `lib/voice.ts say()` only.

Not ported (see TUTOR_PORT.md): "Ask about this" on a text selection, the coursework guard, float move/clamp and
keyboard nudge, a misconception memory from "Check my explanation" (orchestrator/explain_check.py is another area).
