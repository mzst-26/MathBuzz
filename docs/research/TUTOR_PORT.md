# Study Hub tutor and read-aloud: feature inventory and port plan for MathBuzz

Sources read: `studyhub-ref/site/assets/js/tutor/{tutor.js,core.js,models.json}`, `learner.js` (explain-back),
`site/assets/js/voice/voice.js`, `hub.js` read-aloud block (lines ~145-185, which holds the settings panel),
`docs/ARCHITECTURE.md` "Local tutor", `docs/memory/{SESSION_LOG,DECISIONS,KNOWN_ISSUES}.md` (requests 8, 10, 11).
MathBuzz side: `web/src/module/{TutorDock,VoiceSettings,Display}.tsx`, `web/src/lib/{voice,speech}.ts`,
`backend/mathbuzz/orchestrator/{tutor,explain_check}.py`, `ai/{router,catalog,providers}.py`, `api/routes.py` (`/spaces/{id}/chat`, `/spaces/{id}/feedback`).
Contract being served: `docs/PLAN_V3.md` section 6.

Legend for "In MathBuzz": **Full** / **Partly** / **No**. "Port" = what it takes with MathBuzz's backend Ollama models (not wllama in the browser).

---

## 0. Architecture difference that drives every port decision

| Study Hub | MathBuzz |
|---|---|
| wllama (llama.cpp WASM) in a browser Web Worker, max 2 engines loaded (`MAX_ENGINES=2`), raw completion with own chat templates (`chatml-think`, `chatml`, `lfm2`, `gemma`), `n_ctx` 4096, GBNF grammars | Ollama via `OllamaProvider` (native API: `num_ctx`, `think`, `keep_alive: "15m"`, JSON-schema `format`), chat messages (Ollama applies the model's own template), `num_ctx` 16384, `Router` with roles `tutor/fast/vision/embed` and `resolve_roles()` |
| State in same-origin files: `/api/data/tutor-memory`, `/api/data/tutor-adapt`, `/api/log/tutor-feedback`, `/api/log/tutor-arena` (localStorage fallback) | SQLite (`backend/mathbuzz/db.py`): `messages` (meta_json holds `feedback`, `strategy`), `strategy_stats`, `misconceptions`, `events` |
| Context built in the browser from page DOM (`buildContext`) | Context sent by the client as `context` text (title + step text, sliced to 6000 chars, server fences to 4000) plus server retrieval (6 chunks, `SOURCE_TOKENS` 3500) with numbered citations |
| No streaming server; the browser is the model host | SSE stream (`status`, `sources`, `token`, `done`, `error`) |

Consequence: all Study Hub logic in `core.js` that is pure (scoreboard, Bradley-Terry, adaptation, memory, validators, key ideas) ports to Python almost line for line and is best placed **server-side** (needs persistence across devices/sessions, SQLite, and Python tests). Anything that depends on wllama (templates, GBNF, engine eviction, blobs, WebGPU, threads, memory64) is dropped or replaced by Ollama equivalents.

---

## 1. Panel header, chrome and screenshot text

Exact UI text (from `tutor.js`, matches the screenshots):

- Header (`.tt-head`): `<h2>Tutor</h2>`, scope chip (`.tt-chip`) text **"About: this page"** (step: `About: <step title>`; selection: `About: "<first ~44 chars>…"`), move handle (six dots), three layout buttons, **Close**.
- Under header (`.tt-bar`): hidden label "Model", **model select** whose first option is **"Auto: Qwen3.5 0.8B"** (`'Auto' + (auto ? ': ' + auto.name : '')`, value `''`), then one option per installed model; **Compare** checkbox (label text ` Compare`, tooltip "Send each question to two models and pick the better answer"; hidden when fewer than 2 models installed; persisted `hub:tutor:compare`); view buttons **Chat / Models / Memory** (`aria-pressed`, group "Tutor views").
- Note line (`.tt-note`): "A small AI model running on this computer. It can be wrong: check what it says against the page."
- Coursework pages only (`.tt-cw`): the `CW_RULE` sentence: "Coursework rule: the tutor explains methods on different, made-up examples and never works out your task answers. Your submission must be your own work."
- Status strip (`.tt-status`, `role=status`) with optional progress bar: "Checking the tutor…", "Loading the tutor model… 42% (210 of 530 MB)", "Starting the model on this computer…", "Ready: <name>. Running on this computer (<n> threads…)", "Reading the page… NN%", "The model was unloaded to free memory. It loads again when you send a question."
- Chat view: log (`role=log`), quick-action chips row, form with textarea (placeholder "Ask about this page…" / "Ask about this…"; `rows=2`, `maxLength=1500`, Enter sends, Shift+Enter newline), **Send** and **Stop** buttons.
- Scope divider in the log when scope changes: "Now about <...>" (`.tt-div`).
- Per-answer hidden labels for screen readers: "You: " / "Tutor: ". Compare answers get visible labels "Answer A" / "Answer B".

| Feature | In MathBuzz | Port |
|---|---|---|
| Header "Tutor", scope chip, Close | **Full** (`TutorDock`: chip shows step title or "Ask about anything in this module"; chip text differs: MathBuzz has no "About: this page" prefix on the chip, but writes an `About: <title>` divider on each new Ask) | Cosmetic: prefix chip with "About: " and show "About: this page" when no step. |
| Model select with "Auto: <name>" | **No** | Needs backend model list (see 3). |
| Compare checkbox | **No** | See 4. |
| Tabs Chat / Models / Memory | **No** (chat only) | Add `tt-views` group; Models and Memory panes are new React components plus endpoints. |
| Honesty note | **Partly** (MathBuzz: "Answers come from your local model and your materials, with sources. Check anything important against the source.") | Keep MathBuzz's text. |
| Coursework rule line / guard | **No** (MathBuzz has no "coursework" page kind; guide mode already withholds final answers, see 11) | Optional: show a rule line when module/goal marks assessed work. |
| Status strip with model load progress | **Partly** (status text only: "Looking through your materials…"; no progress bar) | Ollama gives no load progress through chat; show "Loading <model>…" while first token pending, optionally poll `/api/ps`. |

---

## 2. Conversation scope, context and prompt assembly

Study Hub rules (`tutor.js` `buildContext`, `buildPrompt`; `core.js` `systemPrompt`, `pickRelevant`, `truncate`):

- **Scopes:** `page`, `step` (el), `selection` (text + el). Entry points: "Ask" button on every `.step` (after Listen button), floating **"Ask about this"** button on a text selection inside `#main` (appears under the selection, min 3 chars, not inside `.noread`/inputs; debounce 180 ms), **Tutor** button in the top bar (next to `#hub-audio`) on lecture and coursework pages (toggles; closes only if scope is page). `?tutor=open|step-N|models|memory` opens on load.
- Context header lines: `PAGE`, `KIND`, `COURSEWORK LINKS`, `SECTION`, `SELECTED TEXT` (<=1200 chars), `STEP` (+ level), `NEARBY STEPS` (before/after), section lead summary, step text; if body < 60% of room, adds neighbouring steps. Whole-page scope: `PAGE OUTLINE` (<=1400 chars) + `pickRelevant` (word overlap, title words count 2, each distinct body word 1, keeps page order, stops at first zero-score once something is picked, truncates at sentence boundary if > 60% of cut).
- Budget: `CFG.ctxChars = 5800`, `nCtx 4096`; prompt tokens = `nCtx - maxNew - 96`; oldest turns are dropped until it fits (characters-per-token learnt per model from server timings, default 3.2; on "exceeds context" error, `refit` shrinks budget up to 2 retries).
- `textOf()` makes page text speakable: skips buttons/inputs/`.noread`/`.lvl`/quiz options and **feedback (`.fb`, `.opts`, `.ch`)** so **quiz answers are never in the context**; `data-say` replaces maths; tables capped at 14 rows; code at 12 lines; SUP/SUB become `^(..)`/`_(..)`.
- System prompt rules (exact, `systemPrompt`): 1 answer ONLY from PAGE TEXT plus well-known basics, else "This page doesn't cover that." + name the part; 2 plain words, then small example with numbers, then notation; 3 under 120 words unless asked, UK English; 4 never invent what the lecturer said; 5 never give assessed coursework answers (Task 3/4): explain method on a different made-up example, tell the student to work out their own; 6 quiz: ONE question, then wait, then say right/wrong and why in 1-2 sentences, next question. Extra rules numbered from 7 (the auto-adaptation lines). Then the memory block, then context.
- Input hygiene: `neutral()` rewrites `<|` to `< |` and fake think/turn tokens so page or user text cannot forge chat control tokens.
- Quiz mode: `seg.quiz` set by the "Quiz me on this" chip; next free-text turn is wrapped "My reply: … (Quiz: if this is my answer, say if it is right and why in one or two sentences, then ask ONE new question. If it is a question, answer it.)"; other chips turn quiz off.
- Coursework hard guard: if page kind is coursework **or** the question matches `isCourseworkQuestion` (`/\b(task|part)\s*[34]\b|\b(coursework|assessment|assessed|assignment|set exercise|my answer to (task|part)|submi(t|ssion))\b/i`), the last user turn is prefixed with `COURSEWORK_GUARD`: "(Rule: this is assessed coursework. Do not give or compute my task answers. Explain the method on a different, made-up example, then tell me to work out my own answer.)"
- Conversation is per scope segment (`seg.turns`), new segment on scope change; query for relevance uses the student's own last two non-chip messages (`ownQuery`).

| Feature | In MathBuzz | Port |
|---|---|---|
| Step / page scope, Ask button, Tutor top-bar button | **Full** (`UnitPage` Ask button, `id="hub-tutor"` in `ModuleShell`) | None. |
| "Ask about this" on text selection | **No** | Frontend only: port `onSelection` (selectionchange + 180 ms debounce, `.noread` exclusion, position under selection, avoid docked panel); pass `{kind:'selection', text}` as `context`. |
| Grounded context | **Full, different**: client sends title+step text; server adds retrieval with numbered sources and citations `[n]`, `clean_citations` removes unsupported markers | Keep MathBuzz's. Optional: add neighbouring-step text and "NEARBY STEPS" lines client-side; add the "This page doesn't cover that" rule to `PEDAGOGY` (MathBuzz currently allows general knowledge with "beyond your materials"). |
| Quiz-answers excluded from context | **Partly** (TutorDock hint says it "never sees your answers to checks"; verify `AskContext.text` is built from step text without options/feedback) | Audit `UnitPage` `onAsk` builder. |
| `neutral()` control-token neutralising | **Partly** (server `fence()` + `UNTRUSTED_RULE`; Ollama applies templates so token forgery is a smaller risk) | Optional: also neutralise `<|`, `</think>` etc. in `fence()`. |
| Quiz mode wrapper turn | **Partly** (`mode="quiz"` exists server-side in `MODE_RULES`; dock chip "Quiz me on this" sends plain text, does not set `mode` or wrap the next reply) | Add `quizActive` state in dock; send `mode: "quiz"` on the chip and until another chip is pressed. |
| Coursework guard in code | **No** | If wanted: regex above server-side in `Tutor.turn` plus `COURSEWORK_GUARD` prefix; MathBuzz `guide` mode already prevents instant answers. |
| Max input 1500 chars, Enter sends | **Partly** (Enter sends; no maxLength) | Add `maxLength={1500}`. |

---

## 3. Models: picker, registry, Auto, "in use", runtime, unloading

Study Hub (`models.json`, `core.js mergeModels/templates`, `tutor.js`):

- Registry fields: `id, name, repo, pattern, file, size_mb, licence, arch, template, sampling{temperature, top_p, top_k, min_p, penalty_repeat}, maxNew, verified, note`; `default: qwen35-08b`. Five models: Qwen3.5 0.8B (default; temp 0.5/top_p 0.8/top_k 20/min_p 0.05/rep 1.1; maxNew 350), Qwen3 0.6B (temp 0.7; 350), Gemma 3 270M (temp 1.0, top_p 0.95, top_k 64, rep 1.0; 300), LFM2 700M (temp 0.3, top_p 1.0, top_k 0, min_p 0.15, rep 1.05; 350), SmolLM2 360M (temp 0.2, top_p 0.9, top_k 40; 300).
- `mergeModels(registry, installed index)`: installed ids must match `^[a-z0-9-]{1,40}$`; file `^[a-z0-9][a-z0-9._-]{0,80}\.gguf$`; sampling clamped (`temperature` 0-2, `top_p` 0-1, `top_k` 0-200, `min_p` 0-1, `penalty_repeat` 1-2); `maxNew` clamped 64-1000 (default 350); default = registry default if installed, else index default, else first.
- Selection: pinned model (`hub:tutor:model`) else `autoPick` else catalog default. `switchModel(id)` disabled while busy.
- **Auto pick** (`pickAuto`): among installed models with `ratings >= 10` pick highest `score` (tie: more ratings); if none qualifies use default (if installed) else first installed.
- Loading: model file fetched with progress into a Blob (cached in memory, max 2), wllama `loadModel` with `n_ctx 4096`, `n_batch 512`, threads `max(2,min(4,floor(cores/2)))` when cross-origin isolated else 1, `n_gpu_layers 0` (CPU) or 99 (WebGPU opt-in). At most `MAX_ENGINES = 2` engines; least-recently-used is evicted (Compare needs two).
- **Unloading** (request 19): unload all engines **60 s after the panel is closed** (`CLOSE_UNLOAD_MS`) and **10 min after the last answer** while open (`IDLE_UNLOAD_MS`); postponed 30 s if busy; message "The model was unloaded to free memory. It loads again when you send a question." Timer cancelled on open/while busy.
- GPU toggle button after "Ready": "Try the graphics card (faster, experimental)" / "Use the CPU only" (needs `navigator.gpu`, reloads model). **Does not apply to MathBuzz** (Ollama chooses GPU/CPU itself).
- Availability errors (do not apply): "Open the site with tools/serve.sh…", "This browser cannot run the tutor yet (it needs WebAssembly 64-bit memory)…", "Tutor model not installed. In Terminal: sh tools/get_models.sh tutor". Safari cannot run it.
- Efficiency: `cache_prompt: true`, `return_progress: true` ("Reading the page… NN%" for >64 new prompt tokens), streaming via `onData`, requestAnimationFrame-throttled repaint.
- Sampling is per model and adjusted by auto-adaptation (section 6): `modelSettings`: temperature = max(0.1, temp + tempDelta), `maxNew = max(100, round(base * factor))` with factor clamped 0.3-1.

| Feature | In MathBuzz | Port |
|---|---|---|
| Model picker incl. "Auto: <name>" | **No** (single `tutor` role chosen by `resolve_roles`: configured model or auto-choice by `PREFERENCES`, largest within `_MAX_AUTO_PARAMS_B`) | New `GET /tutor/models` returning installed completion-capable Ollama models (`Router.installed` + `ModelInfo.capabilities`, excluding embedding/vision-only) with `in_use` and `auto_pick`. `Router.stream` currently always uses `route[0]`; add an optional `model` override argument (validated against `router.installed`) and a `model` field in `ChatIn`. Pinned choice stored client-side (`la:tt-model`) or in `meta`. |
| Registry (names, sampling, maxNew, licence) | **No** | Do **not** copy `models.json` (GGUF/HF-specific). Use Ollama `ModelInfo` (name, size, params, context length) and optional per-model overrides in a small JSON/DB table (`tutor_model_settings`: temperature, max_tokens, extra rules). Display name = Ollama tag (e.g. `qwen3.5:0.8b`) or a prettified form. Sampling params beyond temperature (top_p, top_k, min_p, repeat penalty) need `GenOptions`/`OllamaProvider` option plumbing (`options` dict currently has only temperature, num_ctx, num_predict). |
| Auto pick at >= 10 ratings | **No** (MathBuzz's bandit only picks a teaching *strategy*, not a model) | Port `pickAuto` unchanged, fed by the new scoreboard (4). |
| In-use / auto-pick badges | **No** | Return flags from API. |
| Chat templates, GBNF, blobs, WebGPU/CPU switch, threads, memory64, engine eviction, "not installed" get_models.sh text | **n/a** | Drop. Replace "not installed" text with MathBuzz's existing runtime-down message (`Router._why_unavailable`) and an "Install a model" hint using `ollama pull <tag>`. |
| Unload after close (60 s) / idle (10 min) | **Partly** (backend `resources.unload(ctx, name)` posts `keep_alive: 0`; provider default `keep_alive: "15m"`; `resources.py` is built to free RAM when other apps open) | Port timers: on dock close call `POST /tutor/unload` after 60 s (frontend `setTimeout`, cancelled on reopen) or set a server-side idle timer; idle 10 min = pass `keep_alive: "10m"` for tutor chats instead of 15m. Reload is automatic on next request. |
| Prompt cache / "Reading the page… NN%" | **No** | Ollama `/api/chat` streams prompt eval timings only at the end; show "Thinking…" (MathBuzz already shows status). Not worth porting. |
| Max concurrent two models | **n/a** | Ollama manages; Compare (4) may load two models: respect `Router._sem` (`max_parallel` 2) and `resources.py` memory policy. |

---

## 4. Compare (blind A/B)

Rules (`tutor.js askCompare/attachVote`, `core.js`):

- Checkbox **Compare** on; only effective when `catalog.models.length > 1`. Each question (chat, chip, quiz answer; **not** Draw it) goes to the current model **and one randomly chosen other installed model** (`others[floor(random*len)]`).
- Order randomised: `Math.random() < 0.5 ? [cur, other] : [other, cur]`; answers labelled **"Answer A"** then **"Answer B"** (blind; names hidden). Generated sequentially (A then B), status "Compare: writing answer A…".
- Both runs are measured (latency, first token ms, prompt/gen tokens, tok/s) and each is added to the conversation history as the single assistant turn using **A's** text initially; if the student votes **B**, the history turn becomes B's text ("the preferred answer stays in the conversation").
- After both finish (and not stopped, both have latency), a vote box (`role=group`, label "Which answer helped more?"): visible text **"Which helped more?"** and four buttons **A, B, Both, Neither** (values `A|B|both|neither`). On click all buttons disable (`aria-pressed` on the chosen), the row is posted to `/api/log/tutor-arena`:
  `{page, step, mode, q, a_model, b_model, a (<=1200 chars), b (<=1200), vote, winner (model id for A/B else null), a_tok_per_s, b_tok_per_s, a_latency_ms, b_latency_ms, a_gen_tokens, b_gen_tokens, t}`.
- Reveal text: "A was <name>, B was <name>. Vote saved: see Models for the scores." (or "The vote could not be saved.").
- Turning Compare on/off logs a note: "Compare is on: each question goes to two models (your current one and another, in random order), labelled A and B. Then you choose which helped more." / "Compare is off."
- If a compare run is stopped no vote box appears. No thumbs/Remember bar on Compare answers (only `finishRun`).
- Votes feed the scoreboard (section 5): ties count half a win each; "Both" and "Neither" are identical (`both|neither` => 0.5).

| In MathBuzz | Port |
|---|---|
| **No** | Server: `POST /tutor/compare` (SSE with two labelled streams, server randomises order and keeps the mapping in a short-lived `compare_id`; client never sees model names until vote) and `POST /tutor/compare/{id}/vote` storing a row in a new `tutor_arena` table (`a_model, b_model, vote, tok_per_s, latency, gen_tokens, page/step/mode, created_at`). Measure tokens/s server-side from stream timing (Ollama final chunk gives `eval_count`, `eval_duration`). Run A then B sequentially to avoid doubling RAM (or in parallel if both fit, `Router._sem`). Needs >= 2 installed completion models. Reveal names only after vote. |

---

## 5. Models view: scoreboard, formulas

Table (caption "Tutor models and their scores"), columns exactly: **Model | Helpful | Compare (rating) | Speed | Score**. Row header = model name with tags `in use` (id == `curId`) and `auto pick` (id == autoPick and nothing pinned). Rows ordered best first.

Cells (`renderBoard`):
- **Helpful**: `not rated` when 0 ratings, else `<pct(rate)> (<up> of <n>)`, e.g. `62% (3 of 4)`.
- **Compare (rating)**: `–` when no games, else `<pct(winRate)> of <games> (<elo>)`.
- **Speed**: `<round(speed)> tok/s` or `–`.
- **Score**: `pct(score)`.
- Above table (controls mode): "Your 👍 / 👎 ratings and Compare votes decide which model the tutor uses when the menu is on Auto."
- Below: auto-line: if pinned "You chose <name> in the menu. Choose "Auto" to let the scores decide." else "Auto uses <name>: the best score among models with 10 or more ratings." (when the pick has >= 10 ratings) or "Auto uses <default>: the default until a model has 10 ratings."
- Empty state: "No tutor models are installed yet. In Terminal: sh tools/get_models.sh tutor (default) or sh tools/get_models.sh tutor-all (all five to compare)." (Study Hub-specific; MathBuzz equivalent: "No models found in Ollama. Run: ollama pull <model>".)
- **Automatic adjustments** heading (`h3.tt-h3`); empty: "None yet. When the same reason (for example "Too long") is given 3 times for one model, that model's settings change and the change is listed here."; else one line per model: **<name>:** `<action> (<Reason label> × <n>); …` with a **Reset** button (aria-label "Reset the adjustments for <name>").
- Footer (`.tt-how`) text: "How the scores work. Helpful = (👍 + 2) ÷ (ratings + 4): a prior of 2 helpful and 2 not helpful, so a few ratings cannot make a model look perfect or useless. Compare = share of votes won (ties count half) and a Bradley–Terry rating (1000 = average). Score = Helpful, averaged with the chance of beating an average model once it has 5 or more Compare votes. Speed = median tokens per second on this computer."
- The same read-only board is shown in "My learning" via `[data-hub="tutor-models"]` placeholders (`controls:false`, no Reset button, no intro line).

**Formulas** (`core.js scoreboard`, `bradleyTerry`, `median`):
- Ratings: `latestRatings(rows)`: last row per `id` wins (a rating is logged on click and again when reasons are added), rating must be `1` or `-1`, `model` string.
- `n` = ratings for the model; `up` = count with rating 1; `down = n - up`.
- **Helpful** `rate = (up + 2) / (n + 4)` (`PRIOR_UP = PRIOR_DOWN = 2`, a Beta(2,2) prior).
- Arena games: keep rows with string `a_model`, `b_model`, `a != b`, vote in `A|B|both|neither`; `games` per model = rows where it is A or B; `wins` = A vote where model is A, or B vote where model is B; `ties` = `both|neither`; `winRate = (wins + ties/2) / games` or null.
- **Bradley-Terry** by MM (Hunter 2004), 300 iterations, all strengths start at 1: score `sa = 1` if vote A, `0` if vote B, `0.5` otherwise; `W[i]` starts at **1** (prior win vs a fixed reference player of strength 1) and gains `sa` / `1-sa`; `N[i][j]` counts games between i and j. Update: `d = 2/(p_i + 1) + Σ_j N[i][j]/(p_i + p_j)` (the prior is one win and one loss, i.e. 2 games, vs the reference); `p_i_new = W[i] / d`; all updated simultaneously each iteration. `strength = p_i`.
- **Rating shown**: `elo = round(1000 + 400 * log10(strength))` (1000 = average, strength 1).
- Win chance vs average model: `vsAvg = strength / (strength + 1)`.
- **Score** = `rate` if `games < 5`, else `(rate + vsAvg) / 2`.
- `ratings` (used for ordering and Auto eligibility) = `n + games`.
- Order: score desc, then `ratings` desc, then registry order.
- **Speed** = `median` of all numeric `tok_per_s` values from that model's rated rows and its arena sides (`a_tok_per_s`/`b_tok_per_s`); median of even count = mean of the two middle values.
- `reasons` per model: counts of reasons on 👎 ratings (feeds adaptation).
- Models appearing in rows but not installed are included in stats but only installed ones are listed in the table (`catalog` filter).

| In MathBuzz | Port |
|---|---|
| **No** model scoreboard. MathBuzz has: per-message 👍/👎 stored in `messages.meta_json.feedback` and a **strategy bandit** (`learning/bandit.py`, Beta(1,1) Thompson sampling over `intuition|worked_example|analogy|formal`; reward 1.0/0.0 once per message; `strategy_stats` table). | New module `backend/mathbuzz/learning/tutor_board.py` (pure; port `bradleyTerry`, `scoreboard`, `pickAuto`, `median` verbatim, then unit-test against the JS numbers: e.g. same vectors as `tools/test_tutor.mjs`). Data: need `model`, `tok_per_s`, `reasons`, `note`, `latency_ms`, `gen_tokens` on each rated answer: extend `messages.meta_json` at stream end (`Router.stream` currently returns no timings: add a small stats side-channel; Ollama's last chunk has `eval_count`, `eval_duration`, `prompt_eval_count`). Add `GET /tutor/board` and a Models tab in `TutorDock`. Show also on My learning (`Learning.tsx`). Tags "in use"/"auto pick" from `Router.model_for("tutor")` and the pinned model. |
| Thumbs 👍/👎 | **Partly**: MathBuzz has them (`rateAnswer`, `POST /spaces/{id}/feedback {message_id, value}`) but **no reasons panel**, no "Remember this", and the feedback is not tied to the model. | Add model id to the message meta at save time (`Tutor._save(... meta={"model": ...})`) so ratings count per model. |
| Models view text and layout | **No** | Reuse the exact strings above (they are UI-neutral); replace the "get_models.sh" empty state with an Ollama one. |

---

## 6. Feedback reasons and automatic adjustments

- After 👍/👎: 👍 posts rating +1, hides reason panel, saves "good-answer" memory (unless `remember:false`) and says "Thanks. Kept as a helpful answer for this step." 👎 shows panel (`.tt-why`) **"What was wrong? (optional)"**, toggle chips (`aria-pressed`), a text input (placeholder "Anything else? (optional)", max 300) and **Send feedback**.
- Reason chips (`REASONS`): `wrong` = "Wrong", `long` = "Too long", `hard` = "Too hard", `offtopic` = "Off-topic", `page` = "Didn't follow the page".
- Row posted to `/api/log/tutor-feedback`: `{id, model, page, step, mode, q, a (<=1200), rating, reasons[], note (<=300), latency_ms, first_ms, prompt_tokens, gen_tokens, tok_per_s, context_chars, stopped, t}`; the second post (after reasons) has the same `id`, so the last row per id counts.
- Messages after Send: "Thanks, noted." or, when a new rule fired, "Thanks. <ModelName> now adapts: <action>; <action>." Failures: "Could not save the rating." / "Could not save the feedback."
- **Adaptation rule** (`adaptFor(rows, modelId, since)`; `ADAPT_AT = 3`): count, per reason, the 👎 ratings **for that model** since its last reset (`since` timestamp; Reset button sets `since = now`, clears rules) using `latestRatings`; **when any single reason count >= 3**:

| Reason (n >= 3) | Settings change | Action text listed in Models |
|---|---|---|
| `long` | `maxNewFactor = 0.6` (answer token limit becomes 60%, floor 100) + extra rule "Keep every answer under 80 words." | "shorter answers (60% of the token limit, under 80 words)" |
| `hard` | extra rule "Use short sentences and everyday words. Explain every symbol the first time you use it." | "simpler words, every symbol explained" |
| `offtopic` | extra rule "Answer only the question asked, about this page." | "stay on the question" |
| `page` | extra rule "Use the PAGE TEXT's own words and numbers. If something is not on the page, say so." | "stick to the page text" |
| `wrong` | `tempDelta = -0.15` (temperature never below 0.1) + extra rule "If you are not sure, say so and name the part of the page to check." | "lower temperature (-0.15), admit uncertainty" |

  Rules stack (several can be active). `modelSettings` clamps: factor 0.3-1, tempDelta -1-0, max 6 extra lines of <=200 chars, `maxNew >= 100`, temperature >= 0.1. Stored in `/api/data/tutor-adapt` `{v:1, models:{id:{since, counts, maxNewFactor, tempDelta, extra[], rules[{reason,n,action}], at}}, prefs[]}`. "Fresh" rules (new reason vs stored) are reported in the thank-you line.
- **Cross-model preferences** (`feedbackPreferences`, same threshold 3, counted over **all** models): `long` >= 3 saves memory preference **"Keep answers short: about 80 words, one idea at a time."**; `hard` >= 3 saves **"Explain in simpler words with a small numeric example before any notation."** (source `feedback`, once each via `adapt.prefs` keys).
- Display in Models: line `<b>name: </b>action (Reason × n); …` + Reset.

| In MathBuzz | Port |
|---|---|
| **Partly**: thumbs only, no reasons, no per-model adaptation, no Reset. A 👎 currently only rewards the strategy bandit when a quick button was used. | Add `reasons` + `note` to `FeedbackIn` (`value`, `reasons: list[Literal[...]]`, `note: str(max 300)`), store in `messages.meta_json`; port `adapt_for` to Python (pure, tested); store per-model rules in a `tutor_adapt` table; **apply** in `Tutor.turn`: pass `temperature = max(0.1, base + tempDelta)` and `max_tokens = max(100, round(base*factor))` (MathBuzz's base is 0.5 / 1500) and append the extra lines to `extra` in `_system`; add `POST /tutor/adapt/{model}/reset`. With Ollama the settings go through `GenOptions`; the "extra" lines are plain system-prompt text so they work with every model. `feedbackPreferences` needs the Memory store (7). Note MathBuzz's default max 1500 tokens and "under 250 words" PEDAGOGY differ from the Hub's 350/120 words: scale the 60% rule and the "under 80 words" line accordingly (suggest: factor 0.6 and "Keep every answer under 120 words."). |

---

## 7. Memory ("the tutor learns by remembering, not retraining")

Constants (`core.js`): `MEM_KINDS = ['preference','fact-about-me','misconception','good-answer','note']`; sources `['user','feedback','learner-model','check']`; **`MEM_MAX = 500`**, `MEM_TEXT = 300` chars (control chars/whitespace collapsed), `MEM_PER_STEP_GOOD = 2`.

Item: `{id (^[a-z0-9]{1,24}$, generated 'm'+base36 time+random), kind, text, source, created, used (count), page?, step? (<=120 chars), last?, pinned?}`.

UI labels (`KIND_LABEL`): preference **Preference**, fact-about-me **About me**, misconception **Misconception**, good-answer **Helpful answer**, note **Note**. (Prompt labels `MEM_LABEL`: "Preference", "About the student", "Watch for this misconception", "An answer that helped before", "Note".) The add-form kind select offers only `preference`, `fact-about-me`, `note`, `misconception` (in that order; "Helpful answer" is created only from ratings/Remember this). PLAN_V3 lists four kinds (preference, helpful answer, misconception, note); Study Hub also has "About me" (fact-about-me): decide whether to keep it (recommended: keep, it is needed for "I am a ...").

Memory tab layout (top to bottom):
1. Honesty text: "The tutor learns by remembering, not by retraining. It keeps short notes here and adds the ones that fit your question to what the model reads. The model itself never changes. Notes stay on this computer."
2. Add form: hidden label "Kind of memory" + **kind select (default Preference)**, hidden label "New memory", text input (`maxLength 300`, placeholder "e.g. I prefer short answers"), **Add** button. Notes and misconceptions get `page` set to the current page.
3. Hidden label "Search memory" + search input (placeholder "Search memory"): matches text or kind label, case-insensitive.
4. Count line: `<N> memory|memories` + (`, <m> match` when searching) + ` (up to 500; the least used unpinned ones go first).` Example with one item: **"1 memory (up to 500; the least used unpinned ones go first)."**
5. List (`ul.tt-memlist`, max 200 rendered, ordered pinned first then most recent `last||created`). Empty text: "Nothing remembered yet. Press "Remember this" under an answer, rate an answer 👍, or type "remember …" or "I prefer …" in the chat." / "Nothing matches."
   Item card: kind badge (`.tt-kind`, e.g. **Helpful answer**), text, source line (`.tt-memmeta`) = join with " · " of: `step "<step>"` or `page <last path segment>`; source phrase ("from your ratings" (feedback), "from My learning" (learner-model), "from an explanation check" (check), else "added by you"); `used N×` if used. Buttons **Edit** (inline textarea, Save/Cancel; saved text runs through `memSanitize`), **Pin/Unpin** (`aria-pressed`), **Delete**.
6. Learner-model lines (`.tt-learn`): "Also used, from My learning on this page (read-only):" then "You <line>" items, from `learnerLines(step)`: up to 3 struggles on this page, step-matching first: "confidently chose a wrong answer in "<t>"", "got a quick check wrong in", "rated a step Lost:", "wrote an explanation the check marked "not yet":".
7. Tools: **Export as JSON** (downloads `tutor-memory.json`, pretty-printed `{v:1, items}`), **Forget everything** (opens confirm `role=alertdialog` "Delete every memory? This cannot be undone." with **Yes, forget everything** / **Cancel**).

Rules:
- `memAdd`: normalise doc; **duplicate** (same kind and case-insensitive text; for good-answer also same page and step) only refreshes `last`; **max 2 good answers per page+step** (oldest unpinned of the same step dropped); then evict.
- **Eviction** (`memEvict`, when > 500): never evict pinned; sort unpinned by `used` asc, then `(last||created)` asc; drop the first `N - 500`.
- **Retrieval into prompt** (`memRetrieve`, 800 chars for the model; `memBlock` max 1000): tier 1 = pinned + all `preference` + `fact-about-me` (pinned first, newest first); tier 2 = items for **this page** (and step if the item has one), misconceptions first, newest first; tier 3 = other items with word overlap with query+step title (>= 2 shared words for good-answers, >= 1 otherwise; sorted by overlap, then newest). Each item costs `len(text)+40`; items that do not fit are skipped. Used items get `used += 1`, `last = now` (`memTouch` after the answer completes).
- Block text in system prompt: "What I know about this student (from memory; use it to adapt the answer, do not repeat it back):" + lines `- <Label>: <text>` (good answers quoted, truncated 240) + lines "- From the learning record: <learner line>".
- **Never stored / sanitised** (`memSanitize(text, secrets)`): split text into sentences and **drop any sentence containing a quiz answer key** (the correct option text if >= 12 chars, plus the correct/incorrect feedback strings of every `.check` on the page; keys < 4 chars ignored). Applied on `remember()` and on Edit-save. Quiz answer keys are also excluded from the context itself (section 2). Coursework: check results are not stored as good answers (`remember:false`); task-answer-looking notes are declined before anything is computed.
- Sources of automatic memory: 👍 on an answer -> `good-answer` (text = `"Q: <first 80 chars of question> A: "` + answer for `mode == ask`, else the answer; source `feedback`); **Remember this** button on an answer (same, source `user`; button text becomes "Remembered", message "Saved to memory."); repeated reasons (6); explanation check "Not quite right" -> `misconception` `Explaining "<step>": <wrong text>` (source `check`, only when verdict is trusted: not "unsure" and not off-topic).
- **Memory commands in chat** (`detectMemoryCommand`, applied to free-text turns in `chat`/`answer` modes, max 600 chars):
  - Pattern 1: optional "please" / "can you" / "could you" + `remember` | `note` | `keep in mind` + optional `this`/`that` + optional `:`/`,` + rest. Examples: "remember I find graphs easier", "please remember that I am a CS student", "note that I use MATLAB".
  - Pattern 2: starts with `I prefer|like|learn best|find it easier|want you to|want answers|would like you to|would like answers …` ("I prefer short answers").
  - Pattern 3: starts with `always|never|please always|please never|don't|do not` + `use|give|explain|answer|start|make|write|keep …` ("never use calculus").
  - Text = first sentence (up to first `.`/`!`), leading "that" stripped, trailing punctuation replaced by "." ; must be > 3 chars. `only = true` when nothing follows the first sentence and the message does not end in "?" -> nothing is sent to the model.
  - Kind: `fact-about-me` if text starts with `I am|I'm|I have|I've|I study|I work|my ` and does not contain prefer/like/want/rather/best; else `preference`.
  - Confirmation line in the log (`.tt-saved`, `role=status`): `Saved to memory: "<text>"` or "I could not save that to memory."
- Storage is one JSON document written whole on each change (last write wins; known issue with two tabs). Retrieval is word overlap (STOP-word list in `words`), not embeddings.

| Piece | In MathBuzz | Port |
|---|---|---|
| Memory store, tab, kinds, pin/edit/delete/search/export/forget, cap 500, eviction, commands, "Remember this", good-answer from 👍 | **No** | New SQLite table `tutor_memory(id, space_id NULL, kind, text, source, page, step, used, last, pinned, created)`; scope: per module **plus** global preferences (`space_id NULL`) since MathBuzz has many modules (Study Hub had one profile). Port `core.js` memory functions to `backend/mathbuzz/learning/tutor_memory.py` (pure, tested with the JS vectors). Endpoints: `GET/POST /tutor/memory`, `PATCH/DELETE /tutor/memory/{id}`, `POST /tutor/memory/forget` (confirm in UI), `GET /tutor/memory/export`. Retrieval in `Tutor._system` as a fenced "ABOUT THE STUDENT (from memory)" block (use `fence`, since text is user-typed and model-derived; MathBuzz already fences profile/learner state). Retrieval by word overlap, or better: reuse MathBuzz's embeddings (`router.embed`) for similarity since Ollama has an embed role (improves on Study Hub; optional). |
| Memory commands | **No** | Port regexes to Python and run in `Tutor.turn` before the model call, emitting an SSE `memory_saved` event and returning early when `only`; or run in the dock client (simpler, but server is the source of truth). |
| `memSanitize` / answer-key exclusion | **No** | MathBuzz stores `questions` with options/answers server-side; build the secrets list from the current unit's questions (`questions` table) and apply before saving any memory. |
| Learner-model lines ("From the learning record") | **Partly**: `Learner.summary_for_prompt(space_id, focus_id)` already puts mastery, struggles and **misconceptions** (from `observe`) into the system prompt, fenced as LEARNER data. | Show a read-only "Also used, from My learning" section in the Memory tab from the same data. Misconceptions auto-recorded by `observe` already exist in the `misconceptions` table: list them in the Memory tab as source "from My learning" (do not duplicate rows). |
| Honesty text | n/a | Reuse; change "Notes stay on this computer." only if relevant (MathBuzz is local-first: keep). |

---

## 8. Quick actions and "Draw it"

Quick chips (`QUICK`, button row `.tt-quick`, group label "Quick actions"; all disabled while busy):

| Chip label | Message sent | mode | Notes |
|---|---|---|---|
| **Explain more simply** | "Explain this again more simply, in plain words, for someone who is new to the maths." | `simpler` | chip turns quiz off |
| **Give a small numeric example** | "Give me one small worked example with actual numbers, step by step." | `example` | |
| **Quiz me on this** | "Quiz me on this. Ask me one question only, then wait for my answer." | `quiz` | sets `seg.quiz = true` |
| **Draw it** | none | `draw` | runs `drawIt()` (below) |
| **How does this connect to the coursework?** | "How does this connect to the coursework? Use COURSEWORK LINKS to name the task, and explain the link in general terms. Do not give any task answers." | `connect` | uses `cwLinks()` from the registry (assessment/task titles, weight %) |

Chip turns are marked `chip:true` so they are not used as the retrieval query. Logged mode names: chat->`ask`, answer->`quiz`.

PLAN_V3 asks for "quick actions per assistant profile (Explain more simply, Give a small numeric example, Quiz me on this, Draw it, How does this connect to my goal)" (profiles carry `tutorQuickActions`).

| In MathBuzz | Port |
|---|---|
| **Partly**: four chips: "Explain this more simply" (strategy `intuition`), "Give me another worked example" (`worked_example`), "Quiz me on this", "Why is this true?"; strategy bandit rewards via 👍/👎. No "Draw it", no "connect to my goal". | Replace/extend `QUICK` with the five Hub chips: keep the strategy mapping (`Explain more simply`->intuition, `Give a small numeric example`->worked_example) since MathBuzz's bandit depends on it; make the list come from the module's assistant profile (`tutorQuickActions`). "How does this connect to my goal?" = chip sending text + the space `goal` (already in `_profile`); MathBuzz has `goals` table and `Curriculum.next_step`. |

**"Draw it"** (`drawIt`, `core.js drawSystem/DRAW_GRAMMAR/validateSpec/parseExpr`, `figure()`):
- Focus text: the selection text, else the last non-chip user question, else the step title, else page title. Context via `buildContext(scope, focus, 3600)`. System prompt (`drawSystem`): "You draw ONE small chart as JSON to help a student understand a page. Choose the type that fits:" with four documented shapes and examples; "Use names and numbers from the PAGE TEXT. Keep labels short."; on coursework "use a made-up example, never the student's own task data or answers". User turn: "Draw a simple chart that helps me understand: <focus <=600 chars>". Temperature 0.3, `maxDraw = 1000` tokens, **GBNF grammar** forces JSON of exactly these shapes:
  - `function`: `{"type":"function","title","expr","x":[min,max],"xlabel","ylabel"}`
  - `points`: `{"type":"points","title","points":[[x,y],…],"xlabel","ylabel"}` (up to 30 in grammar, 200 validated)
  - `bars`: `{"type":"bars","title","labels":[…],"values":[…]}` (up to 12 in grammar, 20 validated)
  - `flow`: `{"type":"flow","title","nodes":[…],"edges":[[from,to,label],…]}` (up to 10 nodes in grammar, 12 validated; indexes 0-based)
- Safety (the key point for porting): model output is **never executed**. `parseSpec` takes text between first `{` and last `}` (max 20,000 chars), `JSON.parse`, then `validateSpec` whitelists the 4 types; strings are control-char stripped, collapsed and truncated (title 80, label 40, expr 200, edge label 30); numbers must be finite and `|v| <= 1e9`; `points <= 200`, `bars <= 20`, `nodes <= 12`, `edges <= 40`, ranges clamped to +-1e6 (empty range widened by 5 each side); invalid edges (out of range / self) are dropped silently; function formulas go through a **hand-written recursive-descent parser** that only knows numbers, `x`, `+ - * / ^`, implicit multiplication (`2x`, `3(x+1)`), functions `exp log ln sqrt sin cos tan tanh abs min max` and constants `pi e` (also `π`, `**`, `×·÷−–` normalised), `MAX_EXPR 200` chars, `MAX_TOKENS 120`, `MAX_DEPTH 40`, compiled to closures, **no `eval`/`Function`**; 200 samples across x, non-finite or `|y| > 1e9` points dropped (needs >= 2). Rendering is by our own SVG code (`H.lineChart`, `drawPoints`, `drawBars`, `drawFlow` with two-line wrapped labels and arrow lanes), all text via `textContent`/`Hub.esc`. A `figure` has `aria-label "<title> (<type> chart)"`, `figcaption`, `y = <expr>` line for functions and "Arrows: A → B (label); …" text for flow charts (text alternative).
- After success: conversation gets a user "Draw it" and assistant "I drew a <type> chart: <title>." turn; the answer gets the 👍/👎 bar; run logged as mode `draw`. Failure text: "I couldn't draw that; try describing it more simply." Progress: "Drawing…" / "Drawing… (N pieces)".

| In MathBuzz | Port |
|---|---|
| **No** Draw it in the dock. MathBuzz does have a visuals kit (`web/src/kit/`: `SceneView.tsx` renders a scene spec, palette `css`, icons, speak cases; recipes in `orchestrator/recipes.py`; `ai/scene_roles.py`) used by videos. | Reuse rather than copy: ask the model for a spec via `Router.structured_json(task, json_schema, ...)` (Ollama `format` = JSON schema gives grammar-like constraint, equivalent to GBNF). Define a JSON schema for the same four shapes (or map to MathBuzz's scene spec), validate server-side with a Pydantic port of `validateSpec` (limits above) and the same safe formula parser (port to Python, e.g. `ast`-free tokenizer + recursive descent, evaluate to sample points **on the server**, send only `points`), then render in React from validated data only. Do not rely on Ollama JSON schema to constrain the `expr` grammar: validation must reject bad formulas. Chip needs ModuleShell route: `POST /spaces/{id}/draw` (SSE not needed). |

---

## 9. "Check my explanation"

Study Hub flow (`learner.js` "Explain it back" under each step -> `HubTutor.checkExplanation(step, note, host)`):
1. Note < 5 words/numbers: "Write two or three sentences in your own words first, then check them."
2. `looksLikeTaskAnswer` (claims an answer: `my|our answer|result|solution|working|final value|report`, `the answer to/for/is`, `answer to/for task|part|question`; or names Task/Part 3 or 4 plus a key number not on the step; or coursework page and >= 2 foreign key numbers) -> declined with `CW_RULE` and "This looks like a Task 3 or Task 4 answer, so it is not checked. Explain the page's method or its parallel example in your own words instead."
3. Deterministic **key ideas** (`keyIdeas`, <= 6; <= 3 Greek symbols, <= 2 numbers): bold/defined short terms (3-32 chars, <= 4 words, no digits/maths), Greek letters by name (γ = gamma, NFKD folding, light stemmer), title words (stem >= 4 chars, excludes step/check/part/…), numbers (decimals or |n| >= 10; whole numbers only if repeated), repeated content words (count >= 2, len >= 4). `scoreIdeas`: a phrase idea matches when `>= max(1, ceil(0.6 * needs))` of its stems are present (2/2, 2/3, 3/4), numbers match within 1e-6 relative; line "You used n of m key ideas: …. Missing: …."
4. If a model can run: grammar-constrained JSON `{offtopic, right, missing, wrong, verdict: correct|partly|not yet, tip}` (<= 140/120 chars per field, 720 tokens, temperature 0.2), judged only against the step text; `reconcileCheck` (needs >= 3 ideas): says "The tutor isn't sure" when verdict `correct` and ratio < 0.25, or `offtopic` and ratio >= 0.5, or `not yet` (not offtopic, no `wrong`) and ratio >= 0.8. UI: verdict badge "Correct" / "Partly there" / "Not yet" / "Not sure"; lines "What's right:", "Missing:", "Not quite right:", "Try this:"; footnote "Judged against this step's text by <model>, a small model on this computer. It can be wrong."; "Not quite right" (trusted) becomes a `misconception` memory; 👍/👎 "Rate this check" (no Remember button). "Not yet" counts as a struggle like Shaky; My learning shows "Explanations checked: n correct · n partly · n not yet".

| In MathBuzz | Port |
|---|---|
| **Full / separate implementation**: `unit/ExplainCheck.tsx` + `orchestrator/explain_check.py` (MIN_WORDS 4 content words, fold/stem/key ideas, `score_ideas`, `reconcile`, `compose_feedback`, model verdict, stored checks reloaded via `UnitDetail.explain_checks`, 👍/👎 "was the check fair"). Not in TutorDock. | Remaining gaps vs Study Hub: coursework "looks like a task answer" decline (no equivalent), misconception -> memory write (needs 7), and thumbs on checks counted in the model scoreboard (needs 5). Otherwise nothing to port. |

---

## 10. Panel layouts (Float / Expand / Dock right)

Study Hub rules:
- Three header buttons (`.tt-modes`, group "Panel layout"), icons: Float (window with small square), Expand (four corner arrows), Dock (window with right column). Labels: "Float: a window you can move and resize", "Expand: large view", "Dock right: a sidebar beside the page"; tooltips "Float (move and resize)", "Expand to a large view", "Dock to the right, side by side with the page"; when expanded the Expand button reads "Leave the large view (Esc)".
- **Float** (default): drag by header or the six-dot **move handle** (aria "Move the tutor panel: drag, or use the arrow keys"); corner **grip** resizes (aria "Resize the tutor panel: drag, or use the arrow keys"); arrow keys 16 px (Shift 64). Clamped to the window with 8 px margin; min size 320 x 360 (`FMIN`); resize grows right/down and moves left/up at the edge (`sizeBox`). Stored `hub:tutor:float {x,y,w,h}`.
- **Expand**: min(1100 px, 92vw) x 86vh centred; full screen on phones; Esc or same button returns to previous layout (`prevMode`, stored `:prev`, only float or dock).
- **Dock right**: full-height sidebar width 320-720 (`DMIN/DMAX`), never leaving < 480 px for the page (`dockMax = max(320, min(720, innerWidth-480))`), default 420; left edge is ARIA `separator` (vertical, `aria-valuemin/max/now/text`), drag, Left/Right +-16 (Shift not used here), Home/End = min/max. Sets `body.tt-docked` and `--tt-w` on `<html>`; CSS gives body `padding-right: var(--tt-w)` (>= 601 px) so top bar and shell shrink; read-aloud bar and pop-ups move left of it; JS adds `tt-narrow` when < 1800 px remain (the "On this page" rail yields) and `tt-tight` when content column < 720 px (two-column steps stack, `grid3` -> 2 cols); the selection "Ask about this" button never sits under the dock.
- **Phones (<= 600 px)**: Float and Dock become a bottom sheet (dock button and handles hidden); Expand full screen.
- Persistence: `hub:tutor:mode`, `:prev`, `:float`, `:dockw`, `:open`. A tutor left open/docked **reopens on the next page without loading the model** (status "The tutor is ready to load: the model starts when you send a question."; no focus steal). Escape closes (or leaves expanded); focus returns to the opener on close. Focus: input on open (not on coarse pointers; then the heading).

| Item | In MathBuzz |
|---|---|
| Three modes + buttons + icons | **Full** (`TutorDock`: float, dock, expanded; `tt-mode` buttons, default mode **dock**, saved in `la:tt-mode`/`la:tt-w`) |
| Dock pushes page (`tt-docked`, `--tt-w`, `tt-narrow`, `tt-tight`) | **Full** (thresholds slightly different: `tt-tight` when `avail - 280 < 900` vs Hub `rest - sideW < 720`; dock width cap 0.62 x viewport vs 720 px/480 px rule) |
| Dock resize grip | **Partly** (pointer drag + Left/Right +-24; no Home/End, no aria-value*, no persisted-min logic beyond 320) |
| Float: move handle, header drag, clamp, keyboard nudge, persisted box, resize with edge push | **Partly/No** (MathBuzz: only a corner grip setting `--tt-x/--tt-y/--tt-fw/--tt-fh` from the initial rect, not persisted, no clamp, no move, no keyboard) |
| Expand: Esc to previous layout, `prevMode` | **Partly** (Esc closes the whole tutor instead of leaving Expand; no `prev` memory) |
| Phone bottom-sheet/full-screen rules | **No** (dock disabled < 601 px via `innerWidth > 600`, CSS from hub.css `.tt` handles the rest; verify) |
| Reopen on next page without loading the model | **n/a / No** (MathBuzz is a SPA: dock state lives in `ModuleShell`; open state is not persisted across reloads; nothing loads until asked anyway since Ollama loads on first request) |

Port = frontend only: port `dragFrom`/`nudge`/`clampBox`/`sizeBox`/`applyLayout` and the `tutor:open|prev` persistence from `tutor.js` lines ~985-1088 to React hooks (same `hub.css` classes already exist in `web/src/styles/hub.css`).

---

## 11. Other tutor behaviours (completeness)

| Behaviour (Study Hub) | In MathBuzz | Port |
|---|---|---|
| Streaming with Stop; stopped answer keeps partial text, shows "Stopped." and a turn `(no answer)` guard | **Full** (abort; server saves partial with `*(stopped)*`) | none |
| Per-answer bar: 👍 👎 **Remember this** + status text "Thanks. Kept as a helpful answer for this step." | **Partly** (👍/👎 only, label "Helpful?"; no Remember) | Add button once memory exists. |
| Sources/citations | **MathBuzz better**: numbered `[n]` sources, clickable, document + page link | keep |
| Error text: "Something went wrong while answering. Try again, or ask a shorter question." | **Full** (`errText(err, "The tutor could not answer.")`) | none |
| Learner-model read-only lines in memory block (struggles on this page) | **Partly** (via `Learner.summary_for_prompt`) | see 7 |
| Eval harness (`tools/eval_tutor.py`, 27 fixed questions, keyword coverage; `TUTOR_EVAL.md`; "differences under ~15 points are noise") | **No** | Optional later: a script that runs each installed Ollama model on a fixed question set against the module context and records tok/s; useful to seed the Models view. |
| Test hooks `window.HubTutor.*` (open, ask, prompt preview, memory(), board(), layout(), drawSpec()) | **No** | Equivalent: pytest for pure modules + vitest/RTL for the dock (existing `tutorFeedback.test.tsx`). |
| Accessibility: roles (`dialog` non-modal, `log`, `status`, `group`, `separator`), `aria-pressed`, hidden labels `vh`, focus return, `aria-busy` | **Partly** | keep the same markup when porting tabs/vote/memory (classes `.tt-*` already in hub.css). |

---

## 12. Read-aloud (Study Hub `hub.js` initTTS + `voice.js`) versus MathBuzz

### 12.1 Study Hub settings panel (opened by the top-bar **Read aloud** button `#hub-audio`, aria "Read-aloud settings"; label "Audio" on small screens)

Exact panel (`#hub-tts-pop`, fixed right, width min(360px, 92vw)):
- Title **Read-aloud settings**; help "Press Listen on any section or step. Equations are spoken in words."
- **Voice engine** (fieldset legend "Voice engine", radios `hp-eng`): **"Natural voice (Kokoro, runs on this computer)"** (`neural`, default) and **"Browser voice"**.
- Status line `#hp-nstat`: "Checking the natural voice…" -> "Ready when you press Listen (first sentence takes a moment)." / why not (e.g. "Open the site with tools/serve.sh to use the natural voice.", "Voice model not installed. In Terminal: sh tools/get_models.sh voice", "This browser cannot run the natural voice.", "Natural voice failed (<msg>); using browser voices."), + " Running on <backend>." (wasm threads / webgpu).
- **Natural voice** select (label "Natural voice"): 9 Kokoro voices: `af_heart` "Heart: US female, warm (default)", `af_bella` "Bella: US female, bright", `af_nicole` "Nicole: US female, soft", `am_michael` "Michael: US male", `am_fenrir` "Fenrir: US male, deep", `bf_emma` "Emma: UK female", `bf_isabella` "Isabella: UK female, clear", `bm_george` "George: UK male", `bm_fable` "Fable: UK male, storyteller". Stored `hub:tts:nvoice` (default `af_heart`).
- **Browser voice** select: `speechSynthesis` English voices; default pick = saved name, else `en-GB` with name matching `natural|google|daniel|libby|sonia|serena|ryan`, else any `en-GB`, else first. Stored `tts:voice`.
- Row: **Speed** select with `0.8, 0.9, 1, 1.15, 1.3` (shown "0.8×"…), default 1 (`tts:rate`); checkbox **"scroll to follow"** (default on; `tts:follow`).
- **Close** button.
- Changing engine or natural voice calls `finish()` (stops speech); engine `neural` warms the worker.

### 12.2 Reading behaviour

- Buttons: **Listen to the introduction**, **Listen to this section** (per section head), per-step **Listen** (reads this step and following steps in the section), player bar `#hub-player` (region "Read-aloud player"): `.now` text = "<section>: <step title>", **◀◀ Previous block**, **Pause/Resume**, **▶▶ Next block**, **Stop**. Button label toggles to " Stop" while that button's reading is active.
- Text extraction `sayOf`: skips `.noread`, buttons, scripts, `.lvl`, `.code` (uses `data-say` for code), `data-say` replaces maths, quick checks read as "Quick check. <question> Choose your answer on the screen."; block elements add ". ". `clean()` converts symbols to words (≈ about, → to, ← becomes, − minus, Greek names, Σ sum, × times, ÷ divided by, ≥ at least, ≤ at most), drops ✓★⚡●, tidies punctuation. `chunks()` splits on sentence ends and merges up to 180 chars. Blocks: `.lead, .step, .quiz>.check, .readable`.
- Highlight: current block gets `.reading`; **scroll to follow** (`scrollIntoView({behavior: smooth|auto if reduced motion, block: 'start'})`) only if the setting is on.
- Engines: neural = `HubVoice.speak` with prefetch of the next 2 chunks, audio cached in memory (300 entries) and IndexedDB (`hub-voice`, Int16 PCM, prunes 300 when > 1500); falls back to browser voice if the neural engine errors; browser = `SpeechSynthesisUtterance` (`rate`, `lang en-GB`, chosen voice). Pause/resume and previous/next block (`jump`).

### 12.3 MathBuzz (`VoiceSettings.tsx` inside the Display menu, `lib/voice.ts`, `lib/speech.ts`)

| Study Hub item | In MathBuzz | Port notes |
|---|---|---|
| Separate "Read aloud" top-bar button + popup | **Partly**: moved into the Display menu as a **Voice** section (heading "Voice") | Add the standalone **Read aloud** button/popup if the PLAN wants parity ("read-aloud settings" is a named item in PLAN_V3 section 6); can reuse `<VoiceSettings/>` inside a second popover. |
| Voice engine radios (Natural vs Browser) | **Full, richer**: radiogroup "Voice engine": "Best installed" (auto), Phonon ("most natural"), Pocket TTS, Kokoro, Browser voice; disabled with title "Not installed" | none; MathBuzz superset. Server engines (Phonon, Pocket) run in the backend (`voice.py`), Kokoro via worker (`workerEngine`) |
| Natural voice select | **Full** (per engine, saved in `voices`; label "Voice"; each option has accent+gender) | none (MathBuzz label is "Voice", Hub "Natural voice") |
| Browser voice select | **Partly**: MathBuzz shows only the browser's default voice name when the system engine is selected (`voice` select disabled, shows `info.voice || "Browser default"`) | Add browser voice list from `speechSynthesis.getVoices()` (en*), with the Hub's default-pick heuristic and persisted name; `browserSpeaker()` in `voice.ts` currently picks it internally. |
| Speed select 0.8/0.9/1/1.15/1.3 | **Full** (same `SPEEDS`; `la:voice` prefs `rate`; `setSpeechRate` allows 0.5-2 override) | none |
| "scroll to follow" checkbox | **No**: `speech.ts highlight()` always scrolls (`block: "nearest"`, smooth unless reduced motion); no setting | Add a `follow` pref in `VoicePrefs` (v3 migration, default true) and a checkbox "scroll to follow" in `VoiceSettings`; `highlight(el)` calls `scrollIntoView` only when `follow`. Hub uses `block: 'start'`, MathBuzz `block: 'nearest'` (keep MathBuzz's). |
| Highlight of the block being read (`.reading`) | **Full** (`highlight`) | none |
| Status line about natural voice availability | **Full, richer** (`useVoiceInfo`: engine, detail; "Spoken with <engine> (<backend>). First sentence after N s (loading the model took N s…)") | none |
| Test voice | MathBuzz only (not in Hub) | keep |
| Install hints per missing engine (one Terminal command) | MathBuzz only (replaces "sh tools/get_models.sh voice") | keep |
| Close button | **Partly**: Display menu has one Close for the whole menu | n/a |
| Player bar (prev/pause/next/stop, "now" text) | Not inspected in the files read; `speech.ts` exposes `pauseSpeaking/resumeSpeaking/stopSpeaking/useSpeech` (`title`, `speaking`, `paused`) but **no previous/next block** (`jump`) | Verify the player component; add `jump(±1)` over `readableBlocks` (restart `play` from the first item of the neighbouring block) if absent. |
| Chunking (180 chars) | **Full** (`speechChunks`, also `voice.ts sentences(text, 220)` + `firstShort(…, 90)` for fast first audio) | none |
| Symbol-to-words cleaning | **Full** (`cleanSpeech`; adds … -> "and so on") | none |
| Audio cache (memory + IndexedDB) | **Partly** (MathBuzz streams from the server/worker; check `voice.ts` for cache; not seen) | optional |

Does not apply to MathBuzz: `HubVoice` Kokoro worker model files from `get_models.sh voice`, `tts:*` localStorage keys (MathBuzz uses `la:voice`), file:// and serve.sh messages.

---

## 13. Study Hub features that do not apply (or only partly) to MathBuzz

- wllama runtime: WASM/memory64/JSPI/thread detection, blob caching, `MAX_ENGINES`, engine eviction, `setCompat(null)`, `cache_prompt`, `n_ctx`/`n_batch`, GBNF grammars, raw chat-template builders (`chatml`, `gemma`, `lfm2`), "template verified" metadata, stop tokens, token-per-character learning (`cptBy`) and `refit` retries.
- WebGPU switch: **"Try the graphics card (faster, experimental)" / "Use the CPU only"** and `hub:tutor:gpu`. Ollama picks GPU/CPU; nothing to expose (at most a read-only "running on GPU/CPU" from `/api/ps`).
- `models.json`/`get_models.sh tutor|tutor-all`, Hugging Face repos, SHA-256 verification, `models/llm/index.json`, "Tutor model not installed. In Terminal: sh tools/get_models.sh tutor", Safari unsupported messages, file:// message "Open the site with tools/serve.sh to use the tutor."
- Page-DOM context builder tied to Study Hub's HTML (`.step`, `.lead`, `.check`, `.lvl`, `data-say`), registry `cwLinks` and the `coursework` page kind; MathBuzz builds context from its own units/steps and retrieval.
- Same-origin file stores (`/api/data/*`, `/api/log/*`, localStorage fallbacks, `putChain`), single-document last-write-wins memory: replace with SQLite tables and proper transactions.
- Sandboxed tests with tiny random GGUF (`tools/make_tiny_gguf.py`, `tutor_sandbox.py`): MathBuzz tests use the fake provider (`ai/fake*.py`).

---

## 14. Suggested implementation order (smallest value-first)

1. Reasons on 👎 + per-message `model`, `tok_per_s` recorded in `messages.meta_json` (unlocks 5 and 6).
2. Pure Python modules with tests ported from `core.js`: `tutor_board.py` (scoreboard, BT, pickAuto), `tutor_adapt.py` (adaptFor, modelSettings), `tutor_memory.py` (memAdd/Evict/Retrieve/Sanitize, `detect_memory_command`).
3. Backend endpoints + `Router.stream(model=…)` override and `GenOptions` extras; model list endpoint.
4. Dock tabs Chat/Models/Memory, model select, Compare + vote, memory UI with the exact strings above.
5. Quick-action set from assistant profile + "Draw it" (server-validated spec, safe formula parser).
6. Selection "Ask about this", layout polish (float move/clamp/keyboard, Esc from Expand, persisted open state), quiz mode wrapper.
7. Read-aloud: "scroll to follow" checkbox, browser voice picker, prev/next block if missing, optional standalone Read aloud button.
