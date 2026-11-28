// The voice of Learn Anything: one engine for read-aloud (lib/speech.ts), "Test voice" and the explainer videos.
//
// Only local engines, never the browser's own speech. Tried in this order when the student picks "auto":
//  * Phonon 31m, Pocket TTS, Kitten TTS and Piper run in the backend on this computer: POST /api/tts streams 16-bit
//    PCM frames (lib/voiceServer.ts) and playback starts on the first chunk. The next sentence is requested while
//    the current one plays. Speed is applied by the server.
//  * Kokoro-82M runs in the browser: a Web Worker with onnxruntime-web (lib/voiceBrowser.ts), files served from the
//    data folder at /models/kokoro/.
// Fallback order: Phonon, Pocket TTS, Kokoro, Kitten TTS, Piper. Any failure falls back to the next installed engine
// for the rest of the text and later calls, until the student picks an engine again or presses "check again".
// When none is installed nothing is spoken: info().needsInstall is true and the UI shows the "Install a voice" card.
//
// Ported in spirit from the Study Hub (site/assets/js/voice/voice.js, the user's own project); the code is new.
import { useSyncExternalStore } from "react";
import { workerEngine, webAudioPlayer } from "./voiceBrowser";
import {
  Cancelled, DEFAULT_PREFS, DEFAULT_VOICE, ENGINE_LABEL, ENGINE_ORDER, KOKORO_INFO, NO_VOICE, PREFS_KEY, VOICE_LABELS,
  clampRate, isCancel, migratePrefs, randomId, untilAbort, voiceIdOk, withTimeout,
} from "./voiceCore";
import { KOKORO_RE, SERVER_ENGINES, httpServerTTS, probeInstalled } from "./voiceServer";
import { firstShort, sentences } from "./voiceText";
import type {
  EngineId, EngineOption, Installed, NeuralEngine, PrefsUpdate, SayOptions, ServerEngineId, ServerStream,
  VoiceDeps, VoiceInfo, VoicePrefs, VoiceStats,
} from "./voiceTypes";

export type * from "./voiceTypes";
export { firstShort, sentences } from "./voiceText";
export { httpServerTTS, parseEngines, pcm16ToFloat, probeInstalled, readFrames, SAMPLE_RATE } from "./voiceServer";
export { webAudioPlayer, workerEngine } from "./voiceBrowser";
export { DEFAULT_VOICE, ENGINE_LABEL, ENGINE_ORDER, NO_VOICE, VOICE_LABELS, migratePrefs } from "./voiceCore";

export type VoiceController = ReturnType<typeof createVoice>;

interface Run { chunks: string[]; i: number; sig: AbortSignal; rate: number; stats: VoiceStats; t0: number }
type Pending = { p: Promise<ServerStream>; ac: AbortController };

export function createVoice(deps: VoiceDeps) {
  const now = deps.now ?? (() => (typeof performance !== "undefined" ? performance.now() : Date.now()));
  const setTimer = deps.setTimer ?? ((f: () => void, ms: number) => setTimeout(f, ms));
  const clearTimer = deps.clearTimer ?? ((t: unknown) => clearTimeout(t as ReturnType<typeof setTimeout>));
  const idleMs = deps.idleMs ?? 4 * 60_000;
  const loadTimeout = deps.loadTimeoutMs ?? 90_000;
  const chunkTimeout = deps.chunkTimeoutMs ?? 45_000;
  const clientId = deps.clientId ?? randomId();

  let prefs: VoicePrefs = readPrefs();
  let installed: Installed | null = null;
  let probing: Promise<Installed> | null = null;
  // engines given up on in this session, and why
  const failed = new Map<EngineId, string>();
  let backend = "";
  let loadMs: number | null = null;
  let engine: NeuralEngine | null = null;
  let loadP: Promise<NeuralEngine> | null = null;
  let current: AbortController | null = null;
  let idle: unknown = null;
  let loadingNow = false;
  const cache = new Map<string, Promise<Float32Array>>();
  const subs = new Set<() => void>();
  let lastStats: VoiceStats | null = null;
  let info: VoiceInfo = computeInfo();

  function readPrefs(): VoicePrefs {
    try {
      const raw = deps.storage?.getItem(PREFS_KEY);
      if (raw) return migratePrefs(JSON.parse(raw));
    } catch {
      // private mode or bad JSON
    }
    return { ...DEFAULT_PREFS, voices: {} };
  }
  const serverInfo = (id: ServerEngineId) => installed?.engines?.find((e) => e.id === id);
  const kokoroOK = () => !!installed?.installed && installed.voices.length > 0;
  function usable(e: EngineId): boolean {
    if (failed.has(e)) return false;
    if (e === "kokoro") return kokoroOK();
    const si = serverInfo(e);
    return !!deps.server && !!si?.installed && si.voices.length > 0;
  }
  // Engines to try, in order: the chosen one (or the best installed), then the others in fallback order
  function chain(): EngineId[] {
    const rest = ENGINE_ORDER.filter((e) => e !== prefs.engine);
    const want = prefs.engine === "auto" ? ENGINE_ORDER : [prefs.engine, ...rest];
    return want.filter(usable);
  }
  function missingDetail(wanted: EngineId): string {
    if (wanted === "kokoro") return installed?.detail ?? "";
    return serverInfo(wanted)?.detail ?? `${ENGINE_LABEL[wanted]} is not installed.`;
  }
  function computeInfo(): VoiceInfo {
    if (!installed) {
      const detail = probing ? "Checking for the local voices…" : "";
      return { engine: "none", voice: "", ready: false, detail, needsInstall: false };
    }
    const first = chain()[0];
    const reasons: string[] = [];
    failed.forEach((w, k) => reasons.push(`${ENGINE_LABEL[k]} unavailable (${w})`));
    const why = reasons.join("; ");
    const wanted = prefs.engine === "auto" ? null : prefs.engine;
    const missing = wanted && wanted !== first && !failed.has(wanted) ? missingDetail(wanted) : "";
    const note = [why, missing].filter(Boolean).join(" ");
    if (!first) {
      const detail = note ? `${note} ${NO_VOICE}` : NO_VOICE;
      return { engine: "none", voice: "", ready: false, detail, needsInstall: true };
    }
    const v = pickVoice(first);
    const lead = note ? `${note}. ` : "";
    if (first === "kokoro") {
      if (engine?.loaded()) return { engine: "kokoro", voice: v, ready: true, detail: `${lead}Kokoro ready (${backend || "local"}).`, needsInstall: false };
      const wait = loadingNow ? "Loading Kokoro…" : "Kokoro installed; it loads the first time you listen.";
      return { engine: "kokoro", voice: v, ready: false, detail: lead + wait, needsInstall: false };
    }
    const detail = `${lead}${serverInfo(first)?.detail || ENGINE_LABEL[first]}`;
    return { engine: first, voice: v, ready: true, detail, needsInstall: false };
  }
  function emit() {
    info = computeInfo();
    subs.forEach((f) => f());
  }
  function voicesOf(e: EngineId): string[] {
    if (e === "kokoro") return installed?.voices ?? [];
    return (serverInfo(e)?.voices ?? []).map((x) => x.id);
  }
  function pickVoice(e: EngineId, v?: string): string {
    const list = voicesOf(e);
    const want = v ?? prefs.voices[e];
    if (want && list.includes(want)) return want;
    if (e === "kokoro") {
      if (want && !list.length && KOKORO_RE.test(want)) return want;
      if (list.includes(DEFAULT_VOICE)) return DEFAULT_VOICE;
      return list.find((x) => x.startsWith("b")) ?? list[0] ?? DEFAULT_VOICE;
    }
    const d = serverInfo(e)?.default_voice;
    return d && list.includes(d) ? d : list[0] ?? "";
  }

  function probe(force = false): Promise<Installed> {
    if (installed && !force) return Promise.resolve(installed);
    if (probing && !force) return probing;
    const fallback: Installed = { installed: false, voices: [], detail: "Could not check for the local voices." };
    probing = deps.probe().catch(() => fallback).then((r) => {
      installed = r;
      probing = null;
      if (force) failed.clear();
      emit();
      return r;
    });
    emit();
    return probing;
  }

  function touch() {
    if (idle) clearTimer(idle);
    idle = setTimer(() => {
      idle = null;
      if (!current) unload();
    }, idleMs);
  }
  function unload() {
    engine?.unload();
    engine = null;
    loadP = null;
    backend = "";
    cache.clear();
    deps.player.close();
    emit();
  }
  function giveUp(e: EngineId, err: unknown) {
    failed.set(e, (err instanceof Error ? err.message : String(err)).slice(0, 160));
    if (e === "kokoro") {
      engine?.unload();
      engine = null;
      loadP = null;
      cache.clear();
    }
    emit();
  }

  function ensureEngine(): Promise<NeuralEngine> {
    if (loadP) return loadP;
    const e = engine ?? (engine = deps.neural());
    loadingNow = true;
    emit();
    const t0 = now();
    const p = withTimeout(e.load(), loadTimeout, "Loading the voice", setTimer, clearTimer).then((b) => {
      backend = b;
      loadMs = Math.round(now() - t0);
      loadingNow = false;
      emit();
      return e;
    }, (err) => {
      loadingNow = false;
      if (loadP === p) loadP = null;
      throw err;
    });
    loadP = p;
    return p;
  }

  function audio(text: string, voice: string, speed: number): Promise<Float32Array> {
    const k = `${voice}|${speed}|${text}`;
    const hit = cache.get(k);
    if (hit) return hit;
    const p = ensureEngine().then((e) => withTimeout(e.synth(text, voice, speed), chunkTimeout, "Speaking a sentence", setTimer, clearTimer));
    cache.set(k, p);
    // a real failure stays, so the loop sees it and falls back
    p.catch((e) => { if (isCancel(e)) cache.delete(k); });
    if (cache.size > 80) cache.delete(cache.keys().next().value as string);
    return p;
  }

  async function sayKokoro(r: Run, voice: string): Promise<void> {
    r.stats.loadedNow = !engine?.loaded();
    const ahead = (j: number) => {
      if (j < r.chunks.length) audio(r.chunks[j], voice, r.rate).catch(() => {});
    };
    ahead(r.i);
    ahead(r.i + 1);
    for (; r.i < r.chunks.length; r.i++) {
      const pcm = await untilAbort(audio(r.chunks[r.i], voice, r.rate), r.sig);
      ahead(r.i + 2);
      if (r.stats.firstAudioMs === null) r.stats.firstAudioMs = Math.round(now() - r.t0);
      r.stats.samples += pcm.length;
      touch();
      await deps.player.play(pcm, r.sig);
      if (r.sig.aborted) throw new Cancelled();
    }
    r.stats.backend = backend;
    r.stats.loadMs = loadMs;
  }

  // Server engine: one request per sentence, the next one requested while this one plays; playback starts on the
  // first chunk. One AbortController per request: a start that times out, a sentence that stalls or any failure
  // aborts its fetch (and the next sentence's, already queued), so the server stops working for nobody.
  async function sayServer(r: Run, e: ServerEngineId, voice: string): Promise<void> {
    const server = deps.server!;
    const group = randomId();
    const open = new Set<AbortController>();
    const unlink: (() => void)[] = [];
    const request = (j: number): Pending => {
      const ac = new AbortController();
      open.add(ac);
      if (r.sig.aborted) ac.abort();
      else {
        const on = () => ac.abort();
        r.sig.addEventListener("abort", on, { once: true });
        unlink.push(() => r.sig.removeEventListener("abort", on));
      }
      const req = { text: r.chunks[j], engine: e, voice, speed: r.rate, client: clientId, group };
      const p = withTimeout(server.open(req, ac.signal), loadTimeout, `Starting ${ENGINE_LABEL[e]}`, setTimer, clearTimer);
      // the start timed out or failed: the fetch is aborted too
      p.catch(() => { ac.abort(); open.delete(ac); });
      return { p, ac };
    };
    let next: Pending | null = request(r.i);
    try {
      for (; r.i < r.chunks.length; r.i++) {
        const mine: Pending = next!;
        const s = await untilAbort(mine.p, r.sig);
        if (r.stats.loadMs === null && s.loadedNow) {
          r.stats.loadedNow = true;
          r.stats.loadMs = s.loadMs;
        }
        // queued behind this one on the server
        next = r.i + 1 < r.chunks.length ? request(r.i + 1) : null;
        const sink = deps.player.stream(s.sampleRate, r.sig);
        const it = s.chunks[Symbol.asyncIterator]();
        try {
          for (;;) {
            const step = await untilAbort(withTimeout(it.next(), chunkTimeout, "Speaking a sentence", setTimer, clearTimer), r.sig);
            if (step.done) break;
            if (r.stats.firstAudioMs === null) r.stats.firstAudioMs = Math.round(now() - r.t0);
            r.stats.samples += step.value.length;
            sink.push(step.value);
          }
        } catch (err) {
          it.return?.(undefined)?.catch?.(() => {});
          throw err;
        }
        // finished: nothing left to abort for this sentence
        open.delete(mine.ac);
        await sink.end();
        if (r.sig.aborted) throw new Cancelled();
      }
    } catch (err) {
      // this sentence's request and the next one, already queued
      for (const ac of open) ac.abort();
      open.clear();
      throw err;
    } finally {
      for (const f of unlink) f();
    }
    r.stats.backend = `${ENGINE_LABEL[e]} on this computer`;
  }

  // Speak text. Resolves when it has finished, or straight away when aborted (by the signal or stop()), or at once
  // when no voice is installed. A new say() stops the one before (one voice at a time).
  async function say(text: string, opts: SayOptions = {}): Promise<void> {
    // drop the previous call's queued sentences (not a prefetch)
    if (current) {
      current.abort();
      engine?.cancel();
    }
    const ac = new AbortController();
    current = ac;
    const outer = opts.signal;
    if (outer) {
      if (outer.aborted) ac.abort();
      else outer.addEventListener("abort", () => ac.abort(), { once: true });
    }
    const sig = ac.signal;
    const chunks = firstShort(sentences(text));
    const t0 = now();
    const stats: VoiceStats = { engine: "none", chunks: chunks.length, samples: 0, firstAudioMs: null, totalMs: 0, loadMs: null, loadedNow: false, backend: "" };
    if (!chunks.length || sig.aborted) {
      if (current === ac) current = null;
      return;
    }
    // inside the click's call stack: lets Safari start audio
    deps.player.prime();
    const run: Run = { chunks, i: 0, sig, rate: clampRate(opts.rate ?? prefs.rate), stats, t0 };
    try {
      await untilAbort(probe(), sig);
      for (const e of chain()) {
        if (sig.aborted) return;
        stats.engine = e;
        try {
          if (e === "kokoro") await sayKokoro(run, pickVoice("kokoro", opts.voice));
          else await sayServer(run, e, pickVoice(e, opts.voice));
          return;
        } catch (err) {
          if (isCancel(err) || sig.aborted) {
            // not when a newer say() took over
            if (current === ac && e === "kokoro") engine?.cancel();
            return;
          }
          // the next engine says the rest
          giveUp(e, err);
        }
      }
      stats.engine = "none";
    } catch (err) {
      if (!isCancel(err)) throw err;
    } finally {
      stats.totalMs = Math.round(now() - t0);
      lastStats = stats;
      if (current === ac) current = null;
      touch();
    }
  }

  // Make text ahead of time (the next block of a read-aloud) so it starts without a gap. Kokoro only: the server
  // engines start within milliseconds and a request ahead would replace the one being spoken.
  function prefetch(text: string, opts: SayOptions = {}): void {
    if (chain()[0] !== "kokoro") return;
    const voice = pickVoice("kokoro", opts.voice);
    const rate = clampRate(opts.rate ?? prefs.rate);
    const first = sentences(text)[0];
    if (first) audio(first, voice, rate).catch(() => {});
  }

  function stop(): void {
    current?.abort();
    current = null;
    engine?.cancel();
    // a paused AudioContext would keep the next say() silent
    deps.player.resume();
  }

  function engineOptions(): EngineOption[] {
    const out: EngineOption[] = [];
    for (const id of ENGINE_ORDER) {
      if (id === "kokoro") {
        const voices = (installed?.voices ?? []).map((v) => ({ id: v, label: VOICE_LABELS[v] ?? v, accent: v[0] === "a" ? "US" : "UK", gender: v[1] === "f" ? "female" : "male" }));
        out.push({ id, label: "Kokoro", blurb: "runs in the browser", installed: kokoroOK(), detail: installed?.detail ?? "", install: "./start --get-voice kokoro", voices, ...KOKORO_INFO });
        continue;
      }
      const si = serverInfo(id);
      if (!si || !deps.server) continue;
      out.push({
        id, label: si.label || ENGINE_LABEL[id], blurb: si.blurb, installed: si.installed && si.voices.length > 0, detail: si.detail,
        install: si.install, size: si.size, licence: si.licence, quality: si.quality, voices: si.voices,
      });
    }
    return out;
  }

  function setPrefs(p: PrefsUpdate): void {
    const next: VoicePrefs = { ...prefs, voices: { ...prefs.voices, ...(p.voices ?? {}) }, rate: clampRate(p.rate ?? prefs.rate) };
    if (p.follow !== undefined) next.follow = p.follow;
    if (p.engine) {
      next.engine = p.engine === "natural" || p.engine === "system" ? "auto" : p.engine;
      // choosing an engine again retries the ones that failed
      failed.clear();
    }
    if (p.voice) {
      const voice = p.voice;
      const owner = SERVER_ENGINES.find((e) => voicesOf(e).includes(voice));
      const speaking = info.engine !== "none" && info.engine !== "kokoro" ? info.engine : null;
      const target: EngineId | null = KOKORO_RE.test(voice) ? "kokoro" : owner ?? speaking;
      if (target && voiceIdOk(target, voice)) next.voices[target] = voice;
    }
    prefs = migratePrefs(next);
    try {
      deps.storage?.setItem(PREFS_KEY, JSON.stringify(prefs));
    } catch {
      // private mode
    }
    emit();
  }

  return {
    say, stop, prefetch, probe, unload, setPrefs,
    pause: () => deps.player.pause(),
    resume: () => deps.player.resume(),
    info: () => info,
    subscribe: (f: () => void) => {
      subs.add(f);
      if (!installed && !probing) probe();
      return () => { subs.delete(f); };
    },
    prefs: () => prefs,
    // Voices of the engine that would speak now (ids)
    voices: () => {
      const e = chain()[0];
      return e ? voicesOf(e) : [];
    },
    engines: engineOptions,
    stats: () => lastStats,
  };
}

/* --------------------------------------------------------------------------------- the app's instance */
const hasWindow = typeof window !== "undefined";

function localStore(): Storage | null {
  if (!hasWindow) return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

const v = createVoice({
  neural: () => workerEngine(),
  player: webAudioPlayer(),
  probe: probeInstalled,
  server: httpServerTTS(),
  storage: localStore(),
});

// Speak text with the chosen voice. Resolves when finished (or aborted), at once when no voice is installed.
export function say(text: string, opts?: SayOptions): Promise<void> { return v.say(text, opts); }
// Stop speaking now
export function stop(): void { v.stop(); }
export function pauseVoice(): void { v.pause(); }
export function resumeVoice(): void { v.resume(); }
export function prefetchVoice(text: string, opts?: SayOptions): void { v.prefetch(text, opts); }
export function voiceInfo(): VoiceInfo { return v.info(); }
export function voicePrefs(): VoicePrefs { return v.prefs(); }
export function setVoicePrefs(p: PrefsUpdate): void { v.setPrefs(p); }
// Voice ids of the engine that would speak now
export function installedVoices(): string[] { return v.voices(); }
// The engines for the picker in Display, Voice (server engines and Kokoro), installed or not
export function voiceEngines(): EngineOption[] { return v.engines(); }
export function recheckVoice(): Promise<Installed> { return v.probe(true); }
export function lastVoiceStats(): VoiceStats | null { return v.stats(); }
// React hook: the voice's current state (re-renders when it changes)
export function useVoiceInfo(): VoiceInfo { return useSyncExternalStore(v.subscribe, v.info, v.info); }
// React hook: the saved prefs (re-renders when they change)
export function useVoicePrefs(): VoicePrefs { return useSyncExternalStore(v.subscribe, v.prefs, v.prefs); }


if (hasWindow) window.addEventListener("pagehide", () => v.stop());
