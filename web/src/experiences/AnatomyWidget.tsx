// An illustrated, labelled drawing (organ, cell, atom, planets): tap a number to learn the part, or quiz yourself.
import { useMemo, useState } from "react";
import { artFor } from "./AnatomyArt";
import type { WidgetProps } from "./types";

interface Spec { art: string; mode: "explore" | "quiz"; animate: boolean }

export function Anatomy({ spec, report }: WidgetProps<Spec>) {
  const art = artFor(spec.art);
  const [open, setOpen] = useState<number | null>(spec.mode === "quiz" ? 0 : null);
  const [answers, setAnswers] = useState<Record<number, boolean>>({});
  const [still, setStill] = useState(!spec.animate);
  const names = useMemo(() => (art ? art.parts.map((p) => p.name).sort() : []), [art]);
  if (!art) return null;
  const quiz = spec.mode === "quiz";
  const answer = (t: string) => {
    if (open === null || open in answers) return;
    const ok = art.parts[open].name === t;
    const a = { ...answers, [open]: ok };
    setAnswers(a);
    report({ action: "label", correct: ok });
    const next = art.parts.findIndex((_, i) => !(i in a));
    window.setTimeout(() => setOpen(next < 0 ? null : next), 650);
  };
  return (
    <div className="xp-body">
      <figure className={`xp-art${still ? " still" : ""}`}>
        <svg viewBox="0 0 400 300" role="img" aria-label={art.title}>{art.svg}</svg>
        {art.parts.map((p, i) => (
          <button key={i} type="button" className={`xp-pin${open === i ? " on" : ""}${i in answers ? (answers[i] ? " right" : " wrong") : ""}`} style={{ left: `${p.x}%`, top: `${p.y}%` }} aria-label={quiz ? `Part ${i + 1}` : p.name} onClick={() => { setOpen(i); if (!quiz) report({ action: "look" }); }}>{i + 1}</button>
        ))}
        <figcaption>{art.title}<button type="button" className="xp-link" onClick={() => setStill(!still)}>{still ? "Animate" : "Pause"}</button></figcaption>
      </figure>
      {quiz && open !== null ? (
        <div className="xp-choices">{names.map((t) => <button key={t} type="button" onClick={() => answer(t)}>{t}</button>)}</div>
      ) : open !== null ? (
        <div className="xp-stage"><b>{art.parts[open].name}</b><p>{art.parts[open].detail}</p></div>
      ) : quiz ? <div className="xp-res ok" role="status">{Object.values(answers).filter(Boolean).length}/{art.parts.length} right</div> : <p className="xp-dim">Tap a number.</p>}
    </div>
  );
}
