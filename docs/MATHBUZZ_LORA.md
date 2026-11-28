# MathBuzz hint LoRA experiment (functions family)

One tiny specialist LoRA adapter on `Qwen/Qwen3-0.6B` (mlx-lm, Apple Silicon) for one-sentence Socratic hints on the skills
`functions`, `straight-lines`, `linear-equations`, `quadratics`. Compared with the untouched base model and with the current
production model `qwen3:1.7b` (Ollama). Date: 2026-11-28. Nothing in `backend/` or `web/` was changed; weights are not committed.

## Data
- 20 questions from `skills.json` (5 per skill), 10 hand-written plausible wrong answers each (sign errors, off-by-one, wrong operation, unsimplified).
- Teacher `qwen2.5:14b` (Ollama, same system prompt as `hint.py`) asked 800 times (4 temperatures x 10 wrong answers x 20 questions). Kept only replies that pass the production `leaks()` check and are one sentence, de-duplicated: 289 kept.
- Split by question, no overlap: 14 train questions (235 rows), 2 valid questions (20 rows), 4 test questions (34 rows: `linear-equations-4`, `straight-lines-5`, `quadratics-3` x10 and `functions-3` x4).
- Caveat: `functions-3` (answer -8) yielded only 4 teacher rows because the leak filter rejected most replies, so the test set is 34 rows rather than 40, and only 4 held-out questions. Train rows are multiple teacher samples per question/wrong answer, so they are less diverse than 235 suggests.

## Training
`mlx_lm.lora`, 300 iters, batch 4, lr 1e-4, default rank/layers (0.484% trainable, 2.88M of 596M params), steps-per-eval 100.
- Train time: 99 s wall. Peak memory: 3.69 GB (peak footprint; 1.59 GB max RSS).
- Val loss: 4.12 at iter 1, 0.571 at iter 100, 0.699 at 200, 0.760 at 300. Train loss kept falling (0.079), so it overfits after about 100 iterations; the 300-iter adapter was kept as specified (not the best checkpoint). Fewer iters would likely be better.

## Results (34 held-out rows, max 80 tokens, thinking off, median latency after one warm-up call)
| metric | Qwen3-0.6B base | base + LoRA | qwen3:1.7b (Ollama, production) |
|---|---|---|---|
| leak rate, production `leaks()` check | 41.2% | 26.5% | 11.8% |
| leak rate ignoring formulas echoed from the question | 29.4% | 0% | 0% |
| one-sentence rate | 41.2% | 100% | 100% |
| mentions skill concept (keyword list) | 61.8% | 79.4% | 70.6% |
| median latency | 198 ms | 262 ms | 153 ms |
| distinct hints out of 34 | 20 | 10 | 20 |

The strict `leaks()` number counts a hint that restates the question (e.g. "\(5x - 4 = 2x + 11\)") as a leak because the answer `5` appears in `5x`. That is a false positive in the production check for these items, which is why the second row strips `$...$` / `\(...\)` before checking. Both rows are reported; the first is the pass/fail one under the stated criteria.

## Conclusion
Not good enough to ship. Criteria: 0 leaks, >=90% one sentence, >=80% concept mention, median < 1 s.
- The adapter fixes the format problem (41% to 100% one sentence) and removes true leaks, and it is fast (262 ms), so latency is fine.
- It fails the 0-leak criterion as measured (26.5%, all from echoing `5x`), and concept mention is 79.4%, just under 80%.
- Worse, it collapsed to 10 distinct hints for 34 inputs: on a held-out question it gives the same generic hint for every wrong answer, so it ignores what the student actually wrote. qwen3:1.7b is also 1 sentence/0 true leaks, produces varied hints, and is faster here (153 ms, already warm in Ollama). The adapter therefore does not beat the model already in production.
- Test set is small (34 rows, 4 questions), so differences of a few rows are noise. Next steps if continued: more questions (the 20-question pool is the bottleneck, not rows), a leak check that ignores question echoes, early stopping near iter 100, and a hint-quality judge rather than keywords.

## Reproduce
```
uv venv distill/mathbuzz/.venv --python 3.12
uv pip install --python distill/mathbuzz/.venv/bin/python mlx-lm httpx psutil
cd distill/mathbuzz
../../.venv/bin/python build_data.py          # needs Ollama with qwen2.5:14b; ~20 min; writes train/valid/test.jsonl
.venv/bin/python -m mlx_lm lora --model Qwen/Qwen3-0.6B --train --data . --adapter-path adapters \
  --iters 300 --batch-size 4 --learning-rate 1e-4 --steps-per-eval 100 --val-batches 5
for m in base lora ollama; do .venv/bin/python evaluate.py $m; done   # needs Ollama with qwen3:1.7b for the last one
```
Files: `distill/mathbuzz/{common,build_data,evaluate}.py`, data `*.jsonl`, `results_*.json` (per-row hints, gitignored), `train.log`. Adapters and `.venv` are gitignored.
