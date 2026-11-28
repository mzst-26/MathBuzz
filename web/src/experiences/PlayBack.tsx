// Play it back: the learner plays the passage on a real instrument, the microphone listens, and the page says whether it
// matches, what differed, and what to try. The listening happens in the browser, no sound leaves the computer.
import { useEffect, useRef, useState } from "react";
import { playNotes } from "./audio";
import { judge, segments, type Target, type Verdict } from "./listen";
import { midiOf } from "./music";
import type { WidgetProps } from "./types";

interface PlaySpec { prompt: string; expected: Target[]; tempo: number }

export function PlayBack({ spec, report }: WidgetProps<PlaySpec>) {
  const [phase, setPhase] = useState<"idle" | "recording" | "done">("idle");
  const [level, setLevel] = useState(0);
  const [secs, setSecs] = useState(0);
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [problem, setProblem] = useState("");
  const [self, setSelf] = useState(false);
  const rec = useRef<{ stop: () => void } | null>(null);
  const timer = useRef(0);
  useEffect(() => () => { rec.current?.stop(); window.clearTimeout(timer.current); }, []);
  const gap = (60 / spec.tempo) * 2;

  const hear = () => {
    window.clearTimeout(timer.current);
    const go = (i: number) => {
      if (i >= spec.expected.length) return;
      playNotes(spec.expected[i].notes.map(midiOf));
      timer.current = window.setTimeout(() => go(i + 1), gap * 1000);
    };
    go(0);
  };

  const start = async () => {
    setProblem(""); setVerdict(null); setSelf(false);
    if (!navigator.mediaDevices?.getUserMedia) { setProblem("This browser cannot use a microphone here."); return; }
    let stream: MediaStream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); }
    catch { setProblem("The microphone was not allowed. Allow it for this page, or use the self-check below."); return; }
    const ctx = new AudioContext();
    const src = ctx.createMediaStreamSource(stream);
    const proc = ctx.createScriptProcessor(4096, 1, 1);
    const mute = ctx.createGain(); mute.gain.value = 0;
    const chunks: Float32Array[] = [];
    proc.onaudioprocess = (e) => {
      const d = e.inputBuffer.getChannelData(0);
      chunks.push(new Float32Array(d));
      let s = 0; for (let i = 0; i < d.length; i++) s += d[i] * d[i];
      setLevel(Math.min(1, Math.sqrt(s / d.length) * 8));
    };
    src.connect(proc); proc.connect(mute); mute.connect(ctx.destination);
    const began = Date.now();
    const tick = window.setInterval(() => setSecs(Math.floor((Date.now() - began) / 1000)), 500);
    const limit = window.setTimeout(() => finish(), Math.min(30, spec.expected.length * gap + 8) * 1000);
    let over = false;
    const finish = () => {
      if (over) return;
      over = true;
      window.clearInterval(tick); window.clearTimeout(limit);
      proc.disconnect(); src.disconnect(); stream.getTracks().forEach((t) => t.stop());
      const total = chunks.reduce((n, c) => n + c.length, 0);
      const all = new Float32Array(total);
      let at = 0; for (const c of chunks) { all.set(c, at); at += c.length; }
      const rate = ctx.sampleRate;
      ctx.close().catch(() => undefined);
      const v = judge(spec.expected, segments(all, rate));
      setVerdict(v); setPhase("done"); setLevel(0); rec.current = null;
      report({ action: "played-back", correct: v.ok, score: v.score });
    };
    rec.current = { stop: finish };
    setPhase("recording"); setSecs(0);
  };

  return (
    <div className="xp-body xp-playback">
      {spec.prompt ? <p className="xp-dim">{spec.prompt}</p> : null}
      <div className="xp-seg xp-targets" aria-label="What to play">
        {spec.expected.map((e, i) => {
          const m = verdict?.matched[i];
          return <span key={i} className={`xp-note${verdict ? (m !== null && m !== undefined ? " ok" : " miss") : ""}`}>{verdict ? (m !== null && m !== undefined ? "✓ " : "✗ ") : ""}{e.label}<small>{e.notes.map((n) => n.replace(/\d/, "")).join(" ")}</small></span>;
        })}
      </div>
      <div className="xp-row">
        <button type="button" className="xp-btn ghost" onClick={hear} disabled={phase === "recording"}>▶ Hear it first</button>
        {phase === "recording"
          ? <button type="button" className="xp-btn rec" onClick={() => rec.current?.stop()}>■ Stop ({secs}s)</button>
          : <button type="button" className="xp-btn" onClick={start}>● {phase === "done" ? "Record again" : "Record and play it"}</button>}
        {phase === "recording" ? <span className="xp-meter" aria-label="Input level"><i style={{ width: `${Math.round(level * 100)}%` }} /></span> : null}
      </div>
      {problem ? <p className="xp-warn" role="alert">{problem}</p> : null}
      {verdict ? (
        <div className={`xp-verdict${verdict.ok ? " ok" : ""}`} role="status">
          <b>{verdict.ok ? "That matches." : "Not quite yet."}</b> {verdict.summary}
          {verdict.tips.length ? <ul>{verdict.tips.map((t, i) => <li key={i}>{t}</li>)}</ul> : null}
        </div>
      ) : null}
      {problem && !verdict ? (
        <label className="xp-sel"><input type="checkbox" checked={self} onChange={(e) => { setSelf(e.target.checked); if (e.target.checked) report({ action: "self-checked", correct: true }); }} /> I played it and it sounded like the passage (self-check, not heard by the page)</label>
      ) : null}
    </div>
  );
}
