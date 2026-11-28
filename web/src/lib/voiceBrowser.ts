// The parts of the voices that run in the browser: the Kokoro worker (web/public/voice/worker.mjs, a local model)
// and WebAudio playback. Never the browser's own speech synthesis.
import { SAMPLE_RATE } from "./voiceServer";
import type { NeuralEngine, Player } from "./voiceTypes";

type Pending = { resolve: (a: Float32Array) => void; reject: (e: Error) => void };

// The Kokoro worker, started on first use
export function workerEngine(url = "/voice/worker.mjs"): NeuralEngine {
  let w: Worker | null = null;
  let ready: Promise<string> | null = null;
  let ok = false;
  let seq = 0;
  const pending = new Map<number, Pending>();
  const failAll = (e: Error) => {
    pending.forEach((p) => p.reject(e));
    pending.clear();
  };
  const onMessage = (resolve: (s: string) => void, reject: (e: Error) => void) => (ev: MessageEvent) => {
    const m = ev.data || {};
    if (m.type === "ready") {
      ok = true;
      const threads = m.backend === "wasm" ? ` (${m.threads} thread${m.threads > 1 ? "s" : ""})` : "";
      resolve(m.backend + threads);
      return;
    }
    if (m.type === "error" && m.id === undefined) {
      reject(new Error(m.msg || "voice failed to load"));
      return;
    }
    const p = pending.get(m.id);
    if (!p) return;
    pending.delete(m.id);
    if (m.type === "audio") p.resolve(m.audio as Float32Array);
    else p.reject(new Error(m.msg || "voice error"));
  };
  return {
    loaded: () => ok,
    load() {
      if (ready) return ready;
      ready = new Promise<string>((resolve, reject) => {
        try {
          w = new Worker(url, { type: "module", name: "la-voice" });
        } catch (e) {
          reject(e instanceof Error ? e : new Error(String(e)));
          return;
        }
        w.onmessage = onMessage(resolve, reject);
        w.onerror = (e: ErrorEvent) => {
          const err = new Error("voice worker failed" + (e?.message ? `: ${e.message}` : ""));
          e.preventDefault?.();
          ok = false;
          ready = null;
          reject(err);
          failAll(err);
        };
        w.postMessage({ type: "load" });
      });
      return ready;
    },
    synth(text, voice, speed) {
      if (!w) return Promise.reject(new Error("voice not loaded"));
      const id = ++seq;
      const worker = w;
      return new Promise<Float32Array>((resolve, reject) => {
        pending.set(id, { resolve, reject });
        worker.postMessage({ type: "say", id, text, voice, speed });
      });
    },
    cancel() {
      w?.postMessage({ type: "cancel" });
    },
    unload() {
      failAll(new Error("cancelled"));
      w?.terminate();
      w = null;
      ready = null;
      ok = false;
    },
  };
}

// WebAudio playback with a short pause after each sentence
export function webAudioPlayer(): Player {
  let ctx: AudioContext | null = null;
  let paused = false;
  const make = () => {
    if (!ctx && typeof AudioContext !== "undefined") {
      try {
        ctx = new AudioContext({ sampleRate: SAMPLE_RATE });
      } catch {
        ctx = new AudioContext();
      }
    }
    return ctx;
  };
  const wake = (c: AudioContext) => {
    if (c.state === "suspended" && !paused) c.resume().catch(() => {});
  };
  return {
    prime() {
      const c = make();
      if (c) wake(c);
    },
    async play(pcm, signal) {
      const c = make();
      if (!c) throw new Error("no WebAudio in this browser");
      if (c.state === "suspended" && !paused) await c.resume().catch(() => {});
      if (!pcm.length || signal.aborted) return;
      const pad = Math.round(c.sampleRate * 0.16);
      // resampled by WebAudio if the device rate differs
      const buf = c.createBuffer(1, pcm.length + pad, SAMPLE_RATE);
      buf.copyToChannel(pcm as Float32Array<ArrayBuffer>, 0);
      await new Promise<void>((resolve) => {
        const src = c.createBufferSource();
        src.buffer = buf;
        src.connect(c.destination);
        const end = () => {
          signal.removeEventListener("abort", stopIt);
          resolve();
        };
        const stopIt = () => {
          src.onended = null;
          try {
            src.stop();
          } catch {
            // not started
          }
          end();
        };
        src.onended = end;
        signal.addEventListener("abort", stopIt, { once: true });
        src.start();
      });
    },
    // Chunks are scheduled back to back on the context's clock as they arrive (no gaps, no overlap); a late one
    // starts a little after "now". end() adds the short pause after a sentence and resolves when all of it has been
    // heard (or at once when aborted). Pausing suspends the context, so the schedule simply waits.
    stream(sampleRate, signal) {
      const c = make();
      if (!c) throw new Error("no WebAudio in this browser");
      wake(c);
      const live = new Set<AudioBufferSourceNode>();
      let at = 0;
      let last: AudioBufferSourceNode | null = null;
      const startAt = () => Math.max(at, c.currentTime + (last ? 0.01 : 0.03));
      const add = (pcm: Float32Array, len = pcm.length) => {
        if (signal.aborted || !len) return;
        const buf = c.createBuffer(1, len, sampleRate);
        if (pcm.length) buf.copyToChannel(pcm as Float32Array<ArrayBuffer>, 0);
        const src = c.createBufferSource();
        src.buffer = buf;
        src.connect(c.destination);
        const t = startAt();
        src.start(t);
        at = t + buf.duration;
        live.add(src);
        src.onended = () => {
          live.delete(src);
        };
        last = src;
      };
      const stopAll = () => {
        live.forEach((s) => {
          s.onended = null;
          try {
            s.stop();
          } catch {
            // not started
          }
        });
        live.clear();
      };
      signal.addEventListener("abort", stopAll, { once: true });
      return {
        push: (pcm) => add(pcm),
        end: () => new Promise<void>((resolve) => {
          const done = () => {
            signal.removeEventListener("abort", done);
            resolve();
          };
          if (signal.aborted || !last) {
            done();
            return;
          }
          // the pause after a sentence (silence)
          add(new Float32Array(0), Math.round(sampleRate * 0.16));
          const tail = last as AudioBufferSourceNode;
          tail.onended = () => {
            live.delete(tail);
            done();
          };
          signal.addEventListener("abort", done, { once: true });
        }),
      };
    },
    pause() {
      if (ctx && ctx.state === "running") {
        paused = true;
        ctx.suspend().catch(() => {});
      }
    },
    resume() {
      paused = false;
      if (ctx && ctx.state === "suspended") ctx.resume().catch(() => {});
    },
    close() {
      const c = ctx;
      ctx = null;
      paused = false;
      c?.close().catch(() => {});
    },
  };
}
