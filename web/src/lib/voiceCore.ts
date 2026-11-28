// The small parts of the voice controller (lib/voice.ts): labels, the fallback order, saved prefs and promise helpers.
import { KOKORO_RE, VOICE_ID_RE } from "./voiceServer";
import type { EngineId, EnginePref, VoiceDeps, VoicePrefs } from "./voiceTypes";

export const DEFAULT_VOICE = "bf_emma";
export const VOICE_LABELS: Record<string, string> = {
  bf_emma: "Emma (UK female)", bf_isabella: "Isabella (UK female, clear)", bm_george: "George (UK male)",
  bm_fable: "Fable (UK male, storyteller)", af_heart: "Heart (US female, warm)", af_bella: "Bella (US female)",
  af_nicole: "Nicole (US female, soft)", am_michael: "Michael (US male)", am_fenrir: "Fenrir (US male, deep)",
};
// The fallback order of "auto"
export const ENGINE_ORDER: EngineId[] = ["phonon", "pocket", "kokoro", "kitten", "piper"];
export const ENGINE_LABEL: Record<EngineId, string> = {
  phonon: "Phonon", pocket: "Pocket TTS", kokoro: "Kokoro", kitten: "Kitten TTS", piper: "Piper",
};
export const KOKORO_INFO = { size: "about 170 MB", licence: "Apache-2.0", quality: "Natural. Runs in the browser, so the first sentence takes a moment." };
export const NO_VOICE = "No voice is installed yet. Install one in Read Aloud settings (it runs on this computer).";
export const PREFS_KEY = "la:voice";
const PREF_ENGINES: EnginePref[] = ["auto", ...ENGINE_ORDER];
export const DEFAULT_PREFS: VoicePrefs = { v: 3, engine: "auto", voices: {}, rate: 1, follow: true };

export function clampRate(r: unknown): number {
  const n = Number(r);
  return Number.isFinite(n) && n > 0 ? Math.max(0.6, Math.min(1.6, n)) : 1;
}

export function randomId(): string {
  try {
    if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID().replace(/-/g, "");
  } catch {
    // insecure context
  }
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

export function voiceIdOk(engine: EngineId, id: unknown): id is string {
  return typeof id === "string" && (engine === "kokoro" ? KOKORO_RE : VOICE_ID_RE).test(id);
}

// Read saved prefs, migrating older shapes: v1 {engine: auto|natural|system, voice, rate} and v2 (no follow).
// The browser voice ("system") is gone, so it becomes "auto".
export function migratePrefs(raw: unknown): VoicePrefs {
  if (!raw || typeof raw !== "object") return { ...DEFAULT_PREFS, voices: {} };
  const p = raw as Record<string, unknown>;
  const engine: EnginePref = PREF_ENGINES.includes(p.engine as EnginePref) ? p.engine as EnginePref : "auto";
  const voices: VoicePrefs["voices"] = {};
  if ((p.v === 2 || p.v === 3) && p.voices && typeof p.voices === "object") {
    for (const k of ENGINE_ORDER) {
      const id = (p.voices as Record<string, unknown>)[k];
      if (voiceIdOk(k, id)) voices[k] = id;
    }
  } else if (typeof p.voice === "string" && KOKORO_RE.test(p.voice)) {
    // the old shape kept one Kokoro voice
    voices.kokoro = p.voice;
  }
  return { v: 3, engine, voices, rate: clampRate(p.rate), follow: p.follow !== false };
}

export class Cancelled extends Error {
  constructor() { super("cancelled"); }
}

export function isCancel(e: unknown): boolean {
  if (e instanceof Cancelled) return true;
  if (e instanceof Error && (e.message === "cancelled" || e.name === "AbortError")) return true;
  return e instanceof DOMException && e.name === "AbortError";
}

export function withTimeout<T>(p: Promise<T>, ms: number, what: string, set: VoiceDeps["setTimer"], clear: VoiceDeps["clearTimer"]): Promise<T> {
  if (!ms || !set) return p;
  return new Promise<T>((resolve, reject) => {
    const t = set(() => reject(new Error(`${what} took longer than ${Math.round(ms / 1000)} s`)), ms);
    p.then((v) => { clear?.(t); resolve(v); }, (e) => { clear?.(t); reject(e); });
  });
}

export function untilAbort<T>(p: Promise<T>, signal: AbortSignal): Promise<T> {
  if (signal.aborted) return Promise.reject(new Cancelled());
  return new Promise<T>((resolve, reject) => {
    const on = () => reject(new Cancelled());
    signal.addEventListener("abort", on, { once: true });
    p.then((v) => { signal.removeEventListener("abort", on); resolve(v); }, (e) => { signal.removeEventListener("abort", on); reject(e); });
  });
}
