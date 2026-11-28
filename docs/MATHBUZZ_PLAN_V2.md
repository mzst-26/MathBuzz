# MathBuzz plan v2 (28 Nov, 14:45): fixed basics + Learn Anything pipeline with subject specialists

- Maths basics: the fixed MathBuzz course (diagnostic, path, slider lessons, tests) stays as it is.
- Everything else: Learn Anything's own goal → module → units pipeline (visuals, video, study mode), scoped to maths.
- Specialists: one sub-1B model per maths subject (algebra, calculus, linear algebra, statistics, trigonometry),
  each a LoRA on Qwen3-0.6B trained with MLX through `distill/`, served by Ollama as `mathbuzz-tiny-<subject>`.
  A module about several subjects gets several specialists; each unit goes to the best-matching one, and a failed
  validation falls back to qwen3:1.7b. The learner can expand a "Specialists" panel to see who did what.

| # | Task | Owner | Status |
|---|------|-------|--------|
| 1 | "Learn any maths topic" creates a Learn Anything module, maths scope | sonnet | in progress |
| 2 | Five maths specialist profiles (extend maths.json) with `model` field | haiku | in progress |
| 3 | Route each profile's roles to its tiny model, blend up to 3, fallback, collaboration log + API | sonnet | in progress |
| 4 | Expandable collaboration panel (dashboard + unit), live while generating | sonnet | in progress |
| 5 | Distill and train the subject models, export to Ollama, measure vs qwen3:1.7b | sonnet | in progress |
| 6 | Integrate, generate one multi-subject module end to end in the browser, measure, push | orchestrator | |
