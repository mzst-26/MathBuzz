# distill: task specific tiny models for Learn Anything

Turns the owner's larger local model (the teacher) into five small specialists (the students), one per role, as
Ollama models `learnanything-tiny-outline`, `-section`, `-explain`, `-tutor` and `-summary`. Background, choices and
risks: `docs/research/V5_DISTILL.md`. Nothing here downloads a model by itself; the real run happens on the owner's
machine.

```
topics.txt -> generate -> data/raw -> filter -> data/<role>/{train,valid}.jsonl -> train -> work/<role>/adapters
          -> export -> work/<role>/gguf + Modelfile -> ollama create -> evaluate -> reports/<date>/report.md
```

Every step takes `--config distill/config.json`, `--roles a,b` (default all of outline, section, explain, tutor,
summary) and `--dryRun` (print what would happen, write and run nothing). Run them from the project root with the
app's Python (`.venv/bin/python`) so the backend imports work. Only the standard library is needed, except `train` and
`export` which call external tools.

## Steps

1. **generate** `python3 distill/generate.py [--limit N] [--scale 2] [--topics file] [--fake]`
   Asks the teacher (config `teacher.model`, default `qwen2.5:14b`, Ollama at `teacher.url`) through the app's own
   prompt builders and schemas. Writes `data/raw/<role>.jsonl` (teacher prompt, student prompt, reply, metadata).
   Finished calls are kept: a rerun skips them (stop and start at will). `--fake` uses the app's fake model runtime
   and is only for trying the pipeline. `outline` is needed for `section`, and `section` for `explain`; asking for a
   later role adds the earlier ones. `--dryRun` prints the number of calls and an hours estimate.
2. **filter** `python3 distill/filter.py`
   Keeps replies that pass `replyChecks.py` (schema, the app's section and outline checks, python code compiles,
   explain verdict agrees with the intended quality and the key idea score, tutor and summary rules), drops exact and
   near duplicates, drops examples longer than the training limit, then splits by topic (`filter.validFraction`).
   Writes `data/<role>/train.jsonl`, `valid.jsonl`, `valid.meta.jsonl`, `stats.json` and `data/rejected/<role>.jsonl`
   with the reason for every rejection. Read the rejection counts, they say how good the teacher is.
3. **train** `python3 distill/train.py [--engine mlx|peft] [--base HF_MODEL] [--fresh]`
   Detects the engine: MLX-LM LoRA on an Apple Silicon Mac, otherwise PEFT (`peftTrain.py`, needs torch,
   transformers, peft). Settings are in `config.json` section `train`. Resumable: an interrupted role continues from its
   last checkpoint, a finished role is skipped until `--fresh`. Prints steps and a time estimate per role.
4. **export** `python3 distill/export.py [--create]`
   Fuses the adapter in 16 bit, converts to GGUF with llama.cpp (`export.llamaCppDir`), quantises (Q4_K_M and Q8_0),
   writes `work/<role>/Modelfile` (ChatML template, stop tokens) and prints `ollama create`. With `--create` it
   also runs `ollama create learnanything-tiny-<role>`.
5. **evaluate** `python3 distill/evaluate.py [--heldOut 20] [--skipBench]`
   For each role compares the student, the base model (`base.ollama`) and the teacher on the held out examples (the
   same checks as `filter`) and on the `bench/` tasks. Writes `reports/<date>/report.md`.

## Checks before the real run

- `python3 distill/generate.py --dryRun` and the same for the other steps show every command.
- Tests (tiny fakes, no downloads): `cd backend && ../.venv/bin/python -m unittest discover -s tests -t tests -p "test_distill*.py"`.

## Files

`config.json` all settings; `topics.txt` the topic list (one line per unit, see the header); `common.py` paths and
helpers; `topics.py` topic parser; `prompts.py` teacher prompts from the app builders and the student format;
`teacher.py` Ollama teacher and the fake one; `replyChecks.py` deterministic checks; `generate.py`, `filter.py`,
`train.py`, `peftTrain.py`, `peftMerge.py`, `export.py`, `evaluate.py` the steps. Generated folders: `data/`, `work/`,
`reports/`.
