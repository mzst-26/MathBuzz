import { describe, expect, it } from "vitest";
import { SceneClock, buildCues, type ClockScene, type ClockSnap } from "../clock";

// a fake voice: every line waits until the test finishes it (or it is aborted)
function fakeVoice() {
  const calls: { text: string; rate: number; signal: AbortSignal; done: () => void; fail: () => void }[] = [];
  const say = (text: string, o: { signal: AbortSignal; rate: number }) => new Promise<void>((res, rej) => {
    calls.push({ text, rate: o.rate, signal: o.signal, done: res, fail: () => rej(new Error("voice broke")) });
    o.signal.addEventListener("abort", () => res(), { once: true });
  });
  return { calls, say, last: () => calls[calls.length - 1] };
}
const flush = () => new Promise((r) => setTimeout(r, 0));
const S = (index: number, beats: string[], status: ClockScene["status"] = "ready"): ClockScene => ({ index, title: `S${index}`, status, beats });

describe("buildCues", () => {
  it("hook, every beat, then the takeaways; pending scenes are one cue; failed scenes are skipped", () => {
    const c = buildCues([S(0, ["a", "b"]), S(1, [], "pending"), S(2, ["x"], "failed")], "Hook?", ["T1.", "T2."], true);
    expect(c.map((x) => [x.kind, x.scene, x.beat, !!x.pending])).toEqual([
      ["intro", -1, 0, false], ["beat", 0, 0, false], ["beat", 0, 1, false], ["beat", 1, -1, true], ["outro", Number.MAX_SAFE_INTEGER, 0, false]]);
    expect(buildCues([S(0, ["a"])], "", ["T."], false).map((x) => x.kind)).toEqual(["beat"]); // recap only once complete
  });
});

describe("SceneClock", () => {
  it("advances a beat exactly when its line has been spoken, in order, then ends", async () => {
    const v = fakeVoice();
    const snaps: ClockSnap[] = [];
    const k = new SceneClock(v.say, (s) => snaps.push(s), { minRead: 0 });
    k.load([S(0, ["One a.", "One b."]), S(1, ["Two."])], "Hook line.", ["Take one.", "Take two."], true);
    k.play();
    await flush();
    expect(v.last().text).toBe("Hook line.");
    expect(k.snapshot().cue?.kind).toBe("intro");
    for (const want of ["One a.", "One b.", "Two.", "Take one. Take two."]) {
      v.last().done(); await flush();
      expect(v.last().text).toBe(want);
      expect(k.snapshot().caption).toBe(want);
    }
    expect(k.snapshot().cue?.scene).toBe(Number.MAX_SAFE_INTEGER);
    v.last().done(); await flush();
    expect(k.snapshot()).toMatchObject({ ended: true, playing: false });
    expect(v.calls.map((c) => c.rate)).toEqual([1, 1, 1, 1, 1]);
  });

  it("pause aborts the line; play speaks the same beat again from its start", async () => {
    const v = fakeVoice();
    const k = new SceneClock(v.say, () => {}, { minRead: 0 });
    k.load([S(0, ["A.", "B."])], "", [], true);
    k.play(); await flush();
    v.last().done(); await flush();
    expect(v.last().text).toBe("B.");
    const spoken = v.last();
    k.pause();
    expect(spoken.signal.aborted).toBe(true);
    expect(k.snapshot()).toMatchObject({ playing: false, caption: "B." });
    k.play(); await flush();
    expect(v.last().text).toBe("B.");
    expect(v.calls.length).toBe(3);
  });

  it("next/previous scene, jump to a scene, and speed", async () => {
    const v = fakeVoice();
    const k = new SceneClock(v.say, () => {}, { minRead: 0 });
    k.load([S(0, ["A1.", "A2."]), S(1, ["B1.", "B2."]), S(2, ["C1."])], "H.", [], true);
    k.play(); await flush();
    k.next(); await flush();
    expect(v.last().text).toBe("A1.");
    k.next(); await flush();
    expect(v.last().text).toBe("B1.");
    v.last().done(); await flush();
    expect(v.last().text).toBe("B2.");
    k.prev(); await flush();                       // inside scene 1 → its start
    expect(v.last().text).toBe("B1.");
    k.prev(); await flush();                       // at its start → the scene before
    expect(v.last().text).toBe("A1.");
    k.goScene(2); await flush();
    expect(v.last().text).toBe("C1.");
    k.setRate(1.5); await flush();
    expect(v.last()).toMatchObject({ text: "C1.", rate: 1.5 });
  });

  it("opens at a given scene (an edit opens at the scene that changed)", async () => {
    const v = fakeVoice();
    const k = new SceneClock(v.say, () => {}, { minRead: 0 });
    k.load([S(0, ["A."]), S(1, ["B."])], "H.", [], true, 1);
    k.play(); await flush();
    expect(v.last().text).toBe("B.");
  });

  it("waits at a scene that is still being made and carries on when it arrives", async () => {
    const v = fakeVoice();
    const k = new SceneClock(v.say, () => {}, { minRead: 0 });
    k.load([S(0, ["A."]), S(1, [], "pending")], "", ["T."], false);
    k.play(); await flush();
    v.last().done(); await flush();
    expect(k.snapshot()).toMatchObject({ waiting: true, playing: true });
    expect(v.calls.length).toBe(1);
    k.update([S(0, ["A."]), S(1, ["B1.", "B2."])], false);
    await flush();
    expect(k.snapshot().waiting).toBe(false);
    expect(v.last().text).toBe("B1.");
    v.last().done(); await flush();
    v.last().done(); await flush();
    expect(k.snapshot().waiting).toBe(true);        // not complete yet: the recap may still come
    k.update([S(0, ["A."]), S(1, ["B1.", "B2."])], true);
    await flush();
    expect(v.last().text).toBe("T.");
  });

  it("a broken voice keeps the captions moving at reading speed; empty beats pause briefly", async () => {
    const v = fakeVoice();
    const slept: number[] = [];
    const k = new SceneClock(v.say, () => {}, { sleep: async (ms) => { slept.push(ms); }, pauseMs: 500, minRead: 0 });
    k.load([S(0, ["One two three four five six.", "", "End."])], "", [], true);
    k.play(); await flush();
    v.last().fail(); await flush(); await flush();
    expect(slept[0]).toBeGreaterThan(1000);
    expect(slept[1]).toBe(500);
    expect(v.last().text).toBe("End.");
  });

  it("a voice that returns at once still leaves each line on screen for a reading time", async () => {
    const slept: number[] = [];
    let t = 0;
    const k = new SceneClock(async () => {}, () => {}, { sleep: async (ms) => { slept.push(ms); t += ms; }, now: () => t, wordsPerSecond: 2 });
    k.load([S(0, ["One two three four.", "Five six."])], "", [], true);
    k.setRate(1);
    k.play(); await flush(); await flush(); await flush();
    expect(slept).toEqual([1200, 600]);           // 60 % of 4 words at 2 words/s, then of 2 words
    expect(k.snapshot().ended).toBe(true);
  });
});
