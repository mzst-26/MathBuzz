// One small Web Audio engine for every widget: a soft piano-like voice and a metronome click.
// Nothing is downloaded; sound is made in the browser. Silent (no error) where Web Audio is missing.
import { freqOf } from "./music";

let ctx: AudioContext | null = null;

function audio(): AudioContext | null {
  if (ctx) return ctx;
  const C = (globalThis as unknown as { AudioContext?: typeof AudioContext }).AudioContext;
  if (!C) return null;
  ctx = new C();
  return ctx;
}

/** Play one MIDI note for `dur` seconds, `at` seconds from now. */
export function playNote(midi: number, dur = 1.2, at = 0, gain = 0.22): void {
  const a = audio();
  if (!a) return;
  if (a.state === "suspended") void a.resume();
  const t = a.currentTime + at;
  const out = a.createGain();
  out.gain.setValueAtTime(0.0001, t);
  out.gain.exponentialRampToValueAtTime(gain, t + 0.01);
  out.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  out.connect(a.destination);
  // a triangle body with a quiet octave overtone sounds close to a soft piano
  for (const [type, mult, g] of [["triangle", 1, 1], ["sine", 2, 0.25]] as const) {
    const o = a.createOscillator();
    const og = a.createGain();
    o.type = type;
    o.frequency.value = freqOf(midi) * mult;
    og.gain.value = g;
    o.connect(og).connect(out);
    o.start(t);
    o.stop(t + dur + 0.05);
  }
}

/** Play notes together (chord) or one after another (arpeggio). */
export function playNotes(notes: number[], arpeggio = false): void {
  notes.forEach((n, i) => playNote(n, arpeggio ? 0.9 : 1.6, arpeggio ? i * 0.35 : 0, 0.18));
}

/** A short click; accented on the first beat of a bar. */
export function click(accent = false, at = 0): void {
  const a = audio();
  if (!a) return;
  if (a.state === "suspended") void a.resume();
  const t = a.currentTime + at;
  const o = a.createOscillator();
  const g = a.createGain();
  o.frequency.value = accent ? 1500 : 1000;
  g.gain.setValueAtTime(0.3, t);
  g.gain.exponentialRampToValueAtTime(0.0001, t + 0.05);
  o.connect(g).connect(a.destination);
  o.start(t);
  o.stop(t + 0.06);
}

/** A plucked string (Karplus-Strong): a burst of noise that rings and fades like a guitar string. */
export function pluck(midi: number, at = 0, gain = 0.3): void {
  const a = audio();
  if (!a) return;
  if (a.state === "suspended") void a.resume();
  const sr = a.sampleRate;
  const f = freqOf(midi);
  const n = Math.floor(sr / f);
  const len = Math.floor(sr * 2.2);
  const buf = a.createBuffer(1, len, sr);
  const d = buf.getChannelData(0);
  const ring = new Float32Array(n);
  for (let i = 0; i < n; i++) ring[i] = Math.random() * 2 - 1;
  for (let i = 0; i < len; i++) {
    const j = i % n;
    d[i] = ring[j];
    ring[j] = 0.4975 * (ring[j] + ring[(j + 1) % n]);
  }
  const s = a.createBufferSource();
  const g = a.createGain();
  g.gain.value = gain;
  s.buffer = buf;
  s.connect(g).connect(a.destination);
  s.start(a.currentTime + at);
}

/** A drum hit: kick (falling sine), snare (noise + tone) or hat (short high noise). */
export function drum(kind: "kick" | "snare" | "hat", at = 0): void {
  const a = audio();
  if (!a) return;
  if (a.state === "suspended") void a.resume();
  const t = a.currentTime + at;
  const g = a.createGain();
  g.connect(a.destination);
  if (kind === "kick") {
    const o = a.createOscillator();
    o.frequency.setValueAtTime(150, t);
    o.frequency.exponentialRampToValueAtTime(40, t + 0.15);
    g.gain.setValueAtTime(0.7, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.25);
    o.connect(g); o.start(t); o.stop(t + 0.3);
    return;
  }
  const len = Math.floor(a.sampleRate * (kind === "hat" ? 0.05 : 0.18));
  const buf = a.createBuffer(1, len, a.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / len);
  const s = a.createBufferSource();
  const hp = a.createBiquadFilter();
  hp.type = "highpass";
  hp.frequency.value = kind === "hat" ? 7000 : 1500;
  s.buffer = buf;
  g.gain.value = kind === "hat" ? 0.25 : 0.45;
  s.connect(hp).connect(g);
  s.start(t);
}

/** A held tone made of harmonics (amplitudes for 1x, 2x, 3x ...). Call stop() to end it. */
export function holdTone(freq: number, harmonics: number[]): { update: (f: number, h: number[]) => void; stop: () => void } | null {
  const a = audio();
  if (!a) return null;
  if (a.state === "suspended") void a.resume();
  const g = a.createGain();
  g.gain.value = 0.2;
  g.connect(a.destination);
  const o = a.createOscillator();
  const wave = (h: number[]) => {
    const real = new Float32Array(h.length + 1);
    const imag = new Float32Array(h.length + 1);
    h.forEach((v, i) => { imag[i + 1] = v; });
    return a.createPeriodicWave(real, imag);
  };
  o.setPeriodicWave(wave(harmonics));
  o.frequency.value = freq;
  o.connect(g);
  o.start();
  return {
    update: (f, h) => { o.frequency.value = f; o.setPeriodicWave(wave(h)); },
    stop: () => { g.gain.setTargetAtTime(0.0001, a.currentTime, 0.05); o.stop(a.currentTime + 0.3); },
  };
}
