// The backend voices over HTTP: the framed /api/tts audio stream (backend/learnanything/voices/service.py) and the
// list of installed engines from /api/system.
import { api, apiToken } from "./api";
import type { Installed, ServerEngineId, ServerEngineInfo, ServerTTS, VoiceOption } from "./voiceTypes";

export const SAMPLE_RATE = 24000;
export const SERVER_ENGINES: ServerEngineId[] = ["phonon", "pocket", "kitten", "piper"];
export const KOKORO_RE = /^[ab][fm]_[a-z]+$/;
export const VOICE_ID_RE = /^[A-Za-z][A-Za-z0-9_-]{0,39}$/;
const MAX_FRAME = 8 << 20;
const ENGINE_IDS = new Set<string>(SERVER_ENGINES);

// Frames of the /api/tts stream: one byte kind, a little-endian uint32 length, the payload. Throws on a frame over 8 MB.
export async function* readFrames(body: ReadableStream<Uint8Array>): AsyncGenerator<{ kind: string; data: Uint8Array }> {
  const reader = body.getReader();
  let buf = new Uint8Array(0);
  try {
    for (;;) {
      while (buf.length >= 5) {
        const n = new DataView(buf.buffer, buf.byteOffset, 5).getUint32(1, true);
        if (n > MAX_FRAME) throw new Error("voice stream: frame too large");
        if (buf.length < 5 + n) break;
        yield { kind: String.fromCharCode(buf[0]), data: buf.slice(5, 5 + n) };
        buf = buf.slice(5 + n);
      }
      const { value, done } = await reader.read();
      if (done) {
        if (buf.length) throw new Error("voice stream ended mid-frame");
        return;
      }
      const merged = new Uint8Array(buf.length + value.length);
      merged.set(buf);
      merged.set(value, buf.length);
      buf = merged;
    }
  } finally {
    // stops the download (and the server's work) when the caller leaves early
    reader.cancel().catch(() => {});
  }
}

export function pcm16ToFloat(data: Uint8Array): Float32Array {
  const n = data.length >> 1;
  const out = new Float32Array(n);
  const dv = new DataView(data.buffer, data.byteOffset, n * 2);
  for (let i = 0; i < n; i++) out[i] = dv.getInt16(i * 2, true) / 32768;
  return out;
}

function decodeJson(d: Uint8Array): Record<string, unknown> {
  try {
    return JSON.parse(new TextDecoder().decode(d));
  } catch {
    return {};
  }
}

// The audio chunks after the header, until the end frame; an error frame throws its detail
async function* audioChunks(frames: AsyncGenerator<{ kind: string; data: Uint8Array }>): AsyncGenerator<Float32Array> {
  try {
    for await (const f of frames) {
      if (f.kind === "A") yield pcm16ToFloat(f.data);
      else if (f.kind === "X") throw new Error(String(decodeJson(f.data).detail ?? "voice failed"));
      else if (f.kind === "E") return;
    }
    throw new Error("voice stream ended early");
  } finally {
    await frames.return(undefined);
  }
}

// POST /api/tts for one sentence; resolves once the stream's header arrives (the model is loaded and speaking)
export function httpServerTTS(fetchImpl: typeof fetch = (...a) => fetch(...a), token: () => string = apiToken): ServerTTS {
  return {
    async open(req, signal) {
      const headers = { "x-la-token": token(), "content-type": "application/json" };
      const r = await fetchImpl("/api/tts", { method: "POST", signal, headers, body: JSON.stringify(req) });
      if (!r.ok || !r.body) {
        let msg = `voice request failed (${r.status})`;
        try {
          const j = await r.json();
          if (typeof j?.detail === "string") msg = j.detail;
        } catch {
          // not JSON
        }
        throw new Error(msg);
      }
      const frames = readFrames(r.body);
      const first = await frames.next();
      if (first.done) throw new Error("voice stream was empty");
      if (first.value.kind === "X") {
        await frames.return(undefined);
        throw new Error(String(decodeJson(first.value.data).detail ?? "voice failed"));
      }
      if (first.value.kind !== "H") {
        await frames.return(undefined);
        throw new Error("voice stream: no header");
      }
      const h = decodeJson(first.value.data);
      if (h.format !== "pcm16le" || h.channels !== 1) {
        await frames.return(undefined);
        throw new Error("voice stream: unknown audio format");
      }
      const sampleRate = Number(h.sample_rate) || SAMPLE_RATE;
      const loadMs = typeof h.load_ms === "number" ? h.load_ms : null;
      return { sampleRate, loadedNow: h.loaded_now === true, loadMs, chunks: audioChunks(frames) };
    },
  };
}

function str(x: unknown, n = 300): string {
  return typeof x === "string" ? x.slice(0, n) : "";
}

function parseVoices(raw: unknown): VoiceOption[] {
  const out: VoiceOption[] = [];
  if (!Array.isArray(raw)) return out;
  for (const x of raw) {
    if (!x || typeof x !== "object") continue;
    const o = x as Record<string, unknown>;
    if (!VOICE_ID_RE.test(String(o.id))) continue;
    out.push({ id: String(o.id), label: str(o.label, 80) || String(o.id), accent: str(o.accent, 30), gender: str(o.gender, 20) });
  }
  return out;
}

// Keep only well-formed server-engine entries from /api/system (ids, voice ids, strings)
export function parseEngines(raw: unknown): ServerEngineInfo[] {
  if (!Array.isArray(raw)) return [];
  const out: ServerEngineInfo[] = [];
  for (const e of raw) {
    if (!e || typeof e !== "object" || !ENGINE_IDS.has((e as { id?: string }).id ?? "")) continue;
    const o = e as Record<string, unknown>;
    out.push({
      id: o.id as ServerEngineId, label: str(o.label, 40), blurb: str(o.blurb, 60), installed: o.installed === true,
      detail: str(o.detail), install: str(o.install, 80), size: str(o.size, 60), licence: str(o.licence, 160),
      quality: str(o.quality, 160), default_voice: str(o.default_voice, 40), voices: parseVoices(o.voices),
    });
  }
  return out;
}

// Which voices are installed? Asks the server (it knows which files exist; no model is loaded or downloaded).
export async function probeInstalled(): Promise<Installed> {
  const audio = typeof window !== "undefined" && typeof AudioContext !== "undefined";
  if (!audio || typeof fetch === "undefined") return { installed: false, voices: [], detail: "This browser cannot play audio." };
  const kokoroOK = typeof Worker !== "undefined";
  try {
    const sys = await api.system();
    const vi = sys.voice;
    const engines = typeof ReadableStream !== "undefined" ? parseEngines(vi?.engines) : [];
    const list = (vi?.voices ?? []).filter((x): x is string => typeof x === "string" && KOKORO_RE.test(x));
    if (!kokoroOK) return { installed: false, voices: [], detail: "This browser cannot run Kokoro.", engines };
    if (!vi?.installed || !list.length) {
      const detail = vi?.detail || "Kokoro not installed (in Terminal: ./start --get-voice kokoro).";
      return { installed: false, voices: list, detail, engines };
    }
    return { installed: true, voices: list, detail: "", engines };
  } catch {
    return { installed: false, voices: [], detail: "The voices could not be checked." };
  }
}
