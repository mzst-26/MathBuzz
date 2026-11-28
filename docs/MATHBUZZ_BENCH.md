# MathBuzz hint benchmark

What good means: median latency < 3 s, 0 answer leaks, hint mentions the relevant concept.

Run: `.venv/bin/python bench/mathbuzz_hint_bench.py` (local Ollama, 10 requests over 5 sample wrong answers, English).
Result: median 264 ms, max 2494 ms (first call, model load), 0 leaks, 10/10 from the model. Concepts (common denominator, isolate x, sign of a negative, two numbers that multiply/add, exponents) were relevant in all 10. Quality note: the first fractions hint named the wrong pair of numbers, so keep the canned fallback and a human glance on hints.

```
fractions-1          qwen3:1.7b   model     2494 ms leak=False | What is the common denominator for 2 and 4?
linear-equations-3   qwen3:1.7b   model      267 ms leak=False | Try subtracting 5 from both sides to isolate the term with x.
negatives-4          qwen3:1.7b   model      223 ms leak=False | What is the correct sign when subtracting a negative number?
quadratics-2         qwen3:1.7b   model      442 ms leak=False | What if you consider the coefficients of the quadratic and see if there's a pair of numbers that multiply to 6 and add to 5?
indices-3            qwen3:1.7b   model      218 ms leak=False | Try simplifying the exponents first before dividing.
fractions-1          qwen3:1.7b   model      199 ms leak=False | What if you find a common denominator before adding?
linear-equations-3   qwen3:1.7b   model      260 ms leak=False | Try subtracting 5 from both sides to isolate the term with x.
negatives-4          qwen3:1.7b   model      271 ms leak=False | What is the correct sign of the result when subtracting a negative number?
quadratics-2         qwen3:1.7b   model      322 ms leak=False | What if you try to find two numbers that multiply to 6 and add to 5?
indices-3            qwen3:1.7b   model      237 ms leak=False | Try simplifying the exponents first before dividing.

model=qwen3:1.7b median=263.5 ms max=2494 ms leaks=0 model_source=10/10
```
