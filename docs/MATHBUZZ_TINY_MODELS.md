# MathBuzz tiny maths models (measured, small run)

Pipeline: `distill/generate.py` (teacher qwen3.5:4b, schema valid on the smoke test) -> `replyChecks` filter -> MLX LoRA on
Qwen/Qwen3-0.6B -> `export.py` (GGUF Q4_K_M, 383 MB) -> `ollama create`. Config: `distill/mathbuzz.subjects.config.json`
(subject wrapper: `distill/mathbuzz_subjects.py`, topics: `distill/maths_topics/<subject>.txt`, `maths_topics.txt`).
Scope was changed mid run to one model per subject. Mixed role data: tutor answers and document summaries only. Outline,
section and explain data were NOT generated (the outline -> section -> explain chain was too slow for the time budget,
the app falls back to the larger model for them). Generated data is gitignored (`distill/mathbuzz-*`).

| subject | status | topics | examples kept (train / held out) | train time | size | student valid | qwen3:1.7b valid | tokens/s student vs 1.7b | good enough? |
|---|---|---|---|---|---|---|---|---|---|
| linear-algebra | trained, exported, registered | 5 | 14 (11 / 3) | ~30 s, 3 epochs | 383 MB | 3/3 (100%) | 3/3 | 235 vs 144 (1.6x) | No: too few held out prompts to trust; speedup under 2x |
| calculus | trained, exported, registered | 5 | 25 (20 / 5) | ~33 s, 3 epochs | 383 MB | 4/5 (80%) | 5/5 | 230 vs 145 (1.6x) | No: 80% valid, under the 90% bar, 1.6x not 2x |
| statistics | trained, exported, registered | 5 (3 used) | 16 (13 / 3) | ~20 s, 3 epochs | 383 MB | 1/3 (33%) | 3/3 | 105 vs 74 (1.4x) | No: 33% valid, only 16 examples |
| algebra | trained, exported, registered | 5 | 10 (8 / 2) | ~20 s, 3 epochs | 383 MB | 2/2 (100%) | 2/2 | 74 vs 74 (1.0x) | No: 2 held out prompts, no speedup measured |
| trigonometry | trained, exported, registered | 3 | 14 (9 / 5) | ~20 s, 3 epochs | 383 MB | 3/5 (60%) | 4/5 | 102 vs 59 (1.7x) | No: 60% valid, under the 90% bar |
| geometry | trained, exported, registered | 5 (2 to 3 used) | 15 (13 / 2) | ~20 s, 3 epochs | 383 MB | 2/2 (100%) | 1/2 | 63 vs 42 (1.5x) | No: 2 held out prompts only (one split off the training topic), 15 examples |

Statistics and geometry were retrained once more after about 5 extra minutes of generation (12 to 16 and 9 to 15 kept); the rows above are the final ones. Second run (statistics, algebra, trigonometry, geometry): teacher generation was the bottleneck. With four subjects generated
in parallel on one GPU the teacher managed about 2 calls per minute per subject, so at the 15:57 cutoff only 2 to 3 topics
per subject had data and the kept counts (9 to 14) did NOT reach the 25 target. Raw data lives in
`distill/mathbuzz-subj-raw/<subject>/` (generated with `--topics distill/maths_topics/<subject>.txt`, a per subject copy of
the config with tutor 6 to 9 and summary 3 to 4 calls per topic); `build` reads it when present. Geometry topics were added
in `distill/maths_topics/geometry.txt`. Tokens per second in this run were measured while the machine was shared, so the
speed column is noisy.

Validity is the deterministic `replyChecks` pass rate (schema, tutor rules, summary grounding) on held out prompts from a
topic unseen in training (3 and 5 prompts, so one prompt is 20 to 33 points: treat as indicative only). The eval score
column the brief asked for is the same pass rate; no separate judge was run. Teacher raw yield was about 50% (rejections:
tutor answer not ending with a question or next step, citing an absent source; summaries not staying with the source or
wrong sentence count).

Things learned:
- First training run (lr 2e-4, LoRA scale 20, 4 epochs) produced garbage (0% valid). Fixed with lr 5e-5, scale 10, 3 epochs.
- Qwen3's chat template trains replies after an empty think block, so the Modelfile template prefills
  `<think>\n\n</think>\n\n` (patched in `mathbuzz_subjects.py`; the stock `export.py` ChatML template would mismatch).
- Speed gain is 1.6x over qwen3:1.7b, short of the 2x target; Ollama overhead dominates at this size.
- Data volume is tiny (11 and 20 training examples). More teacher data per subject is the first thing to scale.

Ollama models: `mathbuzz-tiny-linear-algebra`, `mathbuzz-tiny-calculus`, `mathbuzz-tiny-statistics`, `mathbuzz-tiny-algebra`, `mathbuzz-tiny-trigonometry`, `mathbuzz-tiny-geometry` (see `ollama list | grep mathbuzz-tiny`).
