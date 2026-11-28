/* Ported from the Study Hub (site/assets/js/voice/worker.mjs, the user's own project), adapted for Learn Anything:
   same-origin paths (/vendor, /models/kokoro), a 'warm' message, and timings for the main thread.
   Voice worker: runs Kokoro-82M off the main thread. Started lazily by web/src/lib/voice.ts the first time the
   student uses the natural voice, and terminated after a few idle minutes (frees the ~300 MB the session holds).
   Messages in:
     {type:'load'}                          → {type:'ready', backend, threads, ms} | {type:'error', msg}
     {type:'say', id, text, voice, speed}   → {type:'audio', id, audio(Float32Array, 24 kHz), ms} | {type:'error', id, msg}
     {type:'cancel'}                        → drops queued jobs (the running one finishes and is ignored)
   Files (same origin): /models/kokoro/model.onnx, /models/kokoro/voices/<name>.bin, /voice/vocab.json,
   /vendor/ort (onnxruntime-web 1.31.1, MIT), /vendor/phonemizer. Nothing is fetched from another origin. */
import * as ort from '../vendor/ort/ort.webgpu.min.mjs';
import { toPhonemes, toIds, synth } from './kokoro.mjs';

const ROOT = new URL('../', import.meta.url);
ort.env.wasm.wasmPaths = new URL('vendor/ort/', ROOT).href;
// Threads need SharedArrayBuffer, i.e. a cross-origin-isolated page (COOP + COEP). Otherwise one thread.
const cores = navigator.hardwareConcurrency || 4;
ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.max(1, Math.min(4, cores - 1)) : 1; // leave a core for the page
ort.env.wasm.proxy = false;
ort.env.logLevel = 'error';

let session = null, vocab = null, backend = '', loading = null;
const styles = new Map();
const jobs = [];
let busy = false;

async function load() {
  if (session) return;
  if (loading) return loading;
  loading = (async () => {
    const vr = await fetch(new URL('voice/vocab.json', ROOT));
    if (!vr.ok) throw new Error('vocab.json missing');
    vocab = await vr.json();
    const mr = await fetch(new URL('models/kokoro/model.onnx', ROOT));
    if (!mr.ok) throw new Error('voice model not installed (HTTP ' + mr.status + ')');
    const model = new Uint8Array(await mr.arrayBuffer());
    const tries = [];
    if (self.navigator && navigator.gpu) tries.push('webgpu');
    tries.push('wasm');
    let lastErr;
    for (const ep of tries) {
      try { session = await ort.InferenceSession.create(model, { executionProviders: [ep], graphOptimizationLevel: 'all' }); backend = ep; break; }
      catch (e) { lastErr = new Error(ep + ': ' + (e && e.message || e) + (lastErr ? ' | ' + lastErr.message : '')); }
    }
    if (!session) throw lastErr || new Error('no backend');
  })();
  try { await loading; } catch (e) { loading = null; throw e; }
}

async function style(name) {
  if (!/^[ab][fm]_[a-z]+$/.test(name)) name = 'bf_emma';
  if (!styles.has(name)) {
    const r = await fetch(new URL(`models/kokoro/voices/${name}.bin`, ROOT));
    if (!r.ok) throw new Error('voice file missing: ' + name);
    const buf = await r.arrayBuffer();
    if (buf.byteLength !== 510 * 256 * 4) throw new Error('voice file has the wrong size: ' + name);
    styles.set(name, new Float32Array(buf));
  }
  return styles.get(name);
}

async function run() {
  if (busy) return;
  busy = true;
  while (jobs.length) {
    const j = jobs.shift();
    try {
      const t0 = performance.now();
      await load();
      const ids = toIds(await toPhonemes(String(j.text || ''), j.voice), vocab);
      if (!ids.length) { postMessage({ type: 'audio', id: j.id, audio: new Float32Array(0), ms: 0 }); continue; }
      const audio = await synth(ort, session, ids, await style(j.voice), j.speed || 1);
      const copy = new Float32Array(audio); // own buffer, transferable
      postMessage({ type: 'audio', id: j.id, audio: copy, ms: Math.round(performance.now() - t0) }, [copy.buffer]);
    } catch (e) {
      postMessage({ type: 'error', id: j.id, msg: String(e && e.message || e) });
    }
  }
  busy = false;
}

onmessage = async (ev) => {
  const m = ev.data || {};
  if (m.type === 'load') {
    const t0 = performance.now();
    try { await load(); postMessage({ type: 'ready', backend, threads: ort.env.wasm.numThreads, ms: Math.round(performance.now() - t0) }); }
    catch (e) { postMessage({ type: 'error', msg: String(e && e.message || e) }); }
  } else if (m.type === 'say') {
    jobs.push(m); run();
  } else if (m.type === 'cancel') {
    for (const j of jobs.splice(0)) postMessage({ type: 'error', id: j.id, msg: 'cancelled' });
  }
};
