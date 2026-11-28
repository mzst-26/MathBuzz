// More music widgets: a fretboard you can pluck, the same notes on staff + keyboard + fretboard, a drum grid
// and a sound lab (harmonics make the timbre). Sound is made in the browser (audio.ts).
import { useEffect, useMemo, useRef, useState, type ReactElement } from "react";
import { drum, holdTone, pluck, playNote, playNotes } from "./audio";
import { GUITAR_SHAPES, NOTES, TUNINGS, midiOf, nameOf, staffStep } from "./music";
import { Keyboard } from "./MusicWidgets";
import type { WidgetProps } from "./types";

// ---------------------------------------------------------------- fretboard
interface FretSpec { instrument: string; frets: number; highlight: string[]; shape: string; shapes?: string[]; labels: boolean }
export function FretboardView({ instrument, frets, marks, shape, labels, onPluck }: { instrument: string; frets: number; marks: Set<string>; shape: number[] | null; labels: boolean; onPluck: (midi: number) => void }) {
  const t = TUNINGS[instrument] ?? TUNINGS.guitar;
  const n = t.strings.length;
  const W = 640, H = 40 + n * 28, left = 36, fw = (W - left - 10) / frets;
  const dots = [3, 5, 7, 9, 12, 15];
  const cells: ReactElement[] = [];
  for (let s = 0; s < n; s++) {
    const y = 24 + (n - 1 - s) * 28;
    for (let f = 0; f <= frets; f++) {
      const midi = t.strings[s] + f;
      const pc = NOTES[midi % 12];
      const lit = shape ? shape[s] === f : marks.has(pc);
      const x = f === 0 ? 18 : left + (f - 0.5) * fw;
      cells.push(
        <g key={`${s}-${f}`} className="xp-fb-cell" onClick={() => onPluck(midi)} role="button" aria-label={`${nameOf(midi)}`}>
          <rect x={x - fw / 2} y={y - 14} width={fw} height={28} fill="transparent" />
          {lit ? <circle cx={x} cy={y} r={10} className="xp-fb-dot" /> : null}
          {lit && labels ? <text x={x} y={y + 3.5} textAnchor="middle" className="xp-fb-txt">{pc}</text> : null}
        </g>,
      );
    }
  }
  return (
    <svg className="xp-fb" viewBox={`0 0 ${W} ${H}`} role="group" aria-label={`${t.name} fretboard`}>
      <rect x={left} y={16} width={W - left - 10} height={(n - 1) * 28 + 16} rx={4} className="xp-fb-wood" />
      {Array.from({ length: frets + 1 }, (_, f) => <line key={f} x1={left + f * fw} x2={left + f * fw} y1={16} y2={16 + (n - 1) * 28 + 16} className={f === 0 ? "xp-fb-nut" : "xp-fb-fret"} />)}
      {Array.from({ length: n }, (_, i) => <line key={i} x1={left} x2={W - 10} y1={24 + i * 28} y2={24 + i * 28} className="xp-fb-string" style={{ strokeWidth: 1 + (n - 1 - i) * 0.4 }} />)}
      {dots.filter((d) => d <= frets).map((d) => <circle key={d} cx={left + (d - 0.5) * fw} cy={H - 12} r={d === 12 ? 0 : 3} className="xp-fb-inlay" />)}
      {cells}
    </svg>
  );
}
export function Fretboard({ spec, report }: WidgetProps<FretSpec>) {
  const [instrument, setInstrument] = useState(spec.instrument);
  const [labels, setLabels] = useState(spec.labels);
  const [picked, setPicked] = useState(spec.shape);
  const shapes = spec.shapes ?? [];
  const shape = picked && GUITAR_SHAPES[picked] && instrument === "guitar" ? GUITAR_SHAPES[spec.shape] : null;
  const marks = useMemo(() => new Set(spec.highlight), [spec.highlight]);
  const plucks = useRef(0);
  const t = TUNINGS[instrument] ?? TUNINGS.guitar;
  const strum = () => {
    if (shape) shape.forEach((f, s) => { if (f >= 0) pluck(t.strings[s] + f, s * 0.07); });
    else [...marks].forEach((pc, i) => pluck(midiOf(`${pc}3`), i * 0.12));
    report({ action: "strum" });
  };
  return (
    <div className="xp-body">
      {shapes.length > 1 ? <div className="xp-seg" role="radiogroup" aria-label="Chord shapes">{shapes.map((x) => <button key={x} type="button" role="radio" aria-checked={x === picked} onClick={() => { setPicked(x); const g = GUITAR_SHAPES[x]; const tt = TUNINGS.guitar; if (g) g.forEach((f, i) => { if (f >= 0) pluck(tt.strings[i] + f, i * 0.07); }); }}>{x}</button>)}</div> : null}
      {shape ? <div className="xp-dim">Chord shape: <b>{picked}</b> (x = muted string)</div> : null}
      <FretboardView instrument={instrument} frets={spec.frets} marks={marks} shape={shape} labels={labels} onPluck={(m) => { pluck(m); if (++plucks.current === 6) report({ action: "played" }); }} />
      <div className="xp-row">
        <div className="xp-seg" role="radiogroup" aria-label="Instrument">
          {Object.keys(TUNINGS).map((k) => <button key={k} type="button" role="radio" aria-checked={instrument === k} onClick={() => setInstrument(k)}>{TUNINGS[k].name}</button>)}
        </div>
        <label className="xp-sel"><input type="checkbox" checked={labels} onChange={(e) => setLabels(e.target.checked)} /> Note names</label>
        <span className="xp-grow" />
        {(shape || marks.size) ? <button type="button" className="xp-btn" onClick={strum}>▶ {shape ? "Strum" : "Play the marked notes"}</button> : null}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- one idea on staff, keyboard and fretboard
interface MapSpec { notes: string[]; show: string[] }
function Staff({ notes }: { notes: number[] }) {
  const W = 300, H = 120, top = 30, gap = 8;
  const y = (step: number) => top + 4 * gap - step * (gap / 2);
  return (
    <svg className="xp-staff" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Notes on the treble staff">
      {[0, 1, 2, 3, 4].map((i) => <line key={i} x1={8} x2={W - 8} y1={top + i * gap} y2={top + i * gap} className="xp-staff-line" />)}
      <text x={14} y={top + 4 * gap + 6} className="xp-clef">𝄞</text>
      {notes.map((m, i) => {
        const { step, sharp } = staffStep(m);
        const x = 70 + i * 44;
        const ledger: number[] = [];
        if (step <= -2) for (let s = -2; s >= step; s -= 2) ledger.push(s);
        if (step >= 10) for (let s = 10; s <= step; s += 2) ledger.push(s);
        return (
          <g key={i}>
            {ledger.map((s) => <line key={s} x1={x - 11} x2={x + 11} y1={y(s)} y2={y(s)} className="xp-staff-line" />)}
            {sharp ? <text x={x - 20} y={y(step) + 5} className="xp-acc">♯</text> : null}
            <ellipse cx={x} cy={y(step)} rx={7} ry={5} transform={`rotate(-20 ${x} ${y(step)})`} className="xp-note" />
            <line x1={x + 6.5} x2={x + 6.5} y1={y(step)} y2={y(step) - 26} className="xp-stem" />
          </g>
        );
      })}
    </svg>
  );
}
export function NoteMap({ spec, report }: WidgetProps<MapSpec>) {
  const midis = useMemo(() => spec.notes.map(midiOf), [spec.notes]);
  const lit = useMemo(() => new Set(midis), [midis]);
  const pcs = useMemo(() => new Set(midis.map((m) => NOTES[m % 12])), [midis]);
  const lo = Math.min(...midis);
  const from = Math.floor(lo / 12) * 12;
  const played = useRef(false);
  const play = (arp: boolean) => { playNotes(midis, arp); if (!played.current) { played.current = true; report({ action: "played" }); } };
  return (
    <div className="xp-body">
      <div className="xp-names">{spec.notes.map((n) => <b key={n}>{n}</b>)}</div>
      {spec.show.includes("staff") ? <Staff notes={midis} /> : null}
      {spec.show.includes("piano") ? <Keyboard from={from} octaves={Math.max(1, Math.ceil((Math.max(...midis) - from) / 12))} lit={lit} onPress={(m) => playNote(m)} /> : null}
      {spec.show.includes("guitar") ? <FretboardView instrument="guitar" frets={12} marks={pcs} shape={null} labels onPluck={(m) => pluck(m)} /> : null}
      <div className="xp-row">
        <button type="button" className="xp-btn" onClick={() => play(false)}>▶ Together</button>
        <button type="button" className="xp-btn ghost" onClick={() => play(true)}>One by one</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- drum grid
interface DrumSpec { steps: number; bpm: number; tracks: { name: "kick" | "snare" | "hat"; pattern: string }[] }
export function RhythmGrid({ spec, report }: WidgetProps<DrumSpec>) {
  const [grid, setGrid] = useState<boolean[][]>(() => spec.tracks.map((t) => Array.from({ length: spec.steps }, (_, i) => t.pattern[i] === "x")));
  const [bpm, setBpm] = useState(spec.bpm);
  const [on, setOn] = useState(false);
  const [pos, setPos] = useState(-1);
  const ref = useRef(grid);
  ref.current = grid;
  useEffect(() => {
    if (!on) { setPos(-1); return; }
    let i = 0;
    const tick = () => {
      ref.current.forEach((row, r) => { if (row[i % spec.steps]) drum(spec.tracks[r].name); });
      setPos(i % spec.steps);
      i++;
    };
    tick();
    const t = window.setInterval(tick, 60000 / bpm / 2);
    return () => window.clearInterval(t);
  }, [on, bpm, spec.steps, spec.tracks]);
  const toggle = (r: number, c: number) => {
    setGrid(grid.map((row, ri) => (ri === r ? row.map((v, ci) => (ci === c ? !v : v)) : row)));
    if (!grid[r][c]) drum(spec.tracks[r].name);
    report({ action: "edit" });
  };
  return (
    <div className="xp-body">
      <div className="xp-drums">
        {spec.tracks.map((t, r) => (
          <div key={r} className="xp-drow"><span>{t.name}</span>
            {grid[r].map((v, c) => <button key={c} type="button" aria-pressed={v} aria-label={`${t.name} step ${c + 1}`} className={`${v ? "on" : ""}${c === pos ? " now" : ""}${c % 4 === 0 ? " beat" : ""}`} onClick={() => toggle(r, c)} />)}
          </div>
        ))}
      </div>
      <div className="xp-row">
        <button type="button" className="xp-play" aria-label={on ? "Stop" : "Play"} onClick={() => { setOn(!on); if (!on) report({ action: "started" }); }}>{on ? "■" : "▶"}</button>
        <label className="xp-slider"><b>{bpm} bpm</b><input type="range" min={50} max={180} value={bpm} onChange={(e) => setBpm(Number(e.target.value))} /></label>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- sound lab
interface LabSpec { freq: number; harmonics: number[] }
const PRESETS: Record<string, (n: number) => number> = {
  sine: (n) => (n === 1 ? 1 : 0), saw: (n) => 1 / n, square: (n) => (n % 2 ? 1 / n : 0), triangle: (n) => (n % 2 ? 1 / (n * n) : 0),
};
export function SoundLab({ spec, report }: WidgetProps<LabSpec>) {
  const [freq, setFreq] = useState(spec.freq);
  const [h, setH] = useState(spec.harmonics);
  const tone = useRef<ReturnType<typeof holdTone>>(null);
  const [on, setOn] = useState(false);
  useEffect(() => { tone.current?.update(freq, h); }, [freq, h]);
  useEffect(() => () => tone.current?.stop(), []);
  const toggle = () => {
    if (on) { tone.current?.stop(); tone.current = null; setOn(false); return; }
    tone.current = holdTone(freq, h);
    setOn(true);
    report({ action: "started" });
  };
  const W = 360, H = 90;
  let d = "";
  for (let i = 0; i <= 180; i++) {
    const x = (i / 180) * 2 * Math.PI * 2;
    let y = 0;
    h.forEach((a, k) => { y += a * Math.sin((k + 1) * x); });
    const norm = Math.max(1, h.reduce((s, a) => s + Math.abs(a), 0));
    d += `${i ? "L" : "M"}${(i / 180) * W},${H / 2 - (y / norm) * (H / 2 - 6)}`;
  }
  return (
    <div className="xp-body">
      <svg className="xp-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="The wave"><line x1={0} x2={W} y1={H / 2} y2={H / 2} className="ax" /><path d={d} className="fn" /></svg>
      <div className="xp-harm" aria-label="Harmonics">
        {h.map((a, i) => <label key={i}><input type="range" min={0} max={1} step={0.02} value={a} aria-label={`Harmonic ${i + 1}`} onChange={(e) => { const n = h.slice(); n[i] = Number(e.target.value); setH(n); }} /><small>{i + 1}</small></label>)}
      </div>
      <div className="xp-row">
        <button type="button" className="xp-play" aria-label={on ? "Stop" : "Play"} onClick={toggle}>{on ? "■" : "▶"}</button>
        <label className="xp-slider"><b>{Math.round(freq)} Hz</b><input type="range" min={80} max={880} value={freq} onChange={(e) => setFreq(Number(e.target.value))} /></label>
      </div>
      <div className="xp-seg" aria-label="Presets">
        {Object.keys(PRESETS).map((k) => <button key={k} type="button" onClick={() => setH(h.map((_, i) => PRESETS[k](i + 1)))}>{k}</button>)}
      </div>
    </div>
  );
}
