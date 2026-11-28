Third-party runtimes for the local natural voice, loaded only by web/public/voice/worker.mjs (never part of the
main bundle). Copied, unchanged, from the user's Study Hub (site/vendor/), which pinned them.

- ort/ — onnxruntime-web 1.31.1 (Microsoft, MIT licence: ort/LICENSE). Files: ort.webgpu.min.mjs and
  ort-wasm-simd-threaded.asyncify.mjs/.wasm (WebGPU + WebAssembly CPU).
- phonemizer/ — phonemizer.js 1.2.1 (npm "phonemizer", Apache-2.0 wrapper: phonemizer/LICENSE). It embeds a
  WebAssembly build of espeak-ng and its English data. espeak-ng itself is GPL-3.0-or-later upstream: check
  that licence before redistributing Learn Anything with this file (running it locally is unaffected).
- excalidraw/fonts/ — the hand drawn and UI fonts shipped in @excalidraw/excalidraw 0.18.1
  (dist/prod/fonts, copied unchanged; the 13 MB Xiaolai CJK font is left out). The Excalidraw renderer sets
  window.EXCALIDRAW_ASSET_PATH to /vendor/excalidraw/ so these load locally instead of from esm.sh. Font
  licences: Excalifont, Virgil, Comic Shanns, Nunito, Lilita One, Assistant, Cascadia Code and Liberation Sans are
  all SIL Open Font License 1.1 (as listed by the Excalidraw project).
