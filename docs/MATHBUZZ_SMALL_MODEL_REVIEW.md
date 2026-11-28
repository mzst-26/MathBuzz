# Small-model review of the generation pipeline (28 Nov 2026)

Senior review of how MathBuzz generates courses, visuals and videos, and what was changed so the tiny local models
(Qwen3-0.6B LoRA specialists, qwen3:1.7b fallback) succeed more often. Measured on the 64 GB M-series Mac.

## How each area works

| Area | Flow | Model's job | Guard rails already there |
|---|---|---|---|
| Course (module) | `modules/blueprint.py` one JSON call for 3-10 units, then `modules/outline.py` per unit, then `modules/sections.py` per section (`ai/smallmode` splits a section into title, text, ideas, worked example, check, summary when quality is tiny) | Writes the whole plan in one call | Ollama `format` grammar, `checkBlueprint`, one repair round per model |
| Scene visuals | `orchestrator/scenes.py makeScene`: regex preconditions shrink 38 recipes, pick call (enum), fill call (per-recipe slot schema + one nearest example) | Fills slots; every number is computed in code | `recipe_validate.validateSlots`, node kit check |
| Manim | `modules/toolvisuals.py` to `tools/router.py planCall` to `tools/manim/run.py`; 12 parameterised templates | Picks a template and fills params; never writes code | Template JSON schema, `run.check` |
| Explainer videos | `orchestrator/videos/*`: plan (enum recipes and moves), scene fills, critic, deterministic `autoPlan` fallback. Uses web recipes, not Manim | Plans 3-6 scenes and fills each | `videos/check.py` heuristics, fallback |
| Specialists | `assistants/specialists.py`: keyword-matched team of up to 3, `runSpecialist` with fallback to defaults | Only the roles in `modelRoles` | Router fallback |

## What was weakest for a sub-1B model, and what changed

1. **Spoken lines failed on cosmetics.** The tiny model wrote "=", "+", "1/4", "$" or forgot the final full stop, and
   the single repair round was spent on that. Code now tidies these itself (`orchestrator/speak.py tidySay`): symbols
   become words, first letter capitalised, full stop added, placeholders kept. Over-long lists are cut, not rejected.
2. **Worked sums written as text.** "20% of 150", "3 x 4 = 12" and "{r1} ÷ 150" now become arithmetic the code can
   compute (`recipe_validate.tidyExpr`, earlier results substituted). Algebra steps (2x + 3 = 11) no longer get the
   arithmetic-only `worked-calc` recipe (`recipe_fit.algebraPattern`).
3. **Manim params were unconstrained.** With several candidate templates the grammar allowed any object as params, so
   the 0.6B model invented keys. `ToolRouter.planSchema` now sends one exact `anyOf` branch per template, so the
   grammar can only produce valid params for the template picked.
4. **Wrong algebra rendered happily.** `equationSteps` now runs a SymPy check that each step follows from the one
   before (`mathbuzz/stepcheck.py`; equations compared by solution set, expressions by simplification, prose skipped).
   The failure goes back to the model as a repair message naming the step.
5. **Repair rounds that repeat themselves.** For tiny and distilled models the retry runs at temperature 0.2 rather
   than 0 and sees only the first 1200 characters of the bad reply (`ai/router.py smallModel`).
6. **No straight line in Manim.** `functionTransform` now offers `x` and `1/x` as base functions (y = mx + c lessons).

## Measured before and after

`bench/visual_bench.py` (6 foundation steps: gradient, linear equation, fractions, percentages, quadratic roots, mean):

| Model | Valid before | Valid after | Median latency before | after |
|---|---|---|---|---|
| mathbuzz-tiny-calculus (0.6B) | 2/6 | 5/6 | 5.5 s | 4.4 s |
| qwen3:1.7b | 2/6 | 4/6 | 15.8 s | 6.2 s |

`bench/tool_bench.py` (6 Manim requests, 3 candidate templates each):

| Model | Valid, old schema | Valid, exact schema | Right template | Median latency |
|---|---|---|---|---|
| mathbuzz-tiny-calculus | 0/6 | 6/6 | 0/6 to 5/6 | 5.0 s to 1.3 s |
| qwen3:1.7b | 5/6 | 6/6 | 5/6 to 6/6 | 2.3 s to 2.2 s |

Raw rows: `bench/results/visual_*.json`, `bench/results/tool_params.json`. Six steps is a small sample: treat the numbers
as direction, not precision.

## Recommended next (not done today)

- Make the tiny-to-1.7B fallback real: `qwen3:1.7b` sits in the `tiny` tier in `ai/tiers.json`, so smallmode
  throws it away as a fallback, and `mathbuzz-tiny-*` is not listed at all.
- Break the blueprint into smaller calls (unit titles first, then concepts per unit), with one worked example each.
- Specialists only own `tutor` and `summary` roles in their profiles, so module sections are written by the default
  model even though the panel credits the specialist.
- Add school-maths recipes: number line, fraction bar, bar model for ratio and percentages, coordinate grid,
  angles and Pythagoras, transformations on a grid, bar and pie charts.
- The edit call in `modules/creator.py` has no range check on unit and goal numbers.
