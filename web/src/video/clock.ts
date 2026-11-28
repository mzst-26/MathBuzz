// The player's clock: what is on screen and what is being said. Pure logic, no React and no DOM, so it is tested
// with a fake `say` (video/__tests__/clock.test.ts).
//
// A video is a list of CUES: the hook (intro card), then every beat of every scene (each beat's spoken line comes
// from the kit's fillRecipe; a beat advances when its line has been spoken, so the picture changes exactly when it is
// talked about), then the takeaways (recap card). A scene that is still being made is a single "pending" cue: the
// player waits there ("Scene 3 is being made…") and carries on by itself when it arrives (progressive playback).
// Failed scenes are skipped. Pause aborts the line being spoken; Play speaks that line again from its start.

export interface ClockScene { index: number; title: string; status: "ready" | "pending" | "failed"; beats: string[] }
export interface Cue { kind: "intro" | "beat" | "outro"; scene: number; beat: number; text: string; pending?: boolean }
export interface ClockSnap {
  playing: boolean; waiting: boolean; ended: boolean; started: boolean;
  pos: number; cue: Cue | null; caption: string; rate: number; cues: number;
}
export type SayFn = (text: string, opts: { signal: AbortSignal; rate: number }) => Promise<void>;
export type SleepFn = (ms: number, signal: AbortSignal) => Promise<void>;

export const RATES = [0.8, 1, 1.25, 1.5];
const sleep0: SleepFn = (ms, signal) => new Promise((res) => {
  const t = setTimeout(res, ms);
  signal.addEventListener("abort", () => { clearTimeout(t); res(); }, { once: true });
});

export function buildCues(scenes: ClockScene[], hook: string, takeaways: string[], complete: boolean): Cue[] {
  const out: Cue[] = [];
  if (hook.trim()) out.push({ kind: "intro", scene: -1, beat: 0, text: hook });
  for (const s of scenes) {
    if (s.status === "failed") continue;
    if (s.status === "pending" || !s.beats.length) { out.push({ kind: "beat", scene: s.index, beat: -1, text: "", pending: true }); continue; }
    s.beats.forEach((t, b) => out.push({ kind: "beat", scene: s.index, beat: b, text: t }));
  }
  if (complete && takeaways.length) out.push({ kind: "outro", scene: Number.MAX_SAFE_INTEGER, beat: 0, text: takeaways.join(" ") });
  return out;
}

export class SceneClock {
  private cues: Cue[] = [];
  private pos = 0;
  private playing = false;
  private waiting = false;
  private ended = false;
  private started = false;
  private complete = true;
  private rate = 1;
  private token = 0;
  private ac: AbortController | null = null;
  private wakers: (() => void)[] = [];
  private hook = "";
  private takeaways: string[] = [];

  constructor(private say: SayFn, private onChange: (s: ClockSnap) => void,
              private o: { pauseMs?: number; sleep?: SleepFn; wordsPerSecond?: number; minRead?: number; now?: () => number } = {}) {}

  snapshot(): ClockSnap {
    const cue = this.cues[this.pos] ?? null;
    return { playing: this.playing, waiting: this.waiting, ended: this.ended, started: this.started, pos: this.pos, cue,
             caption: cue && !cue.pending ? cue.text : "", rate: this.rate, cues: this.cues.length };
  }
  private emit() { this.onChange(this.snapshot()); }
  private wake() { const w = this.wakers; this.wakers = []; w.forEach((f) => f()); }
  private changed(token: number) {
    return new Promise<void>((res) => { this.wakers.push(res); if (token !== this.token) res(); });
  }

  load(scenes: ClockScene[], hook: string, takeaways: string[], complete: boolean, startScene?: number) {
    this.stopLoop();
    this.playing = false; this.ended = false; this.started = false; this.waiting = false;
    this.hook = hook; this.takeaways = takeaways; this.complete = complete;
    this.cues = buildCues(scenes, hook, takeaways, complete);
    this.pos = 0;
    if (startScene !== undefined) this.pos = Math.max(0, this.firstOf(startScene));
    this.emit();
  }
  /** New scene data while the video is still being made: keeps the position (a pending cue becomes beat 0). */
  update(scenes: ClockScene[], complete: boolean) {
    const cur = this.cues[this.pos];
    this.complete = complete;
    this.cues = buildCues(scenes, this.hook, this.takeaways, complete);
    if (cur) {
      let i = this.cues.findIndex((c) => c.kind === cur.kind && c.scene === cur.scene && (c.beat === cur.beat || (cur.pending && c.beat === 0) || c.pending));
      if (i < 0) i = this.cues.findIndex((c) => c.scene > cur.scene);
      this.pos = i < 0 ? this.cues.length : i;
    }
    this.emit();
    this.wake();
  }
  private firstOf(scene: number) { return this.cues.findIndex((c) => c.scene === scene); }
  private stopLoop() { this.token++; this.ac?.abort(); this.ac = null; this.wake(); }

  play() {
    if (this.playing) return;
    if (this.ended || this.pos >= this.cues.length) { this.pos = 0; this.ended = false; }
    this.playing = true; this.started = true;
    this.stopLoop();
    void this.loop(this.token);
    this.emit();
  }
  pause() {
    if (!this.playing) return;
    this.playing = false; this.waiting = false;
    this.stopLoop();
    this.emit();
  }
  toggle() { if (this.playing) this.pause(); else this.play(); }
  setRate(r: number) {
    this.rate = Math.max(0.5, Math.min(2, r));
    if (this.playing) { this.stopLoop(); void this.loop(this.token); }
    this.emit();
  }
  /** Jump to the start of a scene (its index in the video). */
  goScene(scene: number) {
    const i = this.firstOf(scene);
    if (i < 0) return;
    this.jump(i);
  }
  private jump(i: number) {
    this.pos = Math.max(0, Math.min(i, this.cues.length - 1));
    this.ended = false; this.started = true;
    if (this.playing) { this.stopLoop(); void this.loop(this.token); }
    this.emit();
  }
  private sceneStarts(): number[] {
    const starts: number[] = [];
    this.cues.forEach((c, i) => { if (i === 0 || c.scene !== this.cues[i - 1].scene) starts.push(i); });
    return starts;
  }
  next() {
    const starts = this.sceneStarts();
    const n = starts.find((i) => i > this.pos);
    if (n !== undefined) this.jump(n);
  }
  prev() {
    const starts = this.sceneStarts();
    const cur = [...starts].reverse().find((i) => i <= this.pos) ?? 0;
    // within the first beat of a scene → the previous scene; later → the start of this scene
    const target = this.pos === cur ? ([...starts].reverse().find((i) => i < cur) ?? 0) : cur;
    this.jump(target);
  }
  destroy() { this.playing = false; this.stopLoop(); this.wakers = []; }

  private async loop(token: number) {
    while (this.playing && token === this.token) {
      const cue = this.cues[this.pos];
      if (!cue || cue.pending) {
        if (!cue && this.complete) { this.playing = false; this.ended = true; this.waiting = false; this.emit(); return; }
        this.waiting = true; this.emit();
        await this.changed(token);
        continue;
      }
      if (this.waiting) { this.waiting = false; this.emit(); }
      const ac = new AbortController();
      this.ac = ac;
      const text = cue.text.trim();
      const now = this.o.now ?? (() => Date.now());
      const readMs = (text.split(/\s+/).length / ((this.o.wordsPerSecond ?? 2.6) * this.rate)) * 1000;
      try {
        const t0 = now();
        if (text) await this.say(text, { signal: ac.signal, rate: this.rate });
        else await (this.o.sleep ?? sleep0)(this.o.pauseMs ?? 700, ac.signal);
        // a voice that returns at once (none installed, muted): keep the line on screen long enough to read
        const min = text ? readMs * (this.o.minRead ?? 0.6) : 0;
        const left = min - (now() - t0);
        if (left > 50 && !ac.signal.aborted) await (this.o.sleep ?? sleep0)(left, ac.signal);
      } catch {
        if (token !== this.token || ac.signal.aborted) return;
        // the voice failed: keep the captions moving at reading speed instead of skipping through the video
        await (this.o.sleep ?? sleep0)(readMs, ac.signal);
      }
      if (token !== this.token || ac.signal.aborted) return;
      this.pos++;
      this.emit();
    }
  }
}
