// A tiny offline synth for the music renderer: triangle waves with a soft envelope, no samples to download.
import type { NoteEvent } from "./abcMusic";

let shared: AudioContext | null = null;

function context(): AudioContext | null {
  if (typeof window === "undefined" || typeof window.AudioContext !== "function") {
    return null;
  }
  if (!shared) {
    shared = new window.AudioContext();
  }
  return shared;
}

function hertz(midi: number): number {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

// Play events at a tempo in quarter notes per minute; returns a stop function and the length in seconds
export function playEvents(events: NoteEvent[], tempo: number): { stop: () => void; seconds: number } {
  const ctx = context();
  if (!ctx || events.length === 0) {
    return { stop: () => undefined, seconds: 0 };
  }
  void ctx.resume();
  const beat = 60 / Math.max(20, tempo);
  const start = ctx.currentTime + 0.05;
  const master = ctx.createGain();
  master.gain.value = 0.25;
  master.connect(ctx.destination);
  let end = 0;
  for (const e of events) {
    const at = start + e.start * beat;
    const length = Math.max(0.08, e.length * beat * 0.95);
    for (const midi of e.midi) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.value = hertz(midi);
      gain.gain.setValueAtTime(0, at);
      gain.gain.linearRampToValueAtTime(0.9 / e.midi.length, at + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.001, at + length);
      osc.connect(gain);
      gain.connect(master);
      osc.start(at);
      osc.stop(at + length + 0.02);
    }
    end = Math.max(end, e.start * beat + length);
  }
  return { stop: () => master.disconnect(), seconds: end };
}
