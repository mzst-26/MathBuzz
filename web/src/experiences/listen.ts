// Listens to a recording and says which notes or chords were played, in what order. Everything runs in the browser.
import { NOTES } from "./music";

export interface Heard { start: number; end: number; chroma: number[]; names: string[] }
export interface Target { label: string; notes: string[] }
export interface Verdict {
  ok: boolean; heard: Heard[]; matched: (number | null)[]; score: number; summary: string; tips: string[];
}

const N = 8192, HOP = 2048;

function fft(re: Float64Array, im: Float64Array) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { const a = re[i]; re[i] = re[j]; re[j] = a; const b = im[i]; im[i] = im[j]; im[j] = b; }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const ang = (-2 * Math.PI) / len, wr = Math.cos(ang), wi = Math.sin(ang);
    for (let i = 0; i < n; i += len) {
      let cr = 1, ci = 0;
      for (let k = 0; k < len / 2; k++) {
        const ur = re[i + k], ui = im[i + k];
        const vr = re[i + k + len / 2] * cr - im[i + k + len / 2] * ci;
        const vi = re[i + k + len / 2] * ci + im[i + k + len / 2] * cr;
        re[i + k] = ur + vr; im[i + k] = ui + vi;
        re[i + k + len / 2] = ur - vr; im[i + k + len / 2] = ui - vi;
        const nr = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = nr;
      }
    }
  }
}

const hann = (() => { const w = new Float64Array(N); for (let i = 0; i < N; i++) w[i] = 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (N - 1)); return w; })();

/** The strength of each of the twelve pitch classes in the frame that starts at `from`. */
export function chromaAt(x: Float32Array, from: number, rate: number): number[] {
  const re = new Float64Array(N), im = new Float64Array(N);
  for (let i = 0; i < N; i++) re[i] = (x[from + i] ?? 0) * hann[i];
  fft(re, im);
  const mag = new Float64Array(N / 2);
  let top = 0;
  for (let k = 1; k < N / 2; k++) { mag[k] = Math.hypot(re[k], im[k]); }
  const lo = Math.ceil((90 * N) / rate), hi = Math.floor((2200 * N) / rate);
  for (let k = lo; k <= hi; k++) top = Math.max(top, mag[k]);
  const chroma = new Array(12).fill(0);
  if (top <= 0) return chroma;
  for (let k = lo + 1; k < hi; k++) {
    if (mag[k] > mag[k - 1] && mag[k] >= mag[k + 1] && mag[k] > 0.08 * top) {
      const f = (k * rate) / N;
      const midi = Math.round(69 + 12 * Math.log2(f / 440));
      chroma[((midi % 12) + 12) % 12] += mag[k];
    }
  }
  const m = Math.max(...chroma);
  return m > 0 ? chroma.map((v) => v / m) : chroma;
}

const pcOf = (note: string) => NOTES.indexOf(note.replace(/\d/g, ""));
const namesOf = (chroma: number[], limit: number, min: number) =>
  chroma.map((v, i) => ({ v, i })).filter((p) => p.v >= min).sort((a, b) => b.v - a.v).slice(0, limit).map((p) => NOTES[p.i]);

/** The separate sounds in a recording, found from rises in loudness, each with its pitch classes. */
export function segments(x: Float32Array, rate: number): Heard[] {
  const blocks = Math.floor(x.length / HOP);
  const rms: number[] = [];
  for (let b = 0; b < blocks; b++) {
    let s = 0;
    for (let i = 0; i < HOP; i++) s += x[b * HOP + i] ** 2;
    rms.push(Math.sqrt(s / HOP));
  }
  if (!rms.length) return [];
  const sorted = [...rms].sort((a, b) => a - b);
  const floor = sorted[Math.floor(sorted.length * 0.2)];
  const peak = sorted[sorted.length - 1];
  const gate = Math.max(0.008, floor * 3, peak * 0.12);
  const minGap = Math.ceil((0.22 * rate) / HOP);
  const onsets: number[] = [];
  for (let b = 0; b < blocks; b++) {
    const prev = ((rms[b - 1] ?? 0) + (rms[b - 2] ?? 0) + (rms[b - 3] ?? 0)) / 3;
    const rising = rms[b] > gate && rms[b] > 1.7 * Math.max(prev, gate * 0.3);
    if (rising && (!onsets.length || b - onsets[onsets.length - 1] >= minGap)) onsets.push(b);
  }
  const out: Heard[] = [];
  onsets.forEach((b0, i) => {
    let b1 = i + 1 < onsets.length ? onsets[i + 1] : blocks;
    let end = b0 + 1;
    while (end < b1 && rms[end] > rms[b0] * 0.12) end++;
    b1 = Math.min(b1, end);
    if (b1 - b0 < 2) return;
    const acc = new Array(12).fill(0);
    let used = 0;
    const last = Math.max(b0 + 1, b1 - 4);
    for (let f = b0 + 1; f <= last; f += 1) {
      if ((f * HOP + N) > x.length + HOP) break;
      const c = chromaAt(x, f * HOP, rate);
      for (let k = 0; k < 12; k++) acc[k] += c[k];
      used++;
    }
    if (!used) return;
    const m = Math.max(...acc);
    const chroma = acc.map((v) => (m > 0 ? v / m : 0));
    out.push({ start: (b0 * HOP) / rate, end: (b1 * HOP) / rate, chroma, names: namesOf(chroma, 4, 0.5) });
  });
  return out;
}

/** True when one heard sound is the one the target asks for. */
export function fits(target: Target, heard: Heard): boolean {
  const want = [...new Set(target.notes.map(pcOf))].filter((p) => p >= 0);
  if (!want.length) return false;
  const c = heard.chroma;
  if (want.length === 1) return c[want[0]] >= 0.85;
  for (const p of want) if (c[p] < 0.4) return false;
  for (let p = 0; p < 12; p++) if (!want.includes(p) && c[p] >= 0.6) return false;
  return true;
}

/** Lines the expected passage up with what was heard, so one extra or missed sound does not spoil the rest. */
export function align(expected: Target[], heard: Heard[]): (number | null)[] {
  const n = expected.length, m = heard.length;
  const L: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = fits(expected[i], heard[j]) ? 1 + L[i + 1][j + 1] : Math.max(L[i + 1][j], L[i][j + 1]);
  const out: (number | null)[] = new Array(n).fill(null);
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (fits(expected[i], heard[j]) && L[i][j] === 1 + L[i + 1][j + 1]) { out[i] = j; i++; j++; }
    else if (L[i + 1][j] >= L[i][j + 1]) i++;
    else j++;
  }
  return out;
}

export function judge(expected: Target[], heard: Heard[]): Verdict {
  const matched = align(expected, heard);
  const got = matched.filter((x) => x !== null).length;
  const tips: string[] = [];
  const said = heard.map((h) => h.names.join(" ")).join(", then ");
  if (!heard.length) {
    return { ok: false, heard, matched, score: 0, summary: "I could not hear anything to listen to.",
      tips: ["Press Record, wait a moment, then play. Hold the instrument near the microphone and play at a normal volume."] };
  }
  const ok = got === expected.length && heard.length <= expected.length + 1;
  const score = got / expected.length;
  let summary: string;
  if (ok) summary = `Yes, that matches. I heard ${said}, the same as ${expected.map((e) => e.label).join(", ")}.`;
  else if (got === expected.length) summary = `You played all of it, but with ${heard.length - expected.length} extra sound${heard.length - expected.length === 1 ? "" : "s"}. I heard ${said}.`;
  else summary = `Close, but not the same yet: ${got} of ${expected.length} matched. I heard ${said}.`;
  expected.forEach((e, i) => {
    if (matched[i] === null) tips.push(`${e.label} (${e.notes.map((n) => n.replace(/\d/, "")).join(" ")}) was not heard where it should be.`);
  });
  if (heard.length < expected.length) tips.push(`I heard ${heard.length} separate sound${heard.length === 1 ? "" : "s"} but the passage has ${expected.length}. Play each one on its own and let it ring before the next.`);
  if (heard.length > expected.length + 1) tips.push("There were extra sounds. Mute the strings or keys you are not using and keep the pace steady.");
  if (!ok) tips.push("Timing and loudness are not judged here, only which notes were played and in what order.");
  return { ok, heard, matched, score, summary, tips };
}
