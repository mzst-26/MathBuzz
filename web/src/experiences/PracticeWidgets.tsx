// Practice widgets for any subject: predict then reveal, sort into groups, put in order, match pairs,
// step through a process and explore a labelled picture. Tap-based so they work with a keyboard and on touch.
import { useMemo, useState } from "react";
import { Md } from "../unit/md";
import type { WidgetProps } from "./types";

function shuffled<T>(xs: T[], seed = xs.length): T[] {
  const out = xs.slice();
  // a fixed shuffle (not random) so the order is the same on every visit but never the answer order
  for (let i = out.length - 1; i > 0; i--) { const j = (i * 7 + seed) % (i + 1); [out[i], out[j]] = [out[j], out[i]]; }
  if (out.every((x, i) => x === xs[i]) && out.length > 1) out.push(out.shift()!);
  return out;
}

function Result({ ok, again }: { ok: boolean; again: () => void }) {
  return (
    <div className={`xp-res ${ok ? "ok" : "no"}`} role="status">
      <span>{ok ? "✓ Right" : "Not quite"}</span>{ok ? null : <button type="button" className="xp-btn ghost" onClick={again}>Try again</button>}
    </div>
  );
}

// ---------------------------------------------------------------- predict, then reveal
interface PredictSpec { question: string; options: string[]; correct: number; reveal: string }
export function PredictReveal({ spec, report }: WidgetProps<PredictSpec>) {
  const [pick, setPick] = useState<number | null>(null);
  const choose = (i: number) => { if (pick !== null) return; setPick(i); report({ action: "predict", correct: i === spec.correct }); };
  return (
    <div className="xp-body">
      <Md text={spec.question} />
      <div className="xp-choices col">
        {spec.options.map((o, i) => (
          <button key={i} type="button" disabled={pick !== null} className={pick === null ? "" : i === spec.correct ? "right" : i === pick ? "wrong" : ""} onClick={() => choose(i)}>{o}</button>
        ))}
      </div>
      {pick !== null ? <div className="xp-reveal"><Md text={spec.reveal} /></div> : <p className="xp-dim">Commit to a guess first.</p>}
    </div>
  );
}

// ---------------------------------------------------------------- sort into groups
interface SortSpec { buckets: string[]; items: { text: string; bucket: string }[] }
export function SortItems({ spec, report }: WidgetProps<SortSpec>) {
  const items = useMemo(() => shuffled(spec.items), [spec.items]);
  const [placed, setPlaced] = useState<Record<number, string>>({});
  const [held, setHeld] = useState<number | null>(null);
  const [checked, setChecked] = useState(false);
  const left = items.map((_, i) => i).filter((i) => !(i in placed));
  const ok = items.every((x, i) => placed[i] === x.bucket);
  const put = (b: string) => { if (held === null) return; setPlaced({ ...placed, [held]: b }); setHeld(left.find((i) => i !== held) ?? null); setChecked(false); };
  const check = () => { setChecked(true); report({ action: "check", correct: ok }); };
  return (
    <div className="xp-body">
      <div className="xp-pool" aria-label="Items to sort">
        {left.map((i) => <button key={i} type="button" className={`xp-chip${held === i ? " held" : ""}`} aria-pressed={held === i} onClick={() => setHeld(i)}>{items[i].text}</button>)}
        {!left.length ? <span className="xp-dim">All placed.</span> : held === null ? <span className="xp-dim">Pick an item, then a group.</span> : null}
      </div>
      <div className="xp-buckets">
        {spec.buckets.map((b) => (
          <div key={b} className={`xp-bucket${held !== null ? " ready" : ""}`} role="button" tabIndex={0} onClick={() => put(b)} onKeyDown={(ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); put(b); } }}>
            <b>{b}</b>
            {items.map((x, i) => placed[i] === b ? (
              <button key={i} type="button" className={`xp-chip${checked ? (x.bucket === b ? " right" : " wrong") : ""}`} onClick={(ev) => { ev.stopPropagation(); const p = { ...placed }; delete p[i]; setPlaced(p); setHeld(i); setChecked(false); }}>{x.text}</button>
            ) : null)}
          </div>
        ))}
      </div>
      {checked ? <Result ok={ok} again={() => { setPlaced({}); setChecked(false); }} /> : !left.length ? <div className="xp-row"><span className="xp-grow" /><button type="button" className="xp-btn" onClick={check}>Check</button></div> : null}
    </div>
  );
}

// ---------------------------------------------------------------- put in order
interface OrderSpec { items: string[] }
export function OrderItems({ spec, report }: WidgetProps<OrderSpec>) {
  const [list, setList] = useState(() => shuffled(spec.items));
  const [checked, setChecked] = useState(false);
  const ok = list.every((x, i) => x === spec.items[i]);
  const move = (i: number, d: number) => {
    const j = i + d;
    if (j < 0 || j >= list.length) return;
    const n = list.slice(); [n[i], n[j]] = [n[j], n[i]]; setList(n); setChecked(false);
  };
  return (
    <div className="xp-body">
      <ol className="xp-order">
        {list.map((x, i) => (
          <li key={x} className={checked ? (x === spec.items[i] ? "right" : "wrong") : ""}>
            <span>{x}</span>
            <button type="button" aria-label={`Move ${x} up`} disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
            <button type="button" aria-label={`Move ${x} down`} disabled={i === list.length - 1} onClick={() => move(i, 1)}>↓</button>
          </li>
        ))}
      </ol>
      {checked ? <Result ok={ok} again={() => setChecked(false)} /> : <div className="xp-row"><span className="xp-grow" /><button type="button" className="xp-btn" onClick={() => { setChecked(true); report({ action: "check", correct: ok }); }}>Check</button></div>}
    </div>
  );
}

// ---------------------------------------------------------------- match pairs
interface MatchSpec { pairs: { left: string; right: string }[] }
export function MatchPairs({ spec, report }: WidgetProps<MatchSpec>) {
  const rights = useMemo(() => shuffled(spec.pairs.map((p) => p.right), 3), [spec.pairs]);
  const [sel, setSel] = useState<number | null>(null);
  const [done, setDone] = useState<Record<number, boolean>>({});
  const [miss, setMiss] = useState<string | null>(null);
  const [errors, setErrors] = useState(0);
  const tryRight = (r: string) => {
    if (sel === null) return;
    if (spec.pairs[sel].right === r) {
      const d = { ...done, [sel]: true }; setDone(d); setSel(null); setMiss(null);
      if (Object.keys(d).length === spec.pairs.length) report({ action: "finished", correct: errors === 0, score: spec.pairs.length / (spec.pairs.length + errors) });
    } else { setMiss(r); setErrors(errors + 1); window.setTimeout(() => setMiss(null), 600); }
  };
  const finished = Object.keys(done).length === spec.pairs.length;
  return (
    <div className="xp-body">
      <div className="xp-match">
        <div>{spec.pairs.map((p, i) => <button key={i} type="button" disabled={done[i]} className={`xp-chip${sel === i ? " held" : ""}${done[i] ? " right" : ""}`} aria-pressed={sel === i} onClick={() => setSel(i)}>{p.left}</button>)}</div>
        <div>{rights.map((r) => { const used = spec.pairs.some((p, i) => done[i] && p.right === r); return <button key={r} type="button" disabled={used} className={`xp-card${used ? " right" : ""}${miss === r ? " shake" : ""}`} onClick={() => tryRight(r)}>{r}</button>; })}</div>
      </div>
      {finished ? <div className="xp-res ok" role="status">✓ All matched{errors ? ` · ${errors} slip${errors > 1 ? "s" : ""}` : ""}</div> : null}
    </div>
  );
}

// ---------------------------------------------------------------- step through a process
interface StepperSpec { steps: { title: string; text: string }[] }
export function ProcessStepper({ spec, report }: WidgetProps<StepperSpec>) {
  const [i, setI] = useState(0);
  const go = (n: number) => { setI(n); if (n === spec.steps.length - 1) report({ action: "finished" }); };
  const s = spec.steps[i];
  return (
    <div className="xp-body">
      <div className="xp-track" role="tablist" aria-label="Stages">
        {spec.steps.map((x, n) => <button key={n} type="button" role="tab" aria-selected={n === i} className={n < i ? "done" : n === i ? "now" : ""} onClick={() => go(n)} title={x.title}><i>{n + 1}</i></button>)}
      </div>
      <div className="xp-stage" key={i}><b>{s.title}</b>{s.text ? <Md text={s.text} /> : null}</div>
      <div className="xp-row">
        <button type="button" className="xp-btn ghost" disabled={i === 0} onClick={() => go(i - 1)}>Back</button><span className="xp-grow" />
        <button type="button" className="xp-btn" disabled={i === spec.steps.length - 1} onClick={() => go(i + 1)}>Next</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- labelled picture
interface ImageSpec { src: string; alt: string; credit: string; mode: "explore" | "quiz"; labels: { x: number; y: number; text: string; detail: string }[] }
export function LabelledImage({ spec, report }: WidgetProps<ImageSpec>) {
  const [open, setOpen] = useState<number | null>(spec.mode === "quiz" ? 0 : null);
  const [answers, setAnswers] = useState<Record<number, boolean>>({});
  const names = useMemo(() => shuffled(spec.labels.map((l) => l.text)), [spec.labels]);
  const quiz = spec.mode === "quiz";
  const answer = (t: string) => {
    if (open === null) return;
    const ok = spec.labels[open].text === t;
    const a = { ...answers, [open]: ok }; setAnswers(a); report({ action: "label", correct: ok });
    const next = spec.labels.findIndex((_, i) => !(i in a));
    window.setTimeout(() => setOpen(next < 0 ? null : next), 500);
  };
  return (
    <div className="xp-body">
      <figure className="xp-img">
        <img src={spec.src} alt={spec.alt} loading="lazy" />
        {spec.labels.map((l, i) => (
          <button key={i} type="button" className={`xp-pin${open === i ? " on" : ""}${i in answers ? (answers[i] ? " right" : " wrong") : ""}`} style={{ left: `${l.x}%`, top: `${l.y}%` }} aria-label={quiz ? `Point ${i + 1}` : l.text} onClick={() => setOpen(i)}>{i + 1}</button>
        ))}
        <figcaption>{spec.credit}</figcaption>
      </figure>
      {quiz && open !== null ? (
        <div className="xp-choices">{names.map((t) => <button key={t} type="button" onClick={() => answer(t)}>{t}</button>)}</div>
      ) : open !== null ? (
        <div className="xp-stage"><b>{spec.labels[open].text}</b>{spec.labels[open].detail ? <Md text={spec.labels[open].detail} /> : null}</div>
      ) : quiz ? <div className="xp-res ok" role="status">{Object.values(answers).filter(Boolean).length}/{spec.labels.length} right</div> : <p className="xp-dim">Tap a number.</p>}
    </div>
  );
}
