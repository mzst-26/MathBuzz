# V4 models: small local models for teaching (S7, 22 Nov 2026)

## 0. Honesty note: measured versus reported

Nothing in this document was measured on a model. This build environment has no Ollama and the rules forbid model
downloads. Every model fact below is either (a) read from an Ollama library page or a third party cheat sheet during
this session (marked **[page]**), or (b) from the author's background knowledge and not re-checked (marked
**[recall]**, treat as a hint, verify with `ollama show <tag>` and the model card before relying on it). Quality
claims about small models are vendor or community reports; none is a result of ours.
The harness in `bench/` exists so the owner can replace every guess with a measurement on the Mac. Until
`bench/results/<date>.json` exists, `ai/tiers.json` is an informed default, not a ranking.

## 1. Candidate models

RAM at Q4 is roughly `params x 0.6 GB` plus the kv cache (about 0.5 to 1 GB at 8k context) plus 0.5 GB runtime;
`ai/tiers.py` uses the same estimate as `refine/resources.py` (`needBytes`). Sizes in the Ollama column are the
download size of the default tag.

| Model | Ollama tag | Download | Context | Licence | Notes |
|---|---|---|---|---|---|
| Qwen3 0.6B / 1.7B / 4B / 8B | `qwen3:0.6b` `qwen3:1.7b` `qwen3:4b` `qwen3:8b` | about 0.5 / 1.4 / 2.6 / 5.2 GB [recall] | 32K native, 40K listed [page: "40K to 256K, varies"] | Apache 2.0 [recall] | thinking mode switch (`think:false` for speed); good at JSON for its size |
| Qwen3.5 0.8B / 2B / 4B / 9B | `qwen3.5:0.8b` `:2b` `:4b` `:9b` | 1.0 / 2.7 / 3.4 / 6.6 GB [page] | 256K [page] | Apache 2.0 (9b) [page] | newer than Qwen3; 4B is the most likely best small default |
| Gemma 4 E2B / E4B | `gemma4:e2b` `gemma4:e4b` | 4.6 to 7.5 / 6.6 to 9.5 GB [page] | 128K [page] | Apache 2.0 [page, cheat sheet] | "effective" 2.3B / 4.5B params, 5.1B / 8B with embeddings, so disk and RAM are larger than the name suggests; multimodal |
| Gemma 4 12B / 26B (MoE, 3.8B active) / 31B | `gemma4:12b` `:26b` `:31b` | 7.7 / 16 to 19 / 19 to 20 GB [page] | 256K [page] | Apache 2.0 [cheat sheet] | the 26B MoE runs at 4B speed but needs 16 GB+ RAM |
| MiniCPM5-2B | not verified | not verified | not verified | not verified | no Ollama tag found in this session; can be imported from GGUF if the owner wants it. MiniCPM licences are custom [recall], read before use |
| SmolLM3-3B | `smollm3` | about 1.9 GB [recall] | 64K, 128K with extrapolation [recall] | Apache 2.0 [recall] | fully open recipe, dual reasoning mode, good for distillation experiments |
| Phi-4-mini 3.8B | `phi4-mini` | 2.5 GB [page] | 128K [recall] | MIT [recall] | strong at maths and reasoning for size, weaker at long prose |
| Gemma 3 1B | `gemma3:1b` | about 0.8 GB [recall] | 32K [recall] | Gemma terms [recall] | only as a tiny fallback |
| Owner installed: Qwen2.5 7B / 14B | `qwen2.5:7b` `qwen2.5:14b` | 4.7 / 9.0 GB [recall] | 32K (128K with YaRN) [recall] | Apache 2.0 [recall] | solid, already local; the medium tier |
| Owner installed: Qwen2.5-Coder 32B | `qwen2.5-coder:32b` | about 20 GB [recall] | 32K [recall] | Apache 2.0 [recall] | code only; best local coder the owner has |
| Owner installed: DeepSeek-R1 70B | `deepseek-r1:70b` | about 43 GB [recall] | 128K [recall] | MIT code, Llama licence for the distilled 70B base [recall] | slow reasoning model; tiers.json limits it to the slow roles judge and research |
| Embeddings | `nomic-embed-text` `embeddinggemma` `bge-m3` `all-minilm` | 0.1 to 1.2 GB [recall] | 512 to 8K | Apache 2.0 / MIT [recall] | for the `embed` role only |

## 2. Recommendations per role

Rule: the smallest model that passes the role's checks, with a bigger one only where checks fail. Tiers are in
`ai/tiers.json` (tiny, small, medium, large); `pickModel(role, available, freeBytes, quality)` returns the first
installed tag that fits the free memory.

| Role | Min tier | Preferred | Why |
|---|---|---|---|
| summary | tiny | small | short input, short output; a 1.7B to 4B model is enough if told not to add facts |
| checks | small | small | numeric and factual checking; Phi-4-mini or Qwen3.5-4B, verify arithmetic in code, not in the model |
| section, outline, blueprint | small | medium | strict JSON plus teaching quality; use constrained decoding (section 3) so even 4B models return valid JSON, and Qwen2.5-14B for prose |
| tutor | small | medium | latency matters, stream tokens; 4B for quick answers, 14B when memory is free |
| refineExplain, refineDesign | small / medium | medium | rewriting needs more than a 4B model's judgement of its own output |
| refineCode | medium | large | `qwen2.5-coder:32b` first |
| judge | medium | large | a larger model than the writer; DeepSeek-R1 70B only if the owner accepts the wait |
| research | small | medium | query planning and source triage |
| embed | tiny | tiny | `nomic-embed-text` |

On the owner's Mac with only the installed models the picks are: tutor/section Qwen2.5-14B (or 7B when memory is
tight), code Qwen2.5-Coder-32B, judge the biggest model that fits. Adding one small model (Qwen3.5-4B) gives a fast
tier for summary, checks and quick tutor answers.

## 3. Techniques and what they mean here

- **Quantisation.** Q4_K_M keeps most quality at about a quarter of fp16 memory; Q8 is closer to full quality at half.
  Prefer Q4 for 7B and up, Q8 for 4B and under if memory allows (small models lose more from Q4) [recall].
- **Constrained decoding.** Ollama accepts a JSON schema in `format`, so the model cannot emit invalid JSON. The
  harness passes the task schema this way (`--noFormat` turns it off so the two can be compared). Schema validity
  becomes near 100 percent; content quality still needs checks.
- **Routing.** Start with the smallest tier allowed by the role; escalate when `core/schema.py` or the content
  checks fail twice. This is what `quality` (fast, balanced, best) steers.
- **Small context.** Send the section neighbourhood (S2 `contextFor`, 2400 chars), not the course. Smaller kv cache,
  faster first token, fewer distractions for 2B to 4B models.
- **Few-shot from another topic** shows the format without leaking content. **Check-and-repair loops:** validate,
  send the error list back once.
- **Keep-alive.** Short `keep_alive` for background models so they leave memory; `refine/resources.unload` exists.
- **Distillation and fine-tuning (later option).** Generate teaching examples with the 70B or 32B model, filter them
  with the deterministic checks, fine-tune a 1.7B to 4B model (LoRA, for example with MLX on the Mac) on that
  synthetic set. Needs hours of compute and a few thousand good examples; the Lovelace HPC is not available for
  this. Not part of v4. SmolLM3 and Qwen3 base models are the natural targets.
- **Pruning** (for example removing layers) is research grade and is not worth the effort next to quantisation and
  choosing a smaller model.
- **Thinking models.** Turn thinking off for fast roles (`think:false`, the harness does this and retries without
  the flag for models that reject it); strip `<think>` blocks before parsing.

## 4. Commands for the owner (nothing has been downloaded)

Run these on the Mac when ready; each is optional.

```
ollama pull qwen3.5:4b        # 3.4 GB, best candidate for the small tier
ollama pull qwen3:1.7b        # 1.4 GB, tiny tier (summary, embeddings aside)
ollama pull phi4-mini         # 2.5 GB, checks and maths
ollama pull gemma4:e4b        # 6.6 to 9.5 GB, optional second small model, multimodal
ollama pull smollm3           # about 1.9 GB, optional, for comparison
ollama pull nomic-embed-text  # small, the embed role
```

Then measure (installed models only are run; missing ones are skipped with the pull command printed):

```
python3 bench/run.py --models qwen3.5:4b,qwen3:1.7b,phi4-mini,qwen2.5:7b,qwen2.5:14b
python3 bench/run.py --models qwen2.5:7b,qwen2.5:14b --judge qwen2.5-coder:32b --repeats 3
```

Results go to `bench/results/<date>.json` (every run with every check) and `<date>.md` (the table). Memory is the
model size Ollama reports in `/api/ps` after the call. Latency is time to the first streamed content token and
tokens per second from Ollama's own `eval_count` and `eval_duration`.

## 5. About the harness

- Tasks (`bench/tasks/*.json`, one per role family): teaching explanation (`refineExplain`), summary (`summary`),
  worked example check (`checks`, population standard deviation of 2,4,4,4,5,5,7,9 is 2, computed with Python),
  JSON section draft (`section`, validated with `core/schema.py`), tutor answer (`tutor`, Bayes posterior 0.154,
  computed with Python).
- Quality is the share of deterministic checks passed: schema validity, required facts (with alternatives), word
  limits, a numeric value within tolerance, forbidden phrases. This is a floor check, not a measure of teaching
  quality; an optional `--judge` model gives a 1 to 5 score that is only as good as the judge.
- Five tasks per model is a smoke test, not a benchmark. Use `--repeats` and add tasks from real modules before
  trusting a ranking. Tests use a fake Ollama server on localhost.

## Sources read in this session

- Ollama library, gemma4: https://ollama.com/library/gemma4
- Ollama models cheat sheet (third party): https://computingforgeeks.com/ollama-models-cheat-sheet/
