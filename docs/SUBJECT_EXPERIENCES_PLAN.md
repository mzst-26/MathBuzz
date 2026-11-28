# Subject experiences: a plan to make every course interactive in its own way

Owner request (22 Nov 2026): "Only visuals do not help, you must be able to show things in their way. For biology we
need organ pictures from online sources or generated on the go. For music the sounds of chords, strings and so on. For
maths elements, shapes and so on. Give these access for any course and any subject. Think of what the user would need
for any course type and give the course creator and the tutor the right tools to build it as interactive and fun as
possible."

Status: plan only. Nothing here is built yet. Read with docs/DESIGN_SYSTEM.md (tokens, components) and the tools
framework (backend/learnanything/tools/, web/src/tools/renderers/).

---

## 1. Principles

1. **Do, not read.** Every key concept gets at least one *experience*: something the learner hears, touches, moves,
   builds or predicts. A figure the learner only looks at is the minimum, not the goal.
2. **The subject's own medium.** Music is heard and played, anatomy is seen and labelled, maths is moved and
   measured, a language is spoken and heard, history is placed on a map and a timeline, code is run.
3. **Predict, then reveal.** Experiences ask first ("what happens if…?"), then show. That makes them learning, not
   decoration, and gives the tutor a signal.
4. **Small, fast, local.** Everything renders in the browser from a small JSON spec. Heavy work (3D, audio synthesis,
   image generation) is optional and cached. No paid services. Works offline once assets are cached.
5. **Honest media.** Every picture or sound says where it came from: open-licensed source with attribution, the
   learner's own material, or "generated" (and generated anatomy or science images are marked "illustration, not
   reference").
6. **Same building blocks for creator and tutor.** The course creator writes experiences into sections; the tutor
   can produce the same experiences in chat ("Show me", "Let me hear it", "Let me try").

---

## 2. Architecture

### 2.1 One new block type: `experience`

A unit step can hold `{ "type": "experience", "kind": "<widget>", "spec": {...}, "ask": {...}, "media": [...] }`.

- `kind`: one widget from the registry (section 4).
- `spec`: the widget's own JSON, checked by its JSON Schema (backend/learnanything/experiences/schemas/<kind>.json).
- `ask` (optional): the prediction or task before the reveal: `{ "prompt", "answer", "explain" }` (answers are
  checked like quick checks and feed mastery).
- `media`: asset references (section 2.3), never raw URLs in the spec.

### 2.2 Widget registry (one place, both sides)

Each widget is a folder, like the tools framework:

```
backend/learnanything/experiences/<kind>/
  widget.json      name, subjects, what it teaches, cost (light / medium / heavy), needs (assets, tools)
  schema.json      the spec
  guide.md         how a model writes a good spec, with 3 to 6 worked templates
  templates/       ready specs to adapt
web/src/experiences/<kind>/
  Widget.tsx       the renderer (lazy loaded), keyboard and screen-reader accessible
  fallback.ts      text and static-image fallback for print, low power and screen readers
```

`pickExperience(subject, concept, level, budget)` chooses kinds for a section (like `pickTool`), the guide and
templates go into the prompt only for the chosen kinds (keeps small models fast).

### 2.3 Media library (pictures, sounds, 3D, maps)

`backend/learnanything/media/` with one store and four ways to fill it, tried in this order:

| Order | Source | Examples | When |
|---|---|---|---|
| 1 | The learner's materials | slide images, PDFs, recordings | always first |
| 2 | Bundled open packs (downloaded once via Installs) | anatomy SVG pack, instrument sample pack, periodic table, world map tiles, star charts | offline, instant |
| 3 | Open-licensed online sources (only when Web lookups are on) | Wikimedia Commons, OpenStax, NIH BioArt, Smithsonian Open Access, Servier Medical Art (CC BY), Freesound (CC0 or CC BY), PubChem and RCSB PDB (molecules), OpenStreetMap | missing picture or sound |
| 4 | Generated on this computer | SVG drawn by the model from a schema, procedural audio (Web Audio), procedural shapes, optional local image model (Stable Diffusion via diffusers, installed through Installs) | nothing suitable found |

Every asset row stores: id, kind (image, svg, audio, 3d, map, video), file, source URL, licence, author, attribution
text, how it was made, checksum, size. A search API (`/api/media/search?q=heart&kind=image`) returns ranked
candidates; the creator picks one and the learner can swap ("show another picture").
Rules: licence allow-list (CC0, CC BY, CC BY-SA, public domain, own material); attribution shown under the asset;
size caps; images resized and stored as WebP; audio as Opus; nothing sent online except the search phrase.

### 2.4 Audio engine (shared)

`web/src/experiences/audio/`: one Web Audio context, a sample player (sample packs from 2.3), a small synth
(oscillators, envelopes, filters), a metronome and a tuner (microphone pitch detection, local only, permission asked
when used). Used by music, languages (pronunciation), physics (waves), biology (heart and lung sounds).

### 2.5 Interaction events

Every widget reports `{ kind, conceptId, action, correct?, timeMs }` (tried, predicted, revealed, solved, gave up) to
the engagement events (`kind: "exercise"` with `experience` set). Mastery and the tutor use them like quick checks.

---

## 3. What a learner needs, per subject

Each row: what must be *shown in its own way*, the widgets (section 4) and the media.

| Subject | What the learner must experience | Widgets | Media and engines |
|---|---|---|---|
| **Music** | hear notes, intervals, chords, scales, rhythms; see them on a staff, keyboard and fretboard at once; play along; tune an instrument; train the ear | `instrument` (piano, guitar fretboard, violin, drums), `chord-explorer`, `scale-wheel` (circle of fifths), `rhythm-grid`, `score-player` (abcjs, already in tools), `ear-trainer`, `tuner`, `metronome` | sample packs (piano, nylon and steel guitar, strings, drum kit; CC0), synth fallback, microphone pitch detection |
| **Biology, medicine** | see organs and cells in place; label parts; peel layers; follow a process (digestion, mitosis, action potential); hear heart and lung sounds; compare healthy and diseased | `labelled-image` (hotspots, drag labels, hide-and-reveal), `layer-explorer`, `process-stepper`, `3d-viewer` (organs, proteins via 3Dmol, already in tools), `zoom-scale` (organ → tissue → cell → molecule), `compare-slider` | anatomy SVG pack, Wikimedia, Servier, NIH BioArt, PDB; generated SVG with "illustration" mark |
| **Chemistry** | build molecules; see 3D shape and bonds; balance equations; watch reactions; use the periodic table | `molecule-builder`, `3d-viewer`, `equation-balancer`, `periodic-table`, `reaction-stepper`, `titration-sim` | PubChem, RDKit (already a tool), 3Dmol |
| **Physics** | change a variable and see the effect; forces, motion, waves, circuits, optics | `sim-sliders` (parametric simulation), `vector-playground`, `wave-lab` (with sound), `circuit-builder`, `ray-optics`, `graph-from-motion` | JSXGraph (already in tools), small physics engine, Web Audio |
| **Mathematics** | move points and see what stays true; build shapes; manipulate functions; see algebra as area; probability by running trials | `geometry-board` (JSXGraph), `function-explorer` (sliders on parameters), `algebra-tiles`, `number-line`, `fraction-bars`, `probability-sim`, `matrix-transform`, `proof-stepper`, `step-checker` (SymPy checks each line, already a tool) | JSXGraph, SymPy, KaTeX |
| **Computer science** | run and change code; step through it; see data structures change | `code-runner` (already: exercises and Jupyter), `step-debugger` (trace with variables), `data-structure-viz` (arrays, trees, graphs animating), `algorithm-race` | sandboxed runners already in the app |
| **Languages** | hear and say words; match sounds to spelling; build sentences; conjugate | `pronounce` (play, record, compare), `listen-and-pick`, `sentence-builder` (drag words), `conjugation-table`, `dialogue` (role play with the tutor) | local voices (already), microphone, Whisper (already a tool) for checking speech |
| **History, geography, social studies** | place events in time and space; see change over time; compare sources | `timeline` (zoomable), `map` (Leaflet, already in tools, with layers by year), `source-compare`, `cause-effect-map` | OpenStreetMap, Wikimedia, public-domain archives |
| **Economics, business** | change inputs and watch curves and outcomes; run small markets; read real data | `supply-demand`, `sim-sliders`, `chart-explorer`, `scenario-decision` | open data (World Bank, OECD CSV) when web lookups are on |
| **Art, design, architecture** | look closely; compare styles; try colour and composition | `zoom-image`, `compare-slider`, `colour-mixer`, `composition-grid`, `sketchpad` (Excalidraw, already in tools) | Wikimedia, Smithsonian, Met Open Access |
| **Literature, writing** | annotate text; see structure; rewrite and compare | `annotate-text`, `structure-map`, `rewrite-compare`, `voice-read` (dramatic reading with local voices) | public-domain texts (Project Gutenberg, Kiwix already) |
| **Engineering** | assemble parts; see stress and flow; follow a system | `exploded-view` (3D, Blender exports already a tool), `block-diagram-sim`, `sim-sliders` | Blender, Manim (already tools) |
| **Psychology, health, sport** | try the experiment on yourself; see your own data | `reaction-test`, `memory-test`, `survey-to-chart`, `body-map` | none online needed |
| **Any subject** | recall, sort, order, match, predict | `flashcards` (Anki export already), `sort`, `order-steps`, `match-pairs`, `predict-reveal`, `hotspot-quiz`, `concept-builder` (drag links on the concept map) | none |

The subject is not a hard switch: `pickExperience` uses the concept, so a biology course about the voice can use the
audio engine, and a music course about acoustics can use `wave-lab`.

---

## 4. Widget catalogue (first 30, by build order)

| Phase | Widget | Spec in one line | Notes |
|---|---|---|---|
| 1 | `labelled-image` | image asset + points `{x,y,label,detail}` + mode (explore, drag labels, hide-and-reveal) | the workhorse for biology, geography, art, engineering |
| 1 | `instrument` | `{ type: piano|guitar|bass|ukulele|violin|drums, highlight: notes or chord, play: sequence }` | click to play, keyboard shortcuts, shows note names |
| 1 | `chord-explorer` | root, quality, voicing; shows staff + keyboard + fretboard, plays it; "change one note" tasks | uses `instrument` |
| 1 | `function-explorer` | expression with parameters and slider ranges; tasks "make it pass through (2,3)" | JSXGraph + SymPy check |
| 1 | `geometry-board` | points, lines, constraints; tasks "what stays the same when you move A?" | JSXGraph |
| 1 | `predict-reveal` | question, options, reveal content (any block) | generic, every subject |
| 1 | `sort`, `order-steps`, `match-pairs` | items and the right answer | generic |
| 2 | `process-stepper` | frames with picture + caption + highlight; play, step, scrub | biology, chemistry, history, CS |
| 2 | `sim-sliders` | variables, formula or tiny model, outputs as gauges and graphs | physics, economics, biology (populations) |
| 2 | `timeline` and `map` | events with dates and places; layers by period | history, geography |
| 2 | `3d-viewer` | model asset (glTF, PDB, SDF), labels, cutaway planes | organs, molecules, machines |
| 2 | `ear-trainer`, `rhythm-grid`, `metronome`, `tuner` | intervals or chords to recognise; beats to tap | music |
| 2 | `pronounce`, `listen-and-pick`, `sentence-builder` | words with audio; target sentence | languages |
| 3 | `layer-explorer`, `zoom-scale`, `compare-slider` | stacked images or scales | biology, art, geography |
| 3 | `molecule-builder`, `equation-balancer`, `periodic-table` | atoms and bonds; equation | chemistry |
| 3 | `algebra-tiles`, `fraction-bars`, `probability-sim`, `matrix-transform` | values and tasks | maths |
| 3 | `step-debugger`, `data-structure-viz` | code + trace | CS |
| 4 | `circuit-builder`, `wave-lab`, `ray-optics`, `supply-demand`, `colour-mixer`, `annotate-text` | | specialised |

Every widget: works with keyboard, has a text alternative, respects Display presets and reduced motion, under
150 KB gzipped (heavy engines lazy loaded once), and reports interaction events.

---

## 5. Course creator

1. **Blueprint** (already chooses the assistant profile): also picks a *subject profile* with preferred widgets and
   media packs. Example: music → instrument, chord-explorer, ear-trainer, score-player; packs: piano, guitar.
2. **Section writing**: for each section, `pickExperience` proposes 1 to 3 kinds for its key concepts. The writer
   model gets only those guides and templates and returns `experience` blocks. Budget: at least one experience per
   section, at most one heavy one per unit (3D, image generation).
3. **Media step** (background job, like section writing): resolves every `media` reference through 2.3, shows
   "finding a picture of the heart…" in the build progress, never blocks the section text.
4. **Checks**: schema validation; answer checks re-computed (SymPy for maths, music theory functions for chords and
   intervals, RDKit for chemistry); a picture must match its label list (labels present, hotspots inside the image);
   failing blocks are repaired once, then fall back to the text version.
5. **Improver** (background): upgrades a static figure to an experience when learners rate a step Shaky or Lost.
6. **Creator chat**: "add a chord player to unit 2", "use real photos instead of drawings", "make the heart 3D".

---

## 6. Tutor

- Quick actions depend on the subject profile: **Let me hear it** (music, languages), **Show me** (labelled picture
  or 3D), **Let me try** (an interactive task now), **Play it slower**, **Quiz me with sound**.
- The tutor can answer with an experience block in the chat (same renderers), for example a chord it is explaining,
  a function with a slider, or the organ it is talking about with the part highlighted.
- The tutor reads interaction events: "you got C major and G major right but mixed up A minor and C major: let us hear
  them side by side".
- In study mode the tutor's experiences open in the tutor panel, never leaving the page.

---

## 7. Fun and motivation (without distraction)

- Challenges inside a section: "find all four chambers", "make the curve hit the target", "name the chord by ear".
- Small streaks per widget, a gentle sound and animation on success (respecting reduced motion and a mute switch).
- "Play mode" at the end of a unit: a 3 to 5 minute mixed game built from the unit's experiences, which doubles as
  spaced review.
- No points that do not mean learning: every reward is tied to a correct prediction, a solved task or recall.

---

## 8. Data, privacy, performance

- Everything stays local; online only for open-licensed media searches when Web lookups are on (only the search
  phrase is sent). Microphone use is opt-in per use and never stored unless the learner saves a recording.
- Media packs are installable from Installs with the download check (size, time, battery).
- Generated images run only when the computer is plugged in or the learner asks; they are cached by prompt.
- Budgets: a unit page loads under 1.5 s on a mid laptop; widgets lazy load when scrolled near; audio samples stream.

---

## 9. Build plan (tasks, in order)

| Id | Task | Files | Done when |
|---|---|---|---|
| X1 | `experience` block type end to end: schema, unit page renderer host, fallbacks, events | backend modules schema, web/src/experiences/host | a hand-written spec renders, is accessible and logs events |
| X2 | Widget registry and `pickExperience` (like tools: widget.json, guide.md, templates) | backend/learnanything/experiences/ | small model picks sensible kinds for 20 sample concepts (test set) |
| X3 | Media library: store, licence allow-list, search API, attribution UI | backend/learnanything/media/, web/src/media/ | heart image found from Wikimedia with attribution; offline cache works |
| X4 | Audio engine + instrument + chord-explorer + ear-trainer + metronome | web/src/experiences/audio, instrument, chord-explorer | guitar and piano chords play with correct notes (music theory tests) |
| X5 | labelled-image + process-stepper + predict-reveal + sort/order/match | web/src/experiences/... | biology and history sample units use them |
| X6 | function-explorer + geometry-board + step-checker (SymPy) | web/src/experiences/..., tools/sympy | maths sample unit with three interactive tasks |
| X7 | Creator integration: subject profiles, section prompts, media step, checks, repair | backend modules, assistants profiles | a new course in music, biology and maths each has an experience in every section |
| X8 | Tutor integration: quick actions per subject, experiences in chat, uses events | backend tutor, web/src/tutor | "Let me hear it" plays the chord being discussed |
| X9 | Packs in Installs: anatomy SVG, instrument samples, periodic table, map tiles | install catalogue | packs install with the download check |
| X10 | Phase 2 and 3 widgets (section 4), Play mode | | per widget tests and a sample unit |
| X11 | Optional local image generation (diffusers) with "illustration" marking | install catalogue, media | only when plugged in or asked |
| X12 | Real-model run on the Mac for three subjects; fix and add regression tests | | owner sign-off |

Tests for every widget: schema round trip, answer checking (music theory, SymPy, RDKit), accessibility (keyboard,
labels), fallback text, event reporting. Owner code style for Python (docs/CODE_STYLE.md); TypeScript keeps types.

## 10. Risks and answers

| Risk | Answer |
|---|---|
| Small models write bad specs | templates per widget, schema validation, one repair, then text fallback; heavier model only for the spec step if available |
| Wrong or misleading pictures (anatomy) | prefer curated packs and reputable sources; label check; "illustration" mark on generated images; learner can report |
| Licence mistakes | allow-list only, attribution stored and shown, no hotlinking |
| Performance on old laptops | lazy load, light widgets first, heavy ones optional, Lightest mode uses static fallbacks |
| Distraction | experiences sit inside the step they teach, no autoplay with sound, study mode keeps them in place |


## 10. Status (22 Nov 19:30)

Built and tested (backend unittest test_experiences + test_media, vitest 406 pass, tsc, vite build, stylecheck 0):
- **Block**: `{type:"experience", experience:{kind, spec, ask}}` in ai/page_schema.py, ai/module_drafts.py (draft field `experience`), modules/page.py (cleaned by `cleanExperience`, unusable specs dropped and logged in vlog), modules/common.py stepText ("Try it: ask"), web lib/module.ts, unit/blocks.tsx (BlockView + blocksText so the tutor sees it). Refine does NOT write experiences yet (refine_schema unchanged).
- **Registry**: backend/learnanything/experiences/registry.py: `kinds` (subjects + use), `cleaners` per kind (strict spec cleaning, safe maths expressions), `pickExperience(subject, concept, level, budget)`, `specShapes`, `experienceRule()`. ai/module_prompts.py sectionMessages adds the rule to teach/toolkit sections (labelled-image is held back until the creator can find a picture).
- **Media library**: backend/learnanything/media/library.py (data/media/index.json, open-licence allow-list: CC0, PD, CC BY, CC BY-SA; NC/ND refused), media/commons.py (Wikimedia Commons search + download, only commons/upload.wikimedia.org fetched), api/media.py `GET /api/media/search?q=&kind=` (Commons only when Web lookups are on; results saved locally) and `GET /api/media/file/{id}` (sandbox CSP, nosniff). CSP img-src is 'self', so pictures are always served locally; labelled-image src must be `/api/media/file/m_...` with a credit.
- **Web**: web/src/experiences/: Experience.tsx (host, lazy widgets, posts engagement event kind `experience` {kind, action, correct?, score?, timeMs}), audio.ts (Web Audio piano voice + click, no downloads), music.ts, expr.ts (safe parser, no eval), MusicWidgets.tsx (Keyboard, Instrument, ChordExplorer, EarTrainer, Metronome), PracticeWidgets.tsx (PredictReveal, SortItems, OrderItems, MatchPairs, ProcessStepper, LabelledImage), FunctionExplorer.tsx (fixed y range over slider extremes), experiences.css, gallery at web/experiences-gallery.html.

Next (in order): X7 media packs in Installs; X8 creator: search the media library for labelled-image and offer it in experienceRule; X9 tutor buttons (Let me hear it -> chord/instrument, Show me -> media search, Let me try -> predict/sort from the step); geometry-board (jsxgraph renderer exists); refine writing experiences; Engagement Centre summary of experience events; real-model run with a music and a biology course.
