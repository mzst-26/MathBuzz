# V5 tiny models: sub-1B models for teaching, reasoning, summaries and strict JSON (U4, 22 Nov 2026)

## 0. Honesty note: measured versus reported

Nothing here was run on a model. This environment has no Ollama and the rules forbid downloads. Every fact is marked
**[page]** (read from an Ollama library page or Hugging Face model card in this session), **[blog]** (vendor blog read
in this session), **[recall]** (author background, not re-checked: verify with `ollama show <tag>` and the model card)
or **[estimate]** (our arithmetic). All quality numbers are vendor numbers on public benchmarks; none is ours and none
measures teaching quality. `bench/smallrun.py` (section 7) is how the owner replaces them with measurements on the Mac.
Ollama library pages gave no licence for several models; licences below say where they come from.

The claim in the v5 request, "quality comparable to much larger models", is a hypothesis for this app's narrow tasks
and is **not proven**. Section 3 says where it can hold and where it cannot. Do not tell the owner it is proven until
`bench/results/small-<date>.md` and a human read of some sections support it.

## 1. Candidates

RAM rule: weights at Q4_K_M are about 0.6 bytes per parameter and at Q8_0 about 1.06 bytes per parameter [estimate];
add the kv cache (small at the 4K to 8K contexts smallmode uses, tens of MB for these models) and about 0.3 GB for the
runtime [estimate]. Download sizes come from the pages. Models with a vision tower (Qwen3.5) are bigger on disk than
their text weights.

| Model | Ollama tag or GGUF source | Download [page unless marked] | RAM Q4 / Q8 [estimate] | Context | Licence | Published scores (vendor) |
|---|---|---|---|---|---|---|
| Qwen3.5-0.8B (March 2026) | `qwen3.5:0.8b` | 1.2 to 1.3 GB (includes vision) | 0.9 / 1.4 GB | 256K (262,144 native) [card] | Apache 2.0 [card] | IFEval 52.1 non-thinking (44.0 thinking); MMLU-Pro 29.7 / 42.3; MMLU-Redux 48.5 / 59.5; GPQA 11.9; BFCL-V4 25.3 [card]. Thinking is off by default; the card warns of thinking loops at this size and calls it fit for "prototyping, task-specific fine-tuning" |
| Qwen3-0.6B | `qwen3:0.6b` | about 0.5 GB [recall] | 0.7 / 1.1 GB | 32K [recall] | Apache 2.0 [recall] | not re-checked; thinking mode switch, send `think:false` |
| LFM2.5-350M (Liquid AI, 31 Mar 2026) | `ollama pull liquidai/lfm2.5-350m` (tags `q4_k_m` 229 MB, `q5_k_m` 260 MB, `q6_k` 293 MB, `q8_0`/`latest` 379 MB); GGUF on Hugging Face | 379 MB (q8) | 0.35 / 0.55 GB; vendor reports 81 to 434 MB peak at Q4 on devices [blog] | 32,768 in model details, the listing says 125K [page] | "LFM licence", open weights; terms not on the pages read, check before sharing the app commercially [recall: free below a revenue threshold] | IFEval 76.96, IFBench 40.69, Multi-IF 44.92, GPQA-Diamond 30.64, MMLU-Pro 20.01, BFCLv3 44.11, CaseReportBench 32.45 [blog]. Pitched for "data extraction, structured outputs, tool use"; **not for math, code, creative writing or knowledge-heavy work** [blog, page]. Recommended sampling: temperature 0.1, top_k 50, repeat penalty 1.05 [page] |
| LFM2-700M | `hf.co/LiquidAI/LFM2-700M-GGUF` (not verified; the `lfm2` Ollama page listed only 24B tags) | not verified | about 0.6 / 0.9 GB | 32K [recall] | LFM licence [recall] | not re-checked |
| Granite 4.0 350M (IBM) | `granite4:350m` (hybrid Mamba-2 variant `granite4:350m-h`) | 708 MB | 0.3 / 0.5 GB | 32K | Apache 2.0 | not published on the page; IBM positions it for tool calling and instruction following [recall] |
| Gemma 3 270M (Google) | `gemma3:270m` | 292 MB (Q8_0), 268M parameters | 0.2 / 0.35 GB | 32K, text only | Gemma Terms of Use | IFEval about 51 reported by Google [recall]; built to be fine-tuned for one task |
| SmolLM2-360M (Hugging Face) | `smollm2:360m` (also `135m`, 271 MB) | 726 MB | 0.3 / 0.5 GB | 8K | Apache 2.0 [recall] | IFEval about 41 [recall] |
| Qwen2.5-0.5B | `qwen2.5:0.5b` | about 0.4 GB [recall] | 0.6 / 0.9 GB | 32K [recall] | Apache 2.0 [recall] | weak at JSON without a grammar [recall] |
| Gemma 3 1B / Qwen3 1.7B | `gemma3:1b`, `qwen3:1.7b` | 0.8 / 1.4 GB [recall] | 1.0 / 1.4 GB | 32K | Gemma terms / Apache 2.0 | above sub-1B, kept at the end of the tiny tier as the first step up |
| Others seen in search, not evaluated | Multiverse Computing "LittleLamb 0.3B" (28 Apr 2026, title seen only) | - | - | - | - | - |

Reading the table: the newest models are not uniformly better. LFM2.5-350M follows formats better than Qwen3.5-0.8B
on IFEval (77 against 52) with less than half the memory, and it is explicitly weak at knowledge. Qwen3.5-0.8B has the
better knowledge and reasoning numbers (MMLU-Pro 30 to 42, thinking mode) but is the more likely to loop. For smallmode
this points to one split: a **format and extraction model** (LFM2.5-350M, Granite 4.0 350M) and a **content model**
(Qwen3.5-0.8B, Qwen3-0.6B). `ai/tiers.json` lists Qwen3.5-0.8B first because the explanation text is where knowledge
matters; bench decides the order. All of them are small enough to keep loaded together on an 8 GB Mac.

## 2. What the published numbers say about this app

- Every sub-1B model scores below 45 on MMLU-Pro and below 31 on GPQA-Diamond. They cannot be trusted to **know**
  things. Facts must come from the learner's passages, the course context or the research sources, and the output must
  be checked against them.
- IFEval of 41 to 77 means they follow format and length instructions part of the time. Constrained decoding (the
  Ollama `format` schema) turns that into a guarantee for the shape, not for the content.
- Tool and structured-output scores (BFCLv3 44 for LFM2.5-350M) show that picking and filling fields is within reach;
  multi-step planning (tau2-bench 18) is not. Hence micro-tasks, not one long job.
- Nothing above measures whether an explanation teaches. That needs the bench judge plus human reading.

## 3. Where a sub-1B model can match a larger one, and where it cannot

Techniques that make small models reliable on narrow tasks, with what they fix (literature from [recall], not re-checked):

| Technique | Fixes | Does not fix |
|---|---|---|
| Constrained decoding (JSON schema grammar, `format`) | invalid or truncated JSON, missing fields, wrong enum | wrong or empty content; it can also lower answer quality if the model must commit to an answer before reasoning, so a reasoning field goes before the answer where it matters |
| Decomposition (least-to-most, decomposed prompting) | long outputs drifting, forgotten requirements, one bad field spoiling the object | a step that is itself too hard |
| Grounding (retrieval of the few relevant paragraphs, not the whole course) | invented facts, numbers and citations; small context cost | a model that ignores the sources; hence the stray-number and label checks |
| Few-shot from a different topic | format, tone, length | content; the example topic is picked to share the fewest words with the section so nothing can be copied, and a copy check rejects it |
| Deterministic verification and repair | arithmetic (code computes results), duplicated or leaked options, word counts, invented citations, copied examples | semantic errors that no rule sees |
| Self-consistency (several samples, majority) | random slips in short answers, answer-key errors | a consistent wrong belief; the same model voting can repeat its own bias, so a larger model breaks splits |
| Cascade or routing (FrugalGPT style) | spending the large model only on what fails | cost if too many parts fail; measured by the fallback call count |
| Distillation and LoRA (U5) | style, house format, domain facts; the real route to parity | needs data and compute; separate workstream |
| Quantisation | memory | quality at Q4 for the smallest models drops more than for 7B, so prefer Q8 for sub-1B where RAM allows [recall] |

**Where tiny models can match larger ones here** (narrow, short, decomposed, grounded, verified):
- one step explanation of 60 to 90 words from 1 to 3 supplied paragraphs;
- key ideas, a one-sentence summary, a step title, a worked example whose result is computed by code;
- one multiple choice question whose key is verified by votes, and wrong answers written against a given right answer;
- coverage judgement for Explain-It-Back, one key idea at a time, yes or no, voted;
- field extraction and reformatting (LFM2.5-350M's stated strength).
On these the measurable properties (valid shape, grounded numbers, no copied example, correct arithmetic, plausible key)
are enforced by code, so a tiny model can reach the same pass rate as a 14B model on the same checks. That is a claim
about the checks, and bench reports exactly that.

**Where they cannot:**
- free-form long lessons with a coherent arc, good analogies and sequencing across steps (a 14B model still wins);
- choosing misconceptions that are real, and distractors that are plausible and not guessable;
- code sections: exercise, starter, solution and tests must agree and run, which tiny models fail often, so smallmode
  refuses `code` sections and the normal writer takes them;
- equations with correct LaTeX and spoken form, plots and parameterised instruments (`panel` is left empty);
- multi-step maths beyond what code evaluates; judging their own output (a tiny judge is biased towards yes);
- anything with no source and no check: they will state fluent nonsense.
The design leaves all of these to code, to a larger installed model, or to the normal writer.

## 4. The smallmode design (`backend/learnanything/ai/smallmode/`)

Same output as `SectionDrafting.draftSection`: a dict valid under `sectionDraftSchema` that passes `checkSection`
and goes through the unchanged page builder. A section of 3 steps costs about 15 short calls instead of one long one.

```
outline section --> per step:
   title (planned titles are used as they are)
   text      grounded paragraphs + one few-shot turn, checks: words, numbers, labels, topic, copy
   ideas     2 to 5 phrases, deterministic fallback from the concept names
   worked    (only when the section has numbers) 3 samples, code evaluates the expression, majority value wins,
             result and the final sentence are written by code
   check     question, then wrong answers (two calls), then 3 votes with the options rotated, key must win
             a majority; options are then shuffled by a hash of the question
 --> summary (one call, deterministic fallback), then validate + checkSection on the whole draft
```

| Micro task | Schema title | Deterministic checks (`smallmode/checks.py`) | Vote | If it fails |
|---|---|---|---|---|
| text | SmallText | 40% to 220% of the word target, no greeting, no code or JSON, not a copy of the example, mentions the step topic, no number of two digits or a decimal that is not in the sources, source labels not in the sources are removed | no | one repair round with the problems, then the fallback model for this field only |
| ideas | SmallIdeas | 2 to 5 distinct short phrases | no | concept names |
| question | SmallQuestion | not a bare number (the page contract then needs `expr`), no answer given away, short | no | retry once warmer, then the fallback model |
| wrong | SmallWrong | three distinct, none equal to the right answer, similar length, no "all of the above", a reason each | no | as question |
| pick | SmallPick | one letter | 3 votes, options rotated, majority must be the claimed key; a split goes to one vote of the fallback model | the check is dropped; at least one check per section is required, else the section fails and the normal path takes over |
| worked | SmallWorked | expression is plain arithmetic (`modules/expr.safeEval`), its numbers appear in the text | 3 samples, majority on the computed value | fallback model once, else the block is left out |
| summary | SmallSummary | 15 to 300 characters | no | first sentence of the first step |

Each micro call is `router.askJson` with `think=False`, a schema (sent as Ollama `format`), `temperature` 0.3 to 0.6
and `maxTokens` 450. The router already gives every model one repair round that shows the failed check, which is the
"check and repair" step. Grounding: `knowledge.contextFor` (course neighbourhood, glossary), the retrieved passages and
any research source text, cut per step to the most relevant 1,200 characters by word overlap (`ground.py`). Few-shot:
`examples.py` holds three topics (photosynthesis, water cycle, compound interest) and uses the one least like the section.
Fallback: only the failing micro task is re-run on the larger installed model (`MicroRunner.escalated`); the stats
(`SmallStats`) record which tasks escaped and how many calls each side made, and `draftSectionSmall` logs them as a
`smallmode` event so the owner can see the real fallback rate.

`explainCheck` (U3): `smallmode/coverage.py` `checkExplanation(runner, learnerText, keyIdeas)` asks "does the answer say
this idea" for each key idea separately, three votes each, and returns `covered`, `missing` and `unknown` lists. A
yes/no per idea is the kind of narrow judgement a 350M to 800M model can make; it does not grade correctness or find
misconceptions, and the UI should say so ("these ideas were not found").

Planner and tiers: `ai/tiers.json` has a `tiny` tier (sub-1B first, then Gemma 3 1B and Qwen3 1.7B), the role
`explainCheck` (min and prefer tiny), `tinyRoles` (the roles tiny quality may serve: section, checks, summary,
explainCheck, refineExplain) and the quality `tiny`: for those roles tiers are tried tiny, small, medium, large, so the
tiny model is the writer and a larger installed model is available as fallback (`smallmode/models.chooseSmall`).
Other roles behave as `fast`. If no tiny model is installed the role still gets the smallest larger model, and
`isTiny(tag)` tells the caller not to use smallmode then.

## 5. Risks and what to measure

1. Teaching quality is unmeasured: add 5 to 10 real sections and a larger judge (`bench/run.py --judge`), then read a
   few as a learner. Expect tiny sections to be plainer and less varied than 14B ones.
2. Fallback rate: if more than about a third of micro tasks escape, tiny mode is slower than the normal one; read the
   `smallmode` events or `bench/smallrun.py` (fallback calls column).
3. Votes from one model can share a bias; the first check is the rate at which the voted key disagrees with a 14B model
   on 50 generated questions.
4. Qwen3.5-0.8B thinking loops: smallmode sends `think:false`; if a build ignores it, set `num_predict` (already 450).
5. Time: 15 calls at about 100 to 200 tokens per second on a laptop is 10 to 30 seconds per section, comparable with one
   14B call; the planner estimate (`speedOf`) should treat tiny sections as `calls x 150 tokens`.
6. LFM licence: read the licence text before shipping it inside a product.

## 6. Commands for the owner (nothing has been downloaded)

```
ollama pull qwen3.5:0.8b                 # 1.2 to 1.3 GB, content model (text and vision build)
ollama pull qwen3:0.6b                   # about 0.5 GB
ollama pull liquidai/lfm2.5-350m         # 379 MB, format and extraction model (tags q4_k_m 229 MB, q8_0 379 MB)
ollama pull granite4:350m                # 708 MB, Apache 2.0
ollama pull gemma3:270m                  # 292 MB
ollama pull smollm2:360m                 # 726 MB
ollama pull qwen2.5:0.5b                 # about 0.4 GB
ollama pull hf.co/LiquidAI/LFM2-700M-GGUF   # optional, not verified, check the repository name first
```

## 7. Measuring

```
.venv/bin/python bench/smallrun.py --tiny qwen3.5:0.8b,liquidai/lfm2.5-350m,qwen3:0.6b,granite4:350m \
    --normal qwen2.5:14b,qwen2.5:7b --fallback qwen2.5:7b --repeats 3
```
Tasks are `bench/sectiontasks/*.json` (three sections: with passages, with numbers, without sources). For each run:
the share of deterministic checks passed (schema, `checkSection`, 2 to 4 steps, required facts, grounded numbers, worked
arithmetic, plausible check key, no copied titles), seconds per section, model calls, fallback calls, memory from
`/api/ps`. Output `bench/results/small-<date>.json` and `.md` with the gap to the best normal row. The existing
`bench/run.py` still measures single-call tasks (summary, check, tutor) for the tiny tags.

## Sources read in this session

- Ollama library: qwen3.5, gemma3:270m, granite4, lfm2, smollm2, LiquidAI/lfm2.5-350m (ollama.com)
- Qwen3.5-0.8B model card: https://huggingface.co/Qwen/Qwen3.5-0.8b
- Liquid AI, LFM2.5-350M: No Size Left Behind (31 March 2026): https://www.liquid.ai/blog/lfm2-5-350m-no-size-left-behind
