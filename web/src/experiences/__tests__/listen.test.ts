import { describe, expect, it } from "vitest";
import { judge, segments } from "../listen";
import { freqOf, midiOf } from "../music";

const RATE = 22050;
function play(chords: string[][], seconds = 0.9, gap = 0.25): Float32Array {
  const out = new Float32Array(Math.floor((chords.length * (seconds + gap) + 0.5) * RATE));
  let t0 = 0.3;
  for (const notes of chords) {
    for (const n of notes) {
      const f = freqOf(midiOf(n));
      for (let i = 0; i < seconds * RATE; i++) {
        const t = i / RATE, env = Math.exp(-2.2 * t) * Math.min(1, t * 200);
        let v = 0;
        for (let h = 1; h <= 4; h++) v += Math.sin(2 * Math.PI * f * h * t) / h ** 1.3;
        out[Math.floor(t0 * RATE) + i] += 0.12 * env * v;
      }
    }
    t0 += seconds + gap;
  }
  return out;
}
const C = ["C4", "E4", "G4"], G = ["G3", "B3", "D4"], Am = ["A3", "C4", "E4"], F = ["F3", "A3", "C4"];
const expected = [{ label: "C", notes: C }, { label: "G", notes: G }, { label: "Am", notes: Am }, { label: "F", notes: F }];

describe("listening to a played passage", () => {
  it("finds the separate chords", () => {
    const heard = segments(play([C, G, Am, F]), RATE);
    expect(heard.length).toBe(4);
  });
  it("accepts the right chords in order", () => {
    const v = judge(expected, segments(play([C, G, Am, F]), RATE));
    expect(v.ok).toBe(true);
  });
  it("says what was different when a chord is wrong", () => {
    const v = judge(expected, segments(play([C, G, F, F]), RATE));
    expect(v.ok).toBe(false);
    expect(v.tips.join(" ")).toMatch(/Am/);
  });
  it("tells you when nothing was played", () => {
    const v = judge(expected, segments(new Float32Array(RATE * 2), RATE));
    expect(v.ok).toBe(false);
    expect(v.summary).toMatch(/could not hear/);
  });
  it("checks single notes", () => {
    const single = [{ label: "C4", notes: ["C4"] }, { label: "E4", notes: ["E4"] }, { label: "G4", notes: ["G4"] }];
    expect(judge(single, segments(play([["C4"], ["E4"], ["G4"]]), RATE)).ok).toBe(true);
    expect(judge(single, segments(play([["C4"], ["G4"], ["E4"]]), RATE)).ok).toBe(false);
  });
});
