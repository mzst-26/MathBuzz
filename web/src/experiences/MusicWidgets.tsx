// Music widgets: a playable keyboard, a chord explorer, an ear trainer and a metronome.
import { useEffect, useMemo, useRef, useState } from "react";
import { click, playNote, playNotes } from "./audio";
import { CHORDS, INTERVALS, NOTES, chordNotes, isBlack, midiOf, nameOf } from "./music";
import type { WidgetProps } from "./types";

// ---------------------------------------------------------------- keyboard
export function Keyboard({ from, octaves, lit, onPress }: { from: number; octaves: number; lit: Set<number>; onPress: (m: number) => void }) {
  const [down, setDown] = useState<number | null>(null);
  const keys: number[] = [];
  for (let m = from; m <= from + octaves * 12; m++) keys.push(m);
  const whites = keys.filter((m) => !isBlack(m));
  const press = (m: number) => { setDown(m); onPress(m); window.setTimeout(() => setDown((d) => (d === m ? null : d)), 180); };
  return (
    <div className="xp-kb" role="group" aria-label="Keyboard" style={{ ["--w" as string]: whites.length }}>
      {whites.map((m) => (
        <button key={m} type="button" className={`xp-w${lit.has(m) ? " on" : ""}${down === m ? " down" : ""}`} aria-label={nameOf(m)} onClick={() => press(m)}>
          {lit.has(m) || m % 12 === 0 ? <i>{nameOf(m).replace(/\d/, "")}</i> : null}
        </button>
      ))}
      {keys.filter(isBlack).map((m) => {
        const left = whites.filter((w) => w < m).length;
        return <button key={m} type="button" className={`xp-b${lit.has(m) ? " on" : ""}${down === m ? " down" : ""}`} aria-label={nameOf(m)} style={{ left: `calc(${left} * 100% / var(--w) - 100% / var(--w) * 0.3)` }} onClick={() => press(m)} />;
      })}
    </div>
  );
}

// ---------------------------------------------------------------- instrument
interface Group { label: string; notes: string[] }
interface InstrumentSpec { octaves: number; start: string; highlight: string[]; sequence?: Group[] }
export function Instrument({ spec, report }: WidgetProps<InstrumentSpec>) {
  const sequence = spec.sequence ?? [];
  const [now, setNow] = useState(0);
  const [running, setRunning] = useState(false);
  const timer = useRef(0);
  const lit = useMemo(() => new Set((sequence.length ? sequence[now]?.notes ?? [] : spec.highlight).map(midiOf)), [sequence, now, spec.highlight]);
  const played = useRef(0);
  const onPress = (m: number) => { playNote(m); if (++played.current === 8) report({ action: "played" }); };
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const pick = (i: number) => { setNow(i); playNotes(sequence[i].notes.map(midiOf)); };
  const runAll = () => {
    if (running) return;
    setRunning(true);
    const go = (i: number) => {
      if (i >= sequence.length) { setRunning(false); setNow(0); report({ action: "played" }); return; }
      setNow(i); playNotes(sequence[i].notes.map(midiOf));
      timer.current = window.setTimeout(() => go(i + 1), 1100);
    };
    go(0);
  };
  return (
    <div className="xp-body">
      {sequence.length ? (
        <div className="xp-seg" role="radiogroup" aria-label="Chords in order">
          {sequence.map((g, i) => <button key={i} type="button" role="radio" aria-checked={i === now} onClick={() => pick(i)}>{g.label}</button>)}
        </div>
      ) : null}
      <Keyboard from={midiOf(spec.start)} octaves={spec.octaves} lit={lit} onPress={onPress} />
      <div className="xp-row">
        {sequence.length ? <button type="button" className="xp-btn" disabled={running} onClick={runAll}>▶ Play them in order</button> : null}
        {lit.size ? <button type="button" className={sequence.length ? "xp-btn ghost" : "xp-btn"} onClick={() => playNotes([...lit].sort((a, b) => a - b), !sequence.length)}>▶ Play {sequence.length ? sequence[now]?.label : "the marked notes"}</button> : null}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- chord explorer
interface ChordSpec { root: string; qualities: string[]; chords?: string[] }
const QUALITY_OF: Record<string, string> = { "": "major", maj: "major", m: "minor", min: "minor", dim: "diminished", aug: "augmented", sus2: "sus2", sus4: "sus4", "7": "dominant7", maj7: "major7", m7: "minor7", min7: "minor7" };
function parseSymbol(sym: string): { root: string; quality: string } {
  const m = /^([A-G]#?)(.*)$/.exec(sym);
  return { root: m?.[1] ?? "C", quality: QUALITY_OF[m?.[2] ?? ""] ?? "major" };
}
export function ChordExplorer({ spec, report }: WidgetProps<ChordSpec>) {
  const listed = spec.chords ?? [];
  const [root, setRoot] = useState(listed.length ? parseSymbol(listed[0]).root : spec.root);
  const [q, setQ] = useState(listed.length ? parseSymbol(listed[0]).quality : spec.qualities[0]);
  const [sym, setSym] = useState(listed[0] ?? "");
  const tried = useRef(new Set<string>());
  const notes = chordNotes(root, q);
  const steps = (CHORDS[q] ?? []).slice(1).map((s, i) => `+${s - (CHORDS[q][i] ?? 0)}`);
  const play = (arp: boolean) => {
    playNotes(notes, arp);
    tried.current.add(sym || q);
    if (tried.current.size === (listed.length || spec.qualities.length)) report({ action: "explored" });
  };
  const choose = (c: string) => { const p = parseSymbol(c); setSym(c); setRoot(p.root); setQ(p.quality); playNotes(chordNotes(p.root, p.quality)); tried.current.add(c); if (tried.current.size === listed.length) report({ action: "explored" }); };
  return (
    <div className="xp-body">
      <div className="xp-seg" role="radiogroup" aria-label={listed.length ? "Chords" : "Chord quality"}>
        {listed.length
          ? listed.map((x) => <button key={x} type="button" role="radio" aria-checked={x === sym} onClick={() => choose(x)}>{x}</button>)
          : spec.qualities.map((x) => <button key={x} type="button" role="radio" aria-checked={x === q} onClick={() => { setQ(x); playNotes(chordNotes(root, x)); tried.current.add(x); }}>{x}</button>)}
      </div>
      <Keyboard from={midiOf("C4")} octaves={2} lit={new Set(notes)} onPress={(m) => playNote(m)} />
      <div className="xp-row">
        {listed.length ? null : <label className="xp-sel">Root <select value={root} onChange={(ev) => setRoot(ev.target.value)}>{NOTES.map((n) => <option key={n}>{n}</option>)}</select></label>}
        <span className="xp-dim" title="Semitone steps between the notes">{steps.join("  ")}</span>
        <span className="xp-grow" />
        <button type="button" className="xp-btn" onClick={() => play(false)}>▶ Chord</button>
        <button type="button" className="xp-btn ghost" onClick={() => play(true)}>Arpeggio</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- ear trainer
interface EarSpec { mode: "interval" | "chord"; items: string[]; rounds: number }
function makeRound(spec: EarSpec): { answer: string; notes: number[] } {
  const answer = spec.items[Math.floor(Math.random() * spec.items.length)];
  const base = 55 + Math.floor(Math.random() * 10);
  if (spec.mode === "chord") return { answer, notes: (CHORDS[answer] ?? [0, 4, 7]).map((s) => base + s) };
  return { answer, notes: [base, base + Math.max(0, INTERVALS.indexOf(answer))] };
}
export function EarTrainer({ spec, report }: WidgetProps<EarSpec>) {
  const [round, setRound] = useState(() => makeRound(spec));
  const [n, setN] = useState(1);
  const [score, setScore] = useState(0);
  const [picked, setPicked] = useState<string | null>(null);
  const done = n > spec.rounds;
  const hear = () => playNotes(round.notes, spec.mode === "interval");
  const pick = (x: string) => {
    if (picked) return;
    setPicked(x);
    const ok = x === round.answer;
    if (ok) setScore((s) => s + 1);
    report({ action: "answer", correct: ok });
  };
  const next = () => {
    if (n === spec.rounds) report({ action: "finished", score: score / spec.rounds });
    setN(n + 1); setPicked(null); const r = makeRound(spec); setRound(r);
    if (n < spec.rounds) window.setTimeout(() => playNotes(r.notes, spec.mode === "interval"), 150);
  };
  if (done) {
    return (
      <div className="xp-body xp-center">
        <div className="xp-score">{score}<small>/{spec.rounds}</small></div>
        <button type="button" className="xp-btn" onClick={() => { setN(1); setScore(0); setPicked(null); setRound(makeRound(spec)); }}>Again</button>
      </div>
    );
  }
  return (
    <div className="xp-body">
      <div className="xp-row"><button type="button" className="xp-play" onClick={hear} aria-label="Play the sound">▶</button>
        <div className="xp-dots" aria-label={`Round ${n} of ${spec.rounds}`}>{Array.from({ length: spec.rounds }, (_, i) => <i key={i} className={i < n - 1 ? "done" : i === n - 1 ? "now" : ""} />)}</div></div>
      <div className="xp-choices">
        {spec.items.map((x) => (
          <button key={x} type="button" disabled={!!picked} className={picked ? (x === round.answer ? "right" : x === picked ? "wrong" : "") : ""} onClick={() => pick(x)}>{x}</button>
        ))}
      </div>
      {picked ? <div className="xp-row"><button type="button" className="xp-btn ghost" onClick={hear}>Hear again</button><span className="xp-grow" /><button type="button" className="xp-btn" onClick={next}>Next</button></div> : null}
    </div>
  );
}

// ---------------------------------------------------------------- metronome
interface MetroSpec { bpm: number; beats: number }
export function Metronome({ spec, report }: WidgetProps<MetroSpec>) {
  const [bpm, setBpm] = useState(spec.bpm);
  const [beats, setBeats] = useState(spec.beats);
  const [on, setOn] = useState(false);
  const [beat, setBeat] = useState(-1);
  useEffect(() => {
    if (!on) { setBeat(-1); return; }
    let i = 0;
    const tick = () => { click(i % beats === 0); setBeat(i % beats); i++; };
    tick();
    const t = window.setInterval(tick, 60000 / bpm);
    return () => window.clearInterval(t);
  }, [on, bpm, beats]);
  return (
    <div className="xp-body">
      <div className="xp-beats" aria-hidden="true">{Array.from({ length: beats }, (_, i) => <i key={i} className={`${i === 0 ? "acc" : ""}${i === beat ? " now" : ""}`} />)}</div>
      <div className="xp-row">
        <button type="button" className="xp-play" aria-label={on ? "Stop" : "Start"} onClick={() => { setOn(!on); if (!on) report({ action: "started" }); }}>{on ? "■" : "▶"}</button>
        <label className="xp-slider"><b>{bpm} bpm</b><input type="range" min={30} max={240} value={bpm} onChange={(ev) => setBpm(Number(ev.target.value))} /></label>
        <label className="xp-sel">Beats <select value={beats} onChange={(ev) => setBeats(Number(ev.target.value))}>{[2, 3, 4, 5, 6, 7].map((b) => <option key={b}>{b}</option>)}</select></label>
      </div>
    </div>
  );
}
