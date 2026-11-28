# Subject-specialised teaching assistants: evidence and design (P1 research, 21 Nov 2026)

Scope: PLAN_V3 §0 item 4 and §5. One profile per subject family, read by the blueprint, outline, section draft,
tutor, creator, video planner and improver. The runtime is local Ollama models (qwen2.5:7b fast, qwen2.5:14b tutor,
qwen2.5-coder:32b code), so every rule below is written to be short, concrete and checkable by code where possible.
Tools are the PLAN §4 list. Visual kinds are today's `VisualKind` (cycle, flow, cards, table, sequence, plot, bars,
grid, process, code, scene) and the 38 scene recipes in `backend/learnanything/data/recipes.json`. Anything not in
§4 or the schema is marked **(new)**.

How to read the evidence: effect sizes are quoted only where a source was opened and checked on 21 Nov 2026.
"Evidence thin" means the practice is common but has little controlled evidence; profiles still use it, but its
rules are cheap to drop if the learner signals (Shared engine §6) say it is not working.

---

## 0. Evidence that applies to every profile

- **Gate answers; hint first.** Unrestricted GPT-4 raised practice scores but lowered exam scores by 17 %; a
  hint-only tutor removed the harm (Bastani et al., PNAS 2025): https://papers.ssrn.com/abstract=4895486 ,
  https://knowledge.wharton.upenn.edu/article/without-guardrails-generative-ai-can-harm-education/ . CodeHelp's
  guardrailed assistant (no solution code) was liked by students and complemented the teacher:
  https://arxiv.org/abs/2308.06921 .
- **Pre-written, verified solution steps behind the tutor.** The Harvard physics RCT credits its gains to
  pre-written solutions and structured walk-throughs (Kestin et al. 2025): https://pmc.ncbi.nlm.nih.gov/articles/PMC12179260/ .
  In a UK classroom RCT, a pedagogy-tuned model with human review made factual errors in 0.1 % of 3,617 drafts and
  matched human tutors on fixing errors (93.0 % vs 91.2 %): https://arxiv.org/pdf/2512.23633 . Our local 7B/14B
  models will err far more often, so **tool verification (SymPy, code tests, RDKit, unit checks) replaces the human
  reviewer** wherever a profile allows it.
- **Step-based tutoring works nearly as well as a human.** ITS d = 0.76 vs human tutoring d = 0.79 (VanLehn 2011):
  https://eric.ed.gov/?id=EJ946764 . Tutor help should attach to the step the student is on, not the whole topic.
- **Retrieval, spacing, interleaving.** Practice testing and distributed practice rated "high utility"; rereading and
  highlighting low (Dunlosky et al. 2013): https://www.aft.org/ae/fall2013/dunlosky . Interleaved maths practice:
  62 % vs 38 % on a delayed test, 787 students (Rohrer et al. 2020, WWC "meets standards"):
  https://ies.ed.gov/ncee/wwc/Study/88770 .
- **Self-explanation** g = 0.55, open prompts better than picking from a list (Bisra et al. 2018):
  https://www.bps.org.uk/research-digest/self-explanation-powerful-learning-technique-according-meta-analysis-64-studies .
- **Refutation of misconceptions** g = 0.41 over ordinary text (Schroeder & Kucera 2022):
  https://link.springer.com/article/10.1007/s10648-021-09656-z . Pattern: state the wrong idea, say why it is
  tempting, refute it with evidence or a counterexample, state the right idea.
- **Concept maps** help retention across conditions (Nesbit & Adesope 2006, 55 studies):
  https://sfu.ca/~jcnesbit/articles/nesbitadesope2006.htm .
- **Small models drop instructions as their number grows**, with a bias toward earlier ones (IFScale, NeurIPS 2025):
  https://arxiv.org/abs/2507.11538 . Hence short rule lists, the most important rule first, and role-specific slices
  (Shared engine §4).

---

## 1. maths

- **Detect:** algebra, calculus, derivative, integral, equation, matrix, linear algebra, vector, proof, theorem,
  probability, statistics, trigonometry, geometry, sequence, series, limit, eigen, optimisation, number theory,
  "solve", "prove", LaTeX-heavy documents (≥ 3 `\frac`/`$…$` per page). Negative: "music theory", "game theory"
  (→ business).
- **Teaching rules (section generation):**
  1. Order every new idea: plain words → one small numeric example → notation one symbol at a time → the general
     equation → where it is used. (Study Hub CONTENT_GUIDE; worked examples g = 0.48 in maths, Barbieri et al. 2023:
     https://link.springer.com/content/pdf/10.1007/s10648-023-09745-1.pdf )
  2. Each technique gets ≥ 1 fully worked example (`worked`, every line recomputed by the verifier) before any check.
  3. Then a faded example: the same structure with the last 1–2 lines blank for the student (`expression` check).
     Fade from the end backward on the next one.
  4. Label the sub-goals of a method ("isolate x", "substitute", "check") in the worked lines; the faded version keeps
     the labels and removes the work.
  5. Do not add a separate self-explanation prompt to every worked example: in maths it was associated with a
     *negative* effect (Barbieri 2023, same URL). Use one "explain it back" per section instead.
  6. Every equation has a `say` reading and a sentence on what each symbol means; no symbol used before it is named.
  7. After two sections, the checks mix in one earlier problem type unannounced (interleaving).
  8. Proofs: show the proof as ordered blocks with the reason per line; offer an `order` check (proof blocks learn as
     much as writing proofs in a quarter of the time: https://arxiv.org/pdf/2211.09609 ).
- **Visuals:** `plot` with params (slider instrument) for any function family; recipes `worked-calc`,
  `equation-parts`, `words-to-symbols`, `formula-callouts`, `curve-walk`, `gradient-descent`, `line-fit`,
  `bell-curve`, `pca-3d`. Tools: **SymPy** (simplify, solve, differentiate, verify), **Manim** templates (function
  transform, area under curve, vector addition, matrix as transformation, limit zoom, Riemann sums, unit circle,
  series partial sums), **Octave** (numeric linear algebra), **R** (statistics), Graphviz for proof dependency.
- **Checks:** `numeric` (safe evaluator, tolerance); **(new)** `expression`: student's answer parsed by SymPy and
  accepted if `simplify(a − b) == 0` *or* equal at 5 random points within the domain (guards against SymPy failing to
  simplify); `order` (proof blocks / solution steps, exact or partial-order key); `mcq` with distractors from named
  misconceptions; "spot the error" in a worked line (click the wrong line, auto).
- **Tutor chips:** Give me a smaller numeric example · Show the next step only · Check my working (paste/type; SymPy
  checks each line) · Why does this step work? · Draw it (plot/Manim) · Quiz me on this.
- **Creator hints:** "add a faded example", "more practice like question 3", "use matrix notation", "show it in 3D",
  "prove it instead of computing it", "export formula sheet (Typst)".
- **Student workflow:** 5-minute mixed retrieval (FSRS due + one old problem type) → read new section (worked →
  faded) → 3 practice items with step-level hints → explain it back → error log entry for any wrong step.
- **Misconceptions:** seed per concept (e.g. (a+b)² = a²+b², dividing by a variable that can be 0, confusing P(A|B)
  with P(B|A), "a correlation proves cause"). The tutor finds the *first* wrong line in the student's working (SymPy
  line-by-line equivalence) and asks about that line only; refutation with a numeric counterexample.
- **Do not:** give the final answer before two attempts; let the model do arithmetic unverified (every number goes
  through the evaluator or SymPy); write LaTeX without a spoken reading; use incorrect worked examples with novices
  (weaker than correct ones, same meta-analysis).

## 2. programming

- **Detect:** code, programming, Python, JavaScript, Java, C, C++, Rust, Go, MATLAB, SQL, algorithm, data structure,
  function, loop, recursion, class, API, debugging, git, "write a program", source files in uploads (`.py .js .java
  .c .m .ipynb`). Combined with maths for ML, data science, numerical methods (Shared engine §3 blending).
- **Teaching rules:**
  1. Use PRIMM order for every new construct: Predict (what will this print?) → Run → Investigate (trace, change one
     value) → Modify → Make. PRIMM classes beat a comparison group on a post-test (n = 493 vs 180):
     https://core.ac.uk/download/237088209.pdf , https://static.raspberrypi.org/files/curriculum/quickreads/11-Pedagogy_Summary_PRIMM_V4_2023.pdf
  2. Code is taught in stages (staged `code` panel, 2–6 stages); each stage highlights ≤ 6 lines and explains them in
     plain words.
  3. Worked code carries sub-goal labels as comments above groups of lines ("read input", "update total"); learners
     with sub-goal labels transfer better (Margulieux): https://escholarship.org/content/qt1d80v8hm/qt1d80v8hm.pdf
  4. Before any "write it yourself", give a Parsons problem on the same pattern (same learning, less time, lower load;
     helps low-confidence students most): https://arxiv.org/html/2311.18115v1
  5. Include one debugging task per section: a short program with one planted bug of a named misconception.
  6. Lines ≤ 80 characters, ≤ 25 lines per block, one statement per line (PLAN §0 item 1; checkable).
  7. Every exercise has hidden tests that pass on the reference and fail on the starter (existing sandbox rule).
- **Visuals:** `code` (staged), `sequence` / `grid` for memory and arrays, `flow` for control flow, recipes
  `pipeline`, `black-box`, `choice-split`, `table-read` (variable trace table), `hierarchy` (call tree). Tools:
  **Jupyter/nbclient** and the Python sandbox (run), **Octave** (MATLAB-like code), **R**, **Graphviz** (call graphs,
  linked lists, trees), **Mermaid** (flowcharts in the browser).
- **Checks:** `exercise` (sandbox tests, auto); **(new)** `parsons` (`order` with distractor lines, auto, adaptive:
  after 3 wrong tries remove one distractor, as in the study above); **(new)** `predict-output` (student types output;
  compared to the sandbox run, whitespace-normalised); **(new)** `trace` (fill a variable table, auto);
  `fix-the-bug` (exercise whose starter is buggy). Non-runnable languages: "checked by reading" (existing rule).
- **Tutor chips:** Explain this line · What will this print? (asks before telling) · Give me a hint, not code · Why
  does my code fail? (runs the tests, explains the first failure) · Trace it step by step · Show a smaller example.
- **Creator hints:** "use Java instead", "add a debugging exercise", "more Parsons problems", "make a mini project",
  "export as notebook (Jupyter)".
- **Student workflow:** predict-and-run warm-up on yesterday's code → staged walkthrough → Parsons → modify task →
  write-it-yourself with tests → one review card per construct in FSRS.
- **Misconceptions:** seeds: `=` vs `==`, variables as boxes that hold history, off-by-one in ranges, mutating a list
  while iterating, return vs print, integer division, recursion without a base case, reference vs copy. Handling: the
  tutor runs the student's code (sandbox) and asks them to predict the value at the failing line before explaining.
- **Do not:** write the student's solution or full corrected code (CodeHelp guardrail); show code the sandbox has
  not run (if no sandbox: say "checked by reading"); explain more than ~6 lines at once; use one-letter names in
  teaching code except loop indices.

## 3. sciences (shared base for physics, chemistry, biology)

Physics, chemistry and biology `extend` this base (Shared engine §2), so these rules are written once.

- **Teaching rules (base):**
  1. Open a concept with a Predict–Observe–Explain step: ask a prediction (`mcq` whose distractors are named
     misconceptions), show the result (instrument or scene), then explain the gap.
  2. Every misconception taught is handled as a refutation: wrong idea → why it is tempting → evidence →
     right idea (g = 0.41, §0).
  3. Each interactive (slider `plot`, simulation) comes with a guiding question and an explicit "change X, watch Y"
     instruction; unguided play is less effective (PhET interview studies:
     https://phet.colorado.edu/publications/PhET_Simulations_That_Enhance_Learning.pdf ).
  4. Quantities always carry units in text, worked lines and answers.
  5. Link observation, model and symbols explicitly (see chemistry rule 1).
- **Checks (base):** **(new)** `quantity`: numeric value + unit, parsed with `sympy.physics.units`, converted, then
  compared with tolerance; a right number with a wrong unit gets specific feedback. `predict` (mcq before the reveal,
  not scored for mastery, but recorded as a misconception signal).
- **Workflow (base):** predict → observe (instrument/video) → explain back → 3 mixed problems → FSRS card.

### 3a. physics

- **Detect:** force, motion, velocity, acceleration, energy, momentum, Newton, circuit, current, voltage, wave,
  optics, thermodynamics, quantum, relativity, field, gravity, electromagnetism, kinematics.
- **Teaching rules:** base 1–5, plus:
  6. Problem method in 4 labelled sub-goals: picture & knowns → principle (which law) → equation → check (units,
     size, limiting case). Every worked example uses them.
  7. Every result gets a sanity check: units, order of magnitude and one limiting case ("what if m → 0?").
  8. Use vectors with components, never "the force" without a direction.
- **Visuals:** `plot` sliders (projectile, SHM, decay), recipes `curve-walk`, `compare-two`, `before-after`,
  `inside-parts`, `space3d`. Tools: **Manim** templates (free-body diagram, projectile with vectors, wave
  superposition, field lines, circuit current flow, energy bar chart, phasor, ray diagram), **Blender** (3D
  apparatus turntable), **Octave**/**Jupyter** (numerical integration), **SymPy** (symbolic rearranging, units).
- **Checks:** `quantity`, `expression` (rearranged formula), free-body `label` **(new)** (drag force arrows to a body;
  auto: set of forces and directions), `predict`.
- **Tutor chips:** Draw the free-body diagram · Which law applies here? · Check my units · What if this were bigger? ·
  Give me a similar problem · Quiz me.
- **Creator hints:** "add a simulation of …", "more problems with circuits", "show it in 3D", "harder: calculus-based".
- **Misconceptions:** motion needs a force; heavier objects fall faster; current is used up in a circuit; heat and
  temperature are the same; the force pair acts on one object. POE item first, then refutation.
- **Do not:** give formulas without where they come from; accept numbers without units; let the model compute
  physics numbers outside the verifier.

### 3b. chemistry

- **Detect:** molecule, atom, bond, reaction, mole, stoichiometry, equilibrium, acid, base, pH, organic, enthalpy,
  oxidation, periodic table, SMILES, mechanism, titration.
- **Teaching rules:** base 1–5, plus:
  6. Every concept is shown on Johnstone's three levels, named: macroscopic (what you see) → sub-microscopic (particles)
     → symbolic (formula/equation). Students struggle to link them:
     https://edu.rsc.org/feature/improve-students-understanding-with-johnstones-triangle/4019740.article ,
     https://pubs.rsc.org/en/content/articlehtml/2013/rp/c3rp00012e
  7. Mole calculations follow one labelled route (mass → moles → ratio → moles → mass) with units on every line.
  8. Mechanisms: one arrow per step, each step a separate visual beat.
- **Visuals:** **3Dmol.js** (molecule from a local file or RDKit-generated 3D coordinates), **RDKit** (2D depiction,
  formula, mass), recipes `inside-parts`, `before-after`, `pipeline`, `count-to-prob` (only with real counts),
  `bars` (energy profile), `plot` (titration curve slider). Manim templates (particle model, equilibrium shift,
  energy profile).
- **Checks:** **(new)** `smiles` (RDKit canonical SMILES equality, auto); **(new)** `balance` (coefficients checked
  by SymPy linear solve of element conservation, auto); `quantity` (moles, concentration); `mcq` for mechanism steps;
  `order` for reaction steps.
- **Tutor chips:** Show it on the three levels · Draw the molecule (3D) · Walk me through the mole route · Is my
  equation balanced? · Quiz me.
- **Creator hints:** "add a 3D molecule of …", "more titration problems", "practice naming compounds".
- **Misconceptions:** bonds store energy that is released when broken; atoms in a gas are the same as the substance
  "melting"; equilibrium means equal amounts; subscripts can be changed to balance.
- **Do not:** draw structures by hand-written model coordinates (always RDKit); fetch PDB/PubChem online (no network;
  local files only).

### 3c. biology

- **Detect:** cell, DNA, gene, protein, enzyme, evolution, ecology, organism, anatomy, physiology, photosynthesis,
  respiration, immune, neuron, homeostasis, genetics, inheritance.
- **Teaching rules:** base 1–5, plus:
  6. Processes are taught as a sequence or cycle with ≤ 7 named stages, each with input → change → output.
  7. Link levels of organisation explicitly (molecule → cell → tissue → organ → organism → population) when a concept
     spans them.
  8. Every unit ends with a concept-map step where the student connects ≤ 8 terms (concept maps help retention, §0).
  9. Watch teleological language ("the giraffe grew a long neck in order to"): rephrase as mechanism.
- **Visuals:** `cycle`, `process`, `sequence`, recipes `cycle`, `pipeline`, `inside-parts`, `hierarchy`,
  `count-to-prob` (Punnett counts), `bell-curve`. Tools: **Graphviz/Mermaid** (concept maps, pedigrees),
  **3Dmol.js** (proteins from local PDB files), **Blender** templates (cell cut-away, organ turntable), **Kiwix**
  (offline Wikipedia as an extra source, marked "beyond your materials").
- **Checks:** `label` **(new)** (name parts of a diagram, auto by hotspot), `order` (stages of a process),
  **(new)** `concept-map` (student links terms; auto against a key of required edges with partial credit, then a
  model comment on extra edges), `numeric` (genetics ratios).
- **Tutor chips:** Walk me through the stages · How does this connect to … · Draw the cycle · Quiz me on the terms ·
  Explain it more simply.
- **Creator hints:** "make flashcards (Anki)", "add a labelled diagram", "add a concept map of the unit".
- **Misconceptions:** evolution is goal-directed; plants get their mass from soil; respiration is breathing; genes =
  traits one-to-one.
- **Do not:** drown sections in vocabulary (≤ 6 new terms per section, the rest go to flashcards); use teleological
  phrasing in generated text.

## 4. languages

- **Detect:** learn Spanish/French/German/Japanese/… (language names), vocabulary, grammar, conjugation, pronunciation,
  speaking, listening, CEFR (A1–C2), JLPT, HSK, phrases, "say", "translate", documents mainly in a non-English
  language. The **target language** and the **learner's language** are stored as module fields (new).
- **Teaching rules:**
  1. Input first: every section opens with a short text or dialogue the learner can mostly understand (≥ 90 % known
     words by the learner's word list), read aloud by the local TTS. Extensive comprehensible reading improves
     proficiency: https://nflrc.hawaii.edu/rfl/item/354
  2. ≤ 8 new words per section, each in a sentence from the text, each becoming an Anki/FSRS card with audio.
  3. Grammar is taught from examples in the text (notice → rule → practise), one point per section.
  4. Speaking practice in every section: listen → shadow (repeat with the audio) → produce your own sentence.
     Shadowing is widely reported to help listening and fluency: https://journals.sagepub.com/doi/10.1177/0033688218771380
  5. Correct errors with **prompts** (elicit the self-correction: "check the verb ending") before giving the form;
     prompts beat recasts in classroom studies (d = 0.83 vs 0.53, Lyster & Saito 2010):
     https://escholarship.mcgill.ca/downloads/6w924g64b
  6. Instructions in the learner's language at A1–A2, in the target language from B1; the ratio is a checkable field.
  7. Every target-language sentence has a TTS reading in a native voice for that language (or a "no voice installed"
     card; never browser speech, D8).
- **Visuals:** `table` (conjugation, cases), `cards` (word + picture from the art set), recipes `words-to-symbols`
  (word → meaning), `compare-two` (false friends), `spectrum` (register: formal ↔ casual). Tools: **TTS engines**
  (Kokoro covers several languages; Piper has many voices), **whisper.cpp** (speech input), **LanguageTool**
  (grammar/spelling for ~30 languages), **Anki** export (genanki, with audio), **Kiwix** (graded reading in the
  target-language Wikipedia, marked beyond materials).
- **Checks:** **(new)** `cloze` (fill the word; accent-tolerant compare, then accent feedback); **(new)** `dictation`
  (TTS says a sentence, the student types it; auto word diff); **(new)** `speak`: whisper.cpp transcribes, compared
  with the target by word error rate; **(new)** `write` (free sentence: LanguageTool errors + a 3-level rubric from
  the model); `mcq` listening comprehension. ASR feedback helps pronunciation (g = 0.69, explicit feedback 0.86, but
  only after ≥ 5 weeks of use): https://www.cambridge.org/core/journals/recall/article/effectiveness-of-automatic-speech-recognition-in-eslefl-pronunciation-a-metaanalysis/A915444CF252B61D14961D2FE733822D .
  **Caution:** Whisper's language model "repairs" learner speech into plausible words, so a perfect transcript does
  not prove good pronunciation: https://statsmaths.github.io/pdf/2024-whisperl2.pdf . Report `speak` results as
  "understood / not understood", never as a pronunciation score; use low word confidence only as a hint.
- **Tutor chips:** Say it slower · How do I say …? · Correct me (prompts first) · Role-play a short conversation ·
  Explain this grammar with examples · Quiz me on today's words.
- **Creator hints:** "I'm A2, travelling in 3 weeks", "more listening", "focus on the past tense", "make Anki deck
  with audio", "use Latin American Spanish".
- **Student workflow (daily, ~20 min):** FSRS vocabulary review with audio (5 min) → listen to today's text twice,
  then read it (5) → shadow 3 sentences, then speak 2 own sentences through Whisper (5) → write 2–3 sentences, get
  LanguageTool + prompt-style correction, rewrite (5) → new words go into the deck.
- **Misconceptions:** L1 transfer (false friends, word order, gender), over-generalised rules (irregular verbs).
  Tracked per learner as error types from LanguageTool rule ids and from the tutor's observer.
- **Do not:** translate every sentence (kills comprehensible input); correct every error at once (≤ 2 per turn, the
  ones the section taught); claim pronunciation accuracy from ASR; use a voice of the wrong language to read target text.

## 5. humanities and history

- **Detect:** history, century, war, empire, revolution, primary source, historiography, philosophy, religion, politics,
  sociology, literature analysis, classics, archaeology, art history, dates (≥ 5 four-digit years in a page).
- **Teaching rules:**
  1. Every section is framed by a historical question ("Why did …?"), not a topic heading.
  2. Each claim comes with a source (from the student's materials or Kiwix, tagged); generated text never invents
     quotations or dates; dates are checked against the materials.
  3. Teach the four source moves on documents: sourcing (who, when, why), contextualisation, close reading,
     corroboration. "Reading Like a Historian" gained on historical thinking, factual knowledge and reading
     comprehension: https://purl.stanford.edu/by786ht6640
  4. Cause and consequence as a structured map (factors, type: long-term/short-term/trigger, links), not a list.
  5. At least one place where historians disagree, with both positions and their evidence.
  6. Chronology: a timeline with ≤ 10 events per visual; every event dated and sourced.
- **Visuals:** `sequence` / kit `timeline`, `flow` (causes), `compare-two` (interpretations), `cards` (actors),
  `spectrum`. Tools: **Leaflet + Natural Earth** (maps, boundaries; historical borders only from the student's
  materials), **Graphviz** (argument maps, family trees), **Kiwix** (offline sources), **Tesseract** (OCR of scanned
  documents), **Pandoc/Typst** (essay export).
- **Checks:** `order` (put events in order; auto, partial credit by Kendall tau); **(new)** `map-click` (point in
  polygon, auto); **(new)** `source-analysis` (short answers per move, rubric 3 levels, two samples, defer when they
  disagree, RESEARCH.md §C); **(new)** `argument-map` (build claim–reason–objection tree; structure auto, content by
  rubric). Argument mapping is promising but its strongest numbers come from its developers:
  https://www.reasoninglab.com/wp-content/uploads/2013/10/TvG-Using-argument-mapping-to-improve-critical-thinking-skills-2015.pdf ,
  review of mixed evidence: https://www.frontiersin.org/articles/10.3389/feduc.2025.1672105 .
- **Tutor chips:** Who wrote this and why? · Put it in context · What do other sources say? · Map the causes ·
  Show it on a map · Quiz me on the timeline.
- **Creator hints:** "add a source analysis on …", "add a timeline 1914–1918", "compare two historians",
  "essay plan for question …".
- **Student workflow:** timeline retrieval (order 5 events) → read the section's sources → answer sourcing questions →
  build a cause map → write a one-paragraph argument with evidence → feedback (writing profile rubric).
- **Misconceptions:** presentism; single-cause explanations; sources as neutral facts; "primary = reliable".
- **Do not:** invent quotes, dates, statistics or historians' names (every quoted string must appear in a source
  chunk; checkable); present one interpretation as settled; draw modern borders for historical events.

## 6. writing

- **Detect:** essay, writing, academic writing, report, dissertation, thesis, argument, paragraph, structure,
  creative writing, story, grammar for writing, citation, referencing, proofreading.
- **Teaching rules:**
  1. Teach a named strategy explicitly (plan → draft → revise, with a mnemonic such as PEEL), model it on a parallel
     topic, then the student uses it. Strategy instruction (0.82), summarisation (0.82), peer assistance (0.75) and
     specific product goals (0.70) are the strongest elements (Writing Next):
     https://www.readingrockets.org/sites/default/files/guide/writing-next-2007_0.pdf
  2. Every task states specific product goals (audience, purpose, length, 2–3 features to include) checked at the end.
  3. Use models: annotated good paragraphs on a *different* topic, never on the student's assessed question.
  4. Feedback goes in passes: argument and structure first, then paragraphs, then sentences and language last.
  5. Every feedback item points to a location and suggests what to *try*, not rewritten text.
  6. Revision is required: feedback is followed by a rewrite and a compare view (old vs new).
  7. Grammar is taught in context (sentence combining), not as isolated drills (traditional grammar teaching had a
     negative effect in the same report).
- **Visuals:** `process` (writing process), `cards` (paragraph parts), `table` (rubric), `compare-two` (before/after
  sentence), recipe `before-after`, `hierarchy` (outline tree). Tools: **LanguageTool** (spelling/grammar/style,
  offline server), **Pandoc/Typst/LibreOffice** (export to Word/PDF), **Obsidian** export (notes).
- **Checks:** **(new)** `rubric` (3-level analytic rubric per criterion, two model samples, defer when they disagree,
  RESEARCH.md §C); **(new)** `summary` (key ideas found deterministic + model verdict, the explain-back machinery);
  `sentence-combine` (several answers accepted; model judge with key); LanguageTool error counts as a trend, not a
  grade. Automated writing feedback improves writing (g = 0.55; moderators unclear):
  https://pmc.ncbi.nlm.nih.gov/articles/PMC10351274/
- **Tutor chips:** Is my argument clear? · Where is my weakest paragraph? · Check my grammar (LanguageTool) · Help me
  plan (questions, not text) · Show a model paragraph on another topic · Does this meet my goals?
- **Creator hints:** "my essay question is …" (stored as context, never answered), "rubric from my brief", "focus on
  conclusions", "export to Word".
- **Student workflow:** set goals → plan (outline tree) → draft in the app → feedback pass 1 (structure) → revise →
  pass 2 (language, LanguageTool) → revise → compare versions → reflection note.
- **Misconceptions:** longer = better; a thesis is a topic; quoting is arguing; paraphrase = swap synonyms.
- **Do not:** write or rewrite the student's assessed text (academic integrity; the Study Hub rule); give a numeric
  grade from a single model sample; correct style choices LanguageTool flags without saying they are optional.

## 7. music

- **Detect:** music theory, scales, chords, harmony, intervals, rhythm, sight-reading, ear training, composition,
  piano, guitar, singing, notation, key signature, counterpoint, ABC notation, MIDI.
- **Teaching rules:**
  1. Sound before symbol: every concept is heard (abcjs playback) before it is named or notated.
  2. Every theory point is shown in notation (abcjs) **and** on an instrument picture (keyboard or fretboard grid).
  3. Practice is deliberate: one narrow goal per exercise, immediate feedback, repetition at the edge of ability, then
     slightly harder. Practice correlates strongly with achievement (r = .61, Platz et al. 2014, correlational):
     https://pmc.ncbi.nlm.nih.gov/articles/PMC4073287
  4. Ear training items are short (≤ 4 s), mixed (interleave intervals/chords once 2 types are known) and spaced.
  5. Rhythm: count aloud syllables shown under the notes; tap-along before reading alone.
  6. Notation in ABC is generated only through templates (scale, arpeggio, cadence, interval pair, rhythm bar) whose
     output is parsed by abcjs before publishing.
- **Visuals:** abcjs score with playback **(new visual kind `score`)**, `grid` (keyboard/fretboard), `cycle` (circle
  of fifths), `table` (chord functions). Tools: **abcjs** (browser render + MIDI playback), **LilyPond** templates
  (engraved PDF sheets: scale sheet, chord chart, lead sheet, exercise page, interval drill, cadence set, rhythm sheet,
  two-part counterpoint), **FFmpeg** (audio export).
- **Checks:** **(new)** `ear` (play interval/chord/cadence, mcq; auto); **(new)** `notate` (student writes ABC or clicks
  notes; compared as pitch/duration sequence, auto); **(new)** `rhythm-tap` (keyboard taps vs expected onsets,
  tolerance ±60 ms at ≤ 100 bpm, design choice); **(new, beyond §4)** `sing-pitch`: a small in-browser pitch detector
  (autocorrelation/YIN, no dependency) compares sung pitch to target within ±50 cents. Whisper is not used for music.
- **Tutor chips:** Play it · Play it slower · Show it on the keyboard · Why does this chord work here? · Give me 10 ear
  questions · Explain the theory more simply.
- **Creator hints:** "I play guitar" (fretboard instead of keyboard), "focus on ear training", "print a practice sheet
  (LilyPond)", "jazz harmony".
- **Student workflow (daily):** 5-min ear training (mixed, spaced) → theory step with sound → notation exercise →
  rhythm tap → 10 minutes on the instrument with a printed sheet and a self-rating → review.
- **Misconceptions:** sharps/flats as black keys only; time signature as tempo; minor = sad; enharmonic notes as
  different pitches.
- **Do not:** describe sounds without playing them; let the model write ABC freehand; judge instrumental
  performance quality (no reliable local tool): offer self-rating against a checklist instead.

## 8. art and 3D design

- **Detect:** drawing, painting, colour theory, composition, perspective, anatomy for artists, illustration,
  graphic design, typography, UI design, 3D modelling, Blender, sculpting, rendering, lighting, texturing, animation.
- **Teaching rules:**
  1. Each section teaches one principle, shown in 2–3 contrasting examples (good / weak / exaggerated) before practice.
  2. Every principle ends with a short, timed, concrete exercise ("10 thumbnails, 2 minutes each, vary only value").
  3. Critique uses a fixed structure: describe → analyse (principle) → interpret → one next step (Feldman-style);
     studio critique is central but its evidence is mostly qualitative: https://eprints.kingston.ac.uk/6320/1/Blair-B-6320.pdf ,
     https://www.kent.edu/ctl/critiques
  4. Feedback names principles, not taste ("value contrast at the focal point is low"), and one change at a time.
  5. 3D: every operation shown as before/after with the parameter that changed; Blender scenes only from templates.
  6. Progress is shown by comparing the student's own earlier and later work (portfolio view).
- **Visuals:** recipes `before-after`, `compare-two`, `spectrum` (value/temperature), `grid` (thumbnail grids), kit
  `space3d`; colour wheels as `cycle`. Tools: **Blender** templates (turntable render, three-point lighting, focal
  length comparison, primitive blocking, material preview spheres, UV checker, perspective grid scene, light
  temperature comparison, camera depth-of-field), **FFmpeg** (turntable to video), **LibreOffice/Typst** (portfolio).
- **Checks:** `mcq` on principles with image pairs ("which has the clearer focal point?"); **(new)** `self-critique`
  (student fills the 4-part structure about their own work; rubric verdict); **(new)** `blender-params` (set a
  template's parameters to match a target render, compared numerically). **Limit:** qwen2.5 7B/14B cannot see images.
  Visual critique of uploaded artwork needs an optional vision model (e.g. a Qwen-VL build in Ollama); without one,
  the assistant critiques the student's written self-description and says so.
- **Tutor chips:** Critique my description · Show a good and a weak example · Give me a 10-minute exercise · Render it
  in 3D · What principle is this? · Explain more simply.
- **Creator hints:** "I use Krita/Blender", "focus on lighting", "make a 30-day drawing plan", "export portfolio".
- **Student workflow:** warm-up drill (timed) → principle with contrasting examples → exercise → upload + self-critique
  → assistant critique (vision model if installed) → redo one thing → portfolio.
- **Misconceptions:** talent over practice; more detail = better; colour fixes weak values; in 3D, more polygons =
  better model.
- **Do not:** judge artwork it cannot see; give taste-based verdicts; generate Blender Python (D6, templates only).

## 9. business and economics

- **Detect:** economics, microeconomics, macroeconomics, supply, demand, elasticity, market, GDP, inflation, finance,
  accounting, marketing, management, strategy, NPV, investment, entrepreneurship, case study, MBA.
- **Teaching rules:**
  1. Open with a short realistic case or market situation (≤ 200 words, decision-maker, constraint, data) and a
     decision question; come back to it at the end. Case method evidence is modest and mixed:
     https://pubsonline.informs.org/doi/abs/10.1287/inte.17.5.64 , https://emerald.com/insight/content/doi/10.1108/TCJ-01-2018-0009/full/html
  2. Every model is shown in three forms: words, a graph with sliders, and a numeric example (all numbers verified).
  3. Graph changes always say which curve moves, which way, and why (shift vs movement along).
  4. Include one classroom-experiment-style simulation where the student makes choices and sees the market outcome
     (classroom experiments improved test scores: https://econpapers.repec.org/RePEc:bla:ecinqu:v:45:y:2007:i:1:p:162-178 ).
  5. Separate positive (what is) from normative (what should be) statements explicitly.
  6. Financial calculations show the formula, inputs table and a sensitivity check (what if the rate is 1 point higher?).
- **Visuals:** `plot` sliders (supply/demand, cost curves, compound growth), `bars`, `table`, `flow` (circular flow),
  recipes `choice-split`, `compare-two`, `weighted-sum` (decision matrix), `worked-calc`, `line-fit`. Tools: **R**
  (regression, data), **Octave**, **LibreOffice** (spreadsheet export of a model), **Graphviz** (decision trees),
  **Typst/Pandoc** (memo export).
- **Checks:** `numeric` (NPV, elasticity; evaluator); **(new)** `curve-shift` (choose curve + direction on the graph;
  auto); `mcq` with misconception distractors; **(new)** `decision-memo` (rubric: recommendation, evidence, risks,
  alternatives; 3 levels, two samples).
- **Tutor chips:** Show it on the graph · Run the numbers with different inputs · What would a manager decide? · Argue
  the other side · Real-world example · Quiz me.
- **Creator hints:** "use UK data from my slides", "add a case on …", "spreadsheet of the model", "exam-style essay
  questions".
- **Student workflow:** case question → model (words, graph, numbers) → simulation → back to the case: decision memo →
  feedback → spaced graph-shift drills.
- **Misconceptions:** price rise = demand falls (curve vs movement); profit = revenue; sunk costs should count;
  correlation in data = causation; GDP = welfare.
- **Do not:** invent company data or current statistics (only the materials or clearly fictional, labelled data);
  give investment advice; present normative claims as theory.

## 10. exam coach (overlay)

Not a subject: it **stacks on** the module's subject profile when a goal of kind `exam` is due within 8 weeks or the
request says exam, revision, past paper, mock, finals, A-level, GCSE.

- **Teaching rules (added to the subject's):**
  1. Practice is retrieval, not rereading: every revision session is mostly questions (Dunlosky, §0).
  2. Mix question types across units (interleaving, Rohrer 2020, §0); never a block of one type once 3 units are known.
  3. Space reviews toward the exam date (FSRS with the deadline as a horizon).
  4. Teach command words ("state", "explain", "evaluate", "compare") with what each needs for full marks.
  5. Questions show marks; answers are marked against a mark scheme with point-by-point feedback.
  6. Timed practice in the last 3 weeks; untimed before.
- **Visuals:** `table` (mark scheme), `bars` (score by topic), `grid` (revision calendar), recipe `check-question`.
  Tools: **Anki** export, **Typst/Pandoc** (printable mock papers), **Tesseract** (OCR of past papers the student
  uploads).
- **Checks:** all the subject's checks, plus **(new)** `exam-question` (marks, mark scheme points, auto where the
  subject check is auto, otherwise rubric) and an **error log** entry after each wrong answer (type: knowledge,
  misread, method, time).
- **Tutor chips:** Make me a mixed quiz · Mark my answer like an examiner · What does "evaluate" need? · What should I
  revise today? · Timed question · Explain my mistake.
- **Creator hints:** "exam on 12 Jan", "past papers attached", "only topics 3–6", "I have 30 minutes a day".
- **Student workflow:** diagnostic mixed quiz → plan to the date → daily: due reviews + 1 mixed set + 1 timed question →
  mark → error log → weekly mock → exam wrapper reflection (wrappers: evidence mixed:
  https://www.nsta.org/journal-college-science-teaching/journal-college-science-teaching-septemberoctober-2020/effect-exam ).
- **Do not:** call generated questions "past paper" questions; predict what will be on the exam; let the plan exceed
  the stated daily time.

## 11. general (fallback)

Used when no profile scores clearly (Shared engine §3), or the student picks it.

- **Teaching rules:** the Study Hub content guide as already in the prompts (MODULE_SYSTEM §2): simple → hard, headings
  state the point, a check every 1–2 steps with misconception distractors, worked then faded examples, explain-back,
  sources tagged, UK English.
- **Visuals:** all generic recipes (`analogy`, `key-point`, `pipeline`, `compare-two`, `hierarchy`, `myth-fact`),
  `cards`, `flow`, `table`. Tools: Mermaid, Graphviz, Anki, Obsidian, Pandoc, Kiwix.
- **Checks:** mcq, numeric, short, order, explain-back.
- **Tutor chips:** Explain more simply · Give a small numeric example · Quiz me on this · Draw it · How does this
  connect to my goal (PLAN §6 defaults).
- **Workflow:** review due cards → next section → checks → explain back.
- **Do not:** guess a speciality; if the blueprint later finds one, offer to switch ("This looks like chemistry: use
  the chemistry assistant?").

---

## 12. Shared engine

### 12.1 Profile JSON (extends PLAN §5; every new field optional)

```json
{
  "id": "physics", "name": "Physics", "extends": "sciences", "version": 1,
  "detect": {"keywords": {"force": 2, "circuit": 2, "energy": 1}, "negative": ["music"], "minScore": 4},
  "teaching": [
    {"id": "phys.units", "text": "Quantities always carry units in text, worked lines and answers.",
     "roles": ["section", "improver"], "sections": ["teach", "toolkit"], "priority": 1, "lint": "unitsPresent"}
  ],
  "checks": [{"kind": "quantity", "verify": "auto"}, {"kind": "predict", "verify": "none"}],
  "visuals": {"kinds": ["plot", "flow"], "recipes": ["curve-walk", "before-after"]},
  "tools": [{"tool": "manim", "actions": ["render"], "templates": ["free-body", "projectile"]}, {"tool": "sympy"}],
  "tutorQuickActions": [{"id": "fbd", "label": "Draw the free-body diagram", "strategy": "visual",
                         "tool": "manim", "prompt": "…"}],
  "creatorHints": ["add a simulation of …"],
  "workflow": [{"step": "predict", "minutes": 3}, {"step": "observe"}, {"step": "explain"}],
  "misconceptions": [{"id": "force-motion", "text": "Motion needs a force", "refute": "…"}],
  "avoid": ["Accept numbers without units"],
  "tutor": {"answerGate": "two-attempts", "maxHintLevel": 3}
}
```

- Stored as `assistants/profiles/<id>.json`, validated by `core/schema.py` at start (bad profile = logged and skipped,
  never a crash). `extends` merges lists (child wins on equal ids), so sciences rules exist once.
- Rule `text` ≤ 25 words, imperative, concrete. Rules without `roles` default to `section`.
- `lint` names a deterministic check in the verifier (12.5); rules without a lint are judged by the improver's critic.

### 12.2 New check kinds and how they verify

| Kind | Verify | Used by |
|---|---|---|
| expression | SymPy simplify(a−b)=0, else equal at 5 random points | maths, physics |
| quantity | sympy.physics.units convert + tolerance; unit error named | sciences, business |
| order | exact or Kendall tau partial credit (Parsons, proof blocks, timelines, stages) | most |
| smiles / balance | RDKit canonical SMILES; SymPy element-conservation solve | chemistry |
| cloze / dictation | normalised string / word diff, accent feedback | languages |
| speak | whisper.cpp transcript vs target (WER) → understood / not | languages |
| write / rubric / source-analysis / decision-memo | LanguageTool (language) + 3-level analytic rubric, 2 samples, defer on disagreement | writing, humanities, business |
| ear / notate / rhythm-tap / sing-pitch | answer id; pitch/duration sequence; onset tolerance; cents | music |
| map-click / label / curve-shift | point-in-polygon / hotspot / (curve, direction) | humanities, biology, business |
| concept-map / argument-map | required-edge key (auto) + model note on extras | biology, humanities |

Every kind keeps the existing rule: answer keys stay server-side, hypercorrection and misconception signals feed the
learner model. Kinds marked "(new)" need a renderer and a check endpoint each; build order by value: expression,
quantity, order, cloze/dictation, rubric, then the rest.

### 12.3 Selection

1. **Score** each profile: Σ keyword weight × source weight, with sources request text ×3, blueprint `subject` ×4,
   unit titles ×1, document headings ×1, code-language pref (≠ none) +3 to programming. Negative keywords subtract.
   Word-boundary, lower-case, stemmed (reuse explain_check's light stemmer).
2. **Pick:** top score ≥ `minScore` and ≥ 1.5 × the runner-up → that profile. Two close profiles (e.g. machine
   learning = maths + programming) → **primary + secondary**: the primary's teaching rules; the union of checks,
   visuals, tools and quick actions (capped, 12.4). Nothing clear → one small-model call at blueprint time with the
   profile ids as an enum (Ollama `format`), else `general`.
3. **Per unit:** a unit of kind `lab` or with code concepts gets programming as secondary even in a maths module.
4. **Overlay:** exam coach is added when its trigger holds (§10); it never replaces the subject profile.
5. **Student override:** module settings (and per unit) show the chosen profile with "why" (top keywords) and a picker;
   the override is stored and wins. Changing it affects sections written from then on and offers "rewrite with the new
   assistant" for existing ones (queued like any rewrite).
6. Deterministic and cached per module; re-scored only when documents or units change.

### 12.4 Feeding prompts without bloating context

Each profile is compiled once per role into a short block (`assistants/prompts.py`), cached by (profile ids, version,
role, section kind). Budgets, in tokens, measured with the router's tokenizer estimate:

| Role | Profile block | Contents |
|---|---|---|
| blueprint | ≤ 60 | profile name, check kinds, "units of kind lab when …" |
| outline | ≤ 120 | 3 structural rules (e.g. POE opener, case opener), preferred section kinds |
| section draft | ≤ 300 | ≤ 6 rules for this section kind by priority, check kinds, ≤ 6 recipes, ≤ 3 misconceptions for the section's concepts |
| tutor system | ≤ 180 | ≤ 4 tutor rules, answer gate, hint ladder, misconception refutation pattern |
| quick action | ≤ 120 | that chip's prompt only (added to the turn, not the system prompt) |
| creator | ≤ 100 | creator hints + available tools (one line each) |
| video planner | ≤ 80 | 2 rules (e.g. sound before symbol), recipe preferences |
| improver critic | ≤ 200 | the section kind's rules as a numbered checklist with lint results |
| tool catalogue | ≤ 15 per tool, ≤ 8 tools | only installed tools the profile lists (D7); the tool guide (≤ 600) only after a pick |

- Most important rule first (models favour earlier instructions, §0); never more than 6 rules in one prompt.
- Secondary profile adds checks/visuals/tools only (≤ 60 extra tokens), never its rules.
- Misconceptions are filtered to the section's concept keys; the full list lives in the DB, not the prompt.
- The total profile overhead is logged per call; a test asserts every compiled block is within budget for every
  profile × role × section kind.

### 12.5 Measuring quality

1. **Lint pass rate (every section, free):** each rule with a `lint` is checked by code after VERIFY (examples: a
   `worked` block precedes the first `expression` check; units present in `quantity` answers; code lines ≤ 80; ≤ 8
   new words in a language section; every quoted string occurs in a source chunk; ABC parses). Failures go to the
   improver as weak-section signals (MODULE_SYSTEM §9 priority 2).
2. **Verifier notes rate:** numbers corrected, visuals dropped, answer-leak guard hits, per profile and model.
3. **Offline eval set:** 3 fixed topics per profile (e.g. physics: projectile motion, Ohm's law, energy
   conservation), generated with the profile and with `general`; judged blind A/B twice (the improver's judge with the
   profile's rubric), aggregated with Bradley–Terry as in the tutor's Compare (PLAN §6). A profile ships only if it
   wins or ties with fewer verifier notes. Runs in the demo model for CI (structure only) and on the Mac for real.
4. **Learner signals (online):** first-try check accuracy in the 0.6–0.8 band (too easy / too hard otherwise), Shaky
   and Lost rate per section, explain-back "correct" rate, FSRS retrievability at review, quick-action 👍 rate per chip,
   rewrite requests. Shown per profile on the Models/Improvements views; a rule whose sections underperform the
   module's median for 3 weeks is flagged for review (not removed automatically).
5. **Guardrail metrics:** tutor answers that state a gated answer (the answer-key guard, run on tutor output too);
   writing-profile answers that produce > 40 words of continuous prose for the student's assessed task.
6. **Cost:** median added tokens and added seconds per call per profile (target ≤ 5 % of a section draft's time).

### 12.6 What this needs from other workstreams

- Module fields: `profile`, `secondaryProfile`, `targetLanguage`, `learnerLanguage` (migration).
- Renderers and check endpoints for the new check kinds (12.2), in the order given.
- Tool templates named in the profiles (Manim, Blender, LilyPond lists above) for the tools workstream.
- New visual kind `score` (abcjs) for music; `label` and `map-click` instruments.
- Optional vision model detection (art critique, handwriting) reported in `/api/system`.
