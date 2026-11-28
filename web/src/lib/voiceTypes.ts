// The types of the local voices (lib/voice.ts and its parts). No browser speech: every engine runs on this computer.

// Engines that run in the backend (backend/learnanything/voices), streamed over POST /api/tts
export type ServerEngineId = "phonon" | "pocket" | "kitten" | "piper";
// "none" when no local voice is installed: voice features show the "Install a voice" card instead of speaking
export type VoiceEngine = ServerEngineId | "kokoro" | "none";
export type EngineId = Exclude<VoiceEngine, "none">;
export type EnginePref = "auto" | EngineId;

export interface VoiceInfo {
  engine: VoiceEngine;
  voice: string;
  ready: boolean;
  detail: string;
  // true when no local voice can speak: show the install card
  needsInstall: boolean;
}
export interface SayOptions { signal?: AbortSignal; rate?: number; voice?: string }

// Saved in localStorage (la:voice, v: 3). engine "auto" is the best installed; voices is the chosen voice per
// engine; follow is "scroll to follow" for read-aloud.
export interface VoicePrefs { v: 3; engine: EnginePref; voices: Partial<Record<EngineId, string>>; rate: number; follow: boolean }
// What setPrefs accepts: also `voice` (for the engine that has that voice) and the old engine names
export type PrefsUpdate = Partial<Omit<VoicePrefs, "v" | "engine">> & { engine?: EnginePref | "natural" | "system"; voice?: string };

export interface VoiceStats {
  engine: VoiceEngine;
  chunks: number;
  samples: number;
  firstAudioMs: number | null;
  totalMs: number;
  loadMs: number | null;
  loadedNow: boolean;
  backend: string;
}
export interface VoiceOption { id: string; label: string; accent: string; gender: string }
export interface ServerEngineInfo {
  id: ServerEngineId;
  label: string;
  blurb: string;
  installed: boolean;
  detail: string;
  install: string;
  size: string;
  licence: string;
  quality: string;
  default_voice: string;
  voices: VoiceOption[];
}
// installed/voices/detail: Kokoro (the browser engine). engines: the server engines, as /api/system reports them.
export interface Installed { installed: boolean; voices: string[]; detail: string; engines?: ServerEngineInfo[] }
// One row of the engine picker (Display, Voice)
export interface EngineOption {
  id: EngineId;
  label: string;
  blurb: string;
  installed: boolean;
  detail: string;
  install: string;
  size: string;
  licence: string;
  quality: string;
  voices: VoiceOption[];
}

// The Kokoro runtime in a worker, swappable in tests (see lib/__tests__/voice.test.ts)
export interface NeuralEngine {
  // Start the runtime (idempotent). Resolves with a backend label, e.g. "wasm (1 thread)".
  load(): Promise<string>;
  synth(text: string, voice: string, speed: number): Promise<Float32Array>;
  // Drop queued jobs; their promises reject with Error("cancelled")
  cancel(): void;
  // Free the runtime (terminate the worker)
  unload(): void;
  loaded(): boolean;
}
// A sentence played as it arrives: push chunks, then end() resolves once all of it has been heard
export interface StreamSink { push(pcm: Float32Array): void; end(): Promise<void> }
export interface Player {
  prime(): void;
  play(pcm: Float32Array, signal: AbortSignal): Promise<void>;
  stream(sampleRate: number, signal: AbortSignal): StreamSink;
  pause(): void;
  resume(): void;
  close(): void;
}
export interface ServerRequest { text: string; engine: ServerEngineId; voice: string; speed: number; client: string; group: string }
export interface ServerStream { sampleRate: number; loadedNow: boolean; loadMs: number | null; chunks: AsyncIterable<Float32Array> }
// The backend voices: open one sentence's audio stream (rejects with the server's reason on failure)
export interface ServerTTS { open(req: ServerRequest, signal: AbortSignal): Promise<ServerStream> }
export interface VoiceDeps {
  neural: () => NeuralEngine;
  player: Player;
  probe: () => Promise<Installed>;
  server?: ServerTTS;
  storage?: Pick<Storage, "getItem" | "setItem"> | null;
  now?: () => number;
  idleMs?: number;
  loadTimeoutMs?: number;
  chunkTimeoutMs?: number;
  setTimer?: (f: () => void, ms: number) => unknown;
  clearTimer?: (t: unknown) => void;
  clientId?: string;
}
