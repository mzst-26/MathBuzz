# V5 distillation: task specific specialists for sub-1B models (U5, 22 Nov 2026)

## 0. Honesty note

Nothing here was trained or measured. This environment has no GPU, no MLX, no model weights and the rules forbid
downloads, so every pipeline step is tested only with fakes (`backend/tests/test_distill*.py`). Facts are marked
**[page]** (read during this session: the MLX-LM `LORA.md` and the llama.cpp `llama-quantize` README) or **[recall]**
(background knowledge, verify with `--help` and the model card). Times are estimates from stated assumptions.
The first real run is a smoke test; the numbers in section 5 become real only after the owner runs it.

## 1. What was looked at

| Topic | Finding |
|---|---|
| Synthetic data from a teacher | Sequence level distillation: fine tune the small model on text the larger model wrote for the same prompt. Works well for narrow, structured tasks (JSON of a fixed shape, one answer style) [recall]. Logit distillation needs the teacher's token probabilities and the same tokenizer; Ollama does not give those, so it is out. |
| Filtering | Rejection sampling: generate more than needed, keep only replies that pass automatic checks. Our app already has the checks (JSON schema, `checkSection`, `fixOutline`, the key idea scoring of the explain check), so the filter reuses them. Quality of the checks bounds quality of the student. |
| LoRA or full fine tuning | A 0.5B model in bf16 is 1 GB, so full fine tuning fits in 16 GB, but LoRA (rank 16 on the top 16 layers) is lighter, forgets less and needs only an adapter of a few MB per role [recall]. Chosen: LoRA. Full tuning stays available in MLX through `fine_tune_type: full` [page]. |
| MLX-LM on Apple Silicon | `mlx_lm.lora --model --train --data <folder> --iters`, YAML config via `--config`, `--resume-adapter-file`, `--mask-prompt` (loss on the answer only, chat and completion data), `--grad-checkpoint`, `--num-layers` (default 16), `--batch-size` (default 4), `--adapter-path`. Data is `train.jsonl` and optional `valid.jsonl` with `{"messages": [...]}` lines. A quantised base triggers QLoRA [page]. Only speed figure on the page: about 250 tokens/s for a 7B model on an M1 Max with 32 GB [page]. Learning rate and the LoRA rank, scale and dropout are config keys (`learning_rate`, `lora_parameters`) [recall]. |
| MLX fuse | `mlx_lm.fuse --model --adapter-path` merges the adapter. Its `--export-gguf` path is limited to Mistral, Mixtral and Llama style models in fp16 [page], so it is not used. Our route: fuse to a Hugging Face folder (`--save-path`, name to verify with `--help` [recall]) and convert with llama.cpp. |
| PEFT, TRL, Unsloth on CUDA | PEFT plus the plain `transformers.Trainer` needs the fewest moving parts. TRL `SFTTrainer` adds chat helpers; Unsloth is faster and uses less memory on one GPU but is an extra dependency [recall]. Chosen: PEFT and Trainer with prompt masking written by hand (`distill/peftTrain.py`), merge with `merge_and_unload` (`distill/peftMerge.py`). |
| Merging | Merge in 16 bit (W plus scaled B times A), then quantise. Never merge into an already quantised model, the rounding error is kept. |
| llama.cpp GGUF | `python convert_hf_to_gguf.py <hf folder> --outfile x-f16.gguf --outtype f16`, then `llama-quantize x-f16.gguf x-Q4_K_M.gguf Q4_K_M` [page]. Q4_K_M is 4.89 bits per weight, Q8_0 is 8.50, f16 is 16.0; Q8_0 is about 1.7 times the size of Q4_K_M and slower [page]. For a 0.5B model Q4_K_M is about 0.4 GB and Q8_0 about 0.55 GB. Small models lose more from 4 bit than large ones, so `evaluate` compares and the owner can keep Q8_0 (`export.keep` in the config). |
| Ollama import | A Modelfile with `FROM ./file.gguf`, a `TEMPLATE` for the chat format, `PARAMETER stop ...` and `PARAMETER temperature` / `num_ctx`, then `ollama create <name> -f Modelfile` [recall]. A GGUF import needs the template written out, so `export.py` writes the ChatML template of the Qwen family. Ollama can also import a safetensors folder and quantise with `ollama create -q q4_K_M` [recall]: a fallback if the llama.cpp route gives trouble. |

## 2. Chosen approach

- **Five specialists**, one LoRA per role: `outline`, `section`, `explain`, `tutor`, `summary`. Each becomes the Ollama
  model `learnanything-tiny-<role>`. One narrow job per model is the best case for a 0.5B model and each file is
  only about 0.4 GB. A single multi task model is possible later by merging the data folders.
- **Base**: `Qwen/Qwen2.5-0.5B-Instruct` (about 0.5B parameters, Apache 2.0 [recall], plain ChatML template). Config
  alternatives: `Qwen/Qwen3-0.6B` and a 0.8B Qwen3.5 base. Qwen3 chat templates insert thinking tags, so before
  switching, make the Modelfile template match the template used in training.
- **Teacher**: the owner's larger local model (default `qwen2.5:14b`) called through Ollama with the app's own prompt
  builders and JSON schemas (`outlineMessages`, `sectionMessages`, `checkMessages`, `systemPrompt`, `summaryMessages`)
  and the router's schema hint, so the teacher does exactly the job the app asks of it.
- **Student prompt format**: the app prompts carry long teaching rules (about 4,500 characters) and the compact section
  schema is about 13,000 characters. A tiny model with an 8k context should not spend that on every call, and the
  weights learn the rules. So the student gets a short system text, the same user message as the app, and no schema
  hint; Ollama's `format` field still constrains the output. The coordinator wires the same format into the router
  for `learnanything-tiny-*` models (section 7).
- **Data**: 43 topics over 16 subjects in `distill/topics.txt`, each with concepts and a typical wrong belief.
  Outlines feed sections; sections feed explanation check examples (a teacher written learner explanation in three
  qualities, labelled by intention); tutor questions come from templates including wrong belief questions; summaries
  are written from a teacher passage. Half of the section calls get that passage as a fenced source so the student
  also learns to cite `[p. N]`.
- **Filter**: every example must pass the same deterministic checks that guard the app, plus role checks:
  schema validity, `checkSection` and `fixOutline`, python code compiles, cheatsheet and quiz sections present, the
  explain verdict equals the intended quality and agrees with the key idea score (`reconcile`), tutor answers have
  40 to 320 words, end with a next step, correct a stated wrong belief, cite nothing that was not given, summaries
  have 3 to 5 sentences and stay with their source. Then exact and near duplicate removal (bottom k sketch of word
  four grams) and a split by topic so held out topics never appear in training.
- **Training**: LoRA, rank 16, scale 20, learning rate 1e-4, 16 layers, 2 epochs, loss on the answer only
  (`mask_prompt`), gradient checkpointing, max sequence 1,536 to 4,096 tokens by role, checkpoint every 100 steps.
  Resumable: a rerun continues from the latest checkpoint and a finished role is skipped.
- **Export**: fuse in 16 bit, GGUF f16, Q4_K_M and Q8_0, Modelfile, `ollama create` only with `--create`.
- **Evaluation**: `bench/` tasks for the student, the base model and the teacher, plus the pass rate of the held out
  examples under the same checks, written to `distill/reports/<date>/report.md`.

## 3. What this does and does not promise

Fine tuning makes a 0.5B model reliable at the exact shapes it was trained on (valid JSON, the step and check
structure, the tutor voice). It does not give it a 14B model's knowledge: facts outside the training topics will
still be wrong more often, and the app's grounding in the learner's own sources matters more for a small model.
The report shows student against base and teacher so the gain is measured, not claimed.

## 4. Machine and disk

Apple Silicon laptop with 16 GB: everything fits. Teacher (14B Q4, about 9 GB) and training do not run at the same
time. Disk: about 1 GB base model download, about 2.8 GB per role for the fused, f16 and quantised files while
exporting (delete `fused` and the f16 file afterwards, the quantised files stay), so about 15 GB at the peak for five
roles and about 4 GB left afterwards.

## 5. Expected compute time (estimates, not measurements)

| Step | Assumption | Estimate |
|---|---|---|
| generate, default config (43 topics) | about 650,000 teacher output tokens, 14B at about 15 tokens/s [recall for an M-series laptop] | about 12 hours; with `qwen2.5:7b` at about 30 tokens/s about 6 hours. It resumes, run it overnight in pieces with `--roles`. `generate --dryRun` prints the live estimate. |
| filter | pure Python | under a minute |
| train, per role | tokens/s of 1,200 for a 0.5B model with checkpointing (the one published figure is 250 tokens/s for a 7B model on an M1 Max [page]; a 14 times smaller model should be several times faster, 1,200 is a cautious guess) | section about 90 kept examples of about 3,000 tokens, 2 epochs: about 8 minutes; with `--scale 3` (about 500 examples) about 45 minutes. All five roles together about 1 to 1.5 hours on the default data, up to about 3 hours with three times the data. `train --dryRun` prints it from the real token counts. |
| export, per role | fuse and convert about 1 minute each, quantise seconds | about 3 to 5 minutes per role |
| evaluate | 20 held out examples per role on three models, the teacher is slowest | about 20 to 40 minutes |

Counts matter more than hours: after filtering expect roughly 40 to 60 percent of generated examples to survive, so
the default data gives only about 90 section and 100 outline examples. That is enough to teach the format, not
enough for the best quality. For a real run use `--scale 3` or longer topic lists (the topic file is plain text).

## 6. Risks

1. **Small data.** A few hundred examples teach shape and style, not new knowledge. Overfitting shows as perfect held
   out pass rates on the shapes but dull text; read about 20 replies per role before trusting a number.
2. **Teacher quality and licence.** The student inherits the teacher's mistakes (the checks catch structure, code
   that does not compile, key idea mismatches, but not subtle factual errors; the worked number `expr` is not
   recomputed here). Check the teacher's licence allows training another model on its outputs (Qwen: yes [recall];
   Llama and Gemma terms differ).
3. **Goodhart.** A student tuned to pass our checks can pass them and still teach poorly. The report keeps the
   `bench/` judge option (`--judge` through `bench/run.py`) for a human or larger model grade.
4. **Template mismatch.** If the Modelfile template differs from the training template the model degrades quietly.
   Keep base and `base.template` aligned (ChatML for the Qwen family only) and test one reply by hand after
   `ollama create`.
5. **Tool versions.** MLX-LM flag names (`--save-path`, `learning_rate`, `lora_parameters`) and the llama.cpp converter
   (it must match the architecture; clone a recent release and `pip install -r requirements.txt`) change between
   releases. The steps print each command before running it and every command is in `distill/config.json` or
   `export.py` so a flag can be corrected in one place. The PEFT path (`peftTrain.py`, `peftMerge.py`) is the least
   tested: only its encoding function runs here; the training and merge code has never been executed.
6. **Prompt drift.** The training prompts are built from the app's code at generate time. If the app prompts change,
   regenerate. A test guards only the router schema hint text.
7. **Quantisation loss.** Q4_K_M may cost quality on a 0.5B model; `export.quants` builds Q8_0 too and `keep` picks
   which one the Modelfile uses.
8. **Sections trained mostly without real sources.** Half of the section examples use a teacher written passage, not
   a real lecture file. Citation behaviour with real retrieval needs a second round of data from real documents.
9. **Privacy.** Everything stays on the owner's machine; no data is sent anywhere; no learner data is used (topics
   and the learner explanations are synthetic).

## 7. For the coordinator (summary, details in `docs/tasks/U5.md`)

Router: for a model named `learnanything-tiny-<role>` build messages with `distill/prompts.py studentMessages` (or
move its short system texts into `ai/`), skip the schema hint and keep the `format` constraint. After the owner's
report, add the models to `ai/tiers.json` (tier tiny, roles outline, section, refineExplain or explainCheck, tutor,
summary).
