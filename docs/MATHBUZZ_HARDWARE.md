# MathBuzz hardware use

`backend/learnanything/mathbuzz/hardware.py` detects once (cached) the GPU (`metal`, `cuda`, `rocm`, `vulkan` or `none`), its name, memory (unified memory on Apple Silicon), CPU cores and RAM. `GET /api/mathbuzz/hardware` returns it plus Ollama's `/api/ps` view (share of each loaded model in GPU memory); the Installs page shows it in a "This computer" card.

`guard.modelOptions()` with a GPU: `num_gpu: 999` (all layers; Ollama clamps to the model's layer count, confirmed by `/api/ps` showing 100% in GPU memory), `num_thread` = physical cores - 1. Without a GPU: half the cores. The RAM floor and load backoff are unchanged. `specialists.py` builds no options of its own, so nothing changed there.

Manim CE renders on the CPU (Cairo). `tools/manim/render.sh` only prints a note when ffmpeg lists `h264_videotoolbox` or `h264_nvenc`. This Mac's Homebrew ffmpeg lists neither, so no note.

## Measurements (Apple M1 Max, 10 cores, 64 GB unified, hint prompt, 80 tokens max, warm model, mean)

| model | runs | (a) Ollama defaults | (b) new options | (c) forced CPU (`num_gpu: 0`) |
|---|---|---|---|---|
| qwen3:1.7b | 10 | 68.9 tok/s, 0.36 s | 87.6 tok/s, 0.27 s | 40.0 tok/s, 0.71 s |
| mathbuzz-tiny-calculus | 5 | 125.0 tok/s, 0.65 s | 108.8 tok/s, 0.80 s | 119.7 tok/s, 0.64 s |

`/api/ps` showed 100% of the model in GPU memory for (a) and (b), 0% for (c).

Conclusion: Ollama already used Metal by default, so the new options are not a real win over before (about +27% on qwen3:1.7b, about -13% on the 396 MB tiny model, both within run-to-run noise at n=5 to 10); the real speed-up is against CPU only (about 2x on qwen3:1.7b). The tiny model is so small that CPU is as fast as GPU.
