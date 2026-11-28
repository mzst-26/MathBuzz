// Fraction bar/area model and number-line jumps.
import { useState } from "react";
import { Goals } from "./FunctionWidget";
import { useLang } from "./i18n";
import type { Task, Widget } from "./api";

export function FractionWidget({ spec, tasks }: { spec: Extract<Widget, { kind: "fraction" }>; tasks: Task[] }) {
  const { t } = useLang();
  const [den, setDen] = useState(spec.den);
  const [num, setNum] = useState(Math.min(spec.num, spec.den));
  const n = Math.min(num, den);
  const done = (i: number) => {
    const g = tasks[i].target.equivalentTo;
    return !!g && n * g[1] === g[0] * den && !(n === spec.num && den === spec.den);
  };
  const cells = Array.from({ length: den }, (_, i) => i);
  const cols = Math.ceil(Math.sqrt(den));
  return (
    <div className="mb-widget mb-frac">
      <div className="mb-fracviz">
        <div className="mb-bar" role="img" aria-label={`${n}/${den}`}>{cells.map((i) => <i key={i} data-on={i < n} />)}</div>
        <div className="mb-area" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }} aria-hidden="true">{cells.map((i) => <i key={i} data-on={i < n} />)}</div>
      </div>
      <div className="mb-side">
        <p className="mb-eq mb-bigfrac"><span>{n}</span><span className="mb-vin" /><span>{den}</span><small>{t("fracOf")}</small></p>
        <label className="mb-slider"><span className="mb-sname">n</span><input type="range" min={0} max={den} step={1} value={n} onChange={(e) => setNum(Number(e.target.value))} /><output>{n}</output></label>
        <label className="mb-slider"><span className="mb-sname">d</span><input type="range" min={1} max={spec.maxDen} step={1} value={den} onChange={(e) => setDen(Number(e.target.value))} /><output>{den}</output></label>
        <Goals tasks={tasks} done={done} />
      </div>
    </div>
  );
}

export function NumberLineWidget({ spec, tasks }: { spec: Extract<Widget, { kind: "numberline" }>; tasks: Task[] }) {
  const { t } = useLang();
  const [a, setA] = useState(spec.a);
  const [b, setB] = useState(spec.b);
  const sign = spec.op === "-" ? -1 : 1;
  const end = a + sign * b;
  const W = 640, H = 150, pad = 28, lo = spec.min, hi = spec.max;
  const x = (v: number) => pad + ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (W - 2 * pad);
  const ticks = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
  const arc = (from: number, to: number, up: number) => { const x1 = x(from), x2 = x(to), mx = (x1 + x2) / 2; return `M${x1},82 Q${mx},${82 - up} ${x2},82`; };
  const done = (i: number) => typeof tasks[i].target.result === "number" && end === tasks[i].target.result;
  const steps = Math.abs(b), step = b * sign >= 0 ? 1 : -1;
  return (
    <div className="mb-widget mb-nl">
      <svg viewBox={`0 0 ${W} ${H}`} className="mb-nlsvg" role="img" aria-label={`${a} ${spec.op} ${b} = ${end}`}>
        <line x1={pad} x2={W - pad} y1={82} y2={82} className="mb-ax" />
        {ticks.map((v) => <g key={v}><line x1={x(v)} x2={x(v)} y1={v % 5 === 0 ? 74 : 78} y2={v % 5 === 0 ? 90 : 86} className="mb-ax" />{(v % 5 === 0 || hi - lo <= 12) && <text x={x(v)} y={108} textAnchor="middle" className="mb-tk">{v}</text>}</g>)}
        {Array.from({ length: steps }, (_, i) => <path key={i} d={arc(a + step * i, a + step * (i + 1), 26)} className="mb-jump" style={{ animationDelay: `${i * 80}ms` }} />)}
        <circle cx={x(a)} cy={82} r={7} className="mb-dot a" /><circle cx={x(end)} cy={82} r={8} className="mb-dot e" />
        <text x={x(a)} y={50} textAnchor="middle" className="mb-lbl">{t("start0")} {a}</text>
        <text x={x(end)} y={134} textAnchor="middle" className="mb-lbl e">{end}</text>
      </svg>
      <div className="mb-side">
        <p className="mb-eq">{a} {spec.op} {b < 0 ? `(${b})` : b} = <b>{end}</b></p>
        <label className="mb-slider"><span className="mb-sname">a</span><input type="range" min={lo} max={hi} step={1} value={a} onChange={(e) => setA(Number(e.target.value))} /><output>{a}</output></label>
        <label className="mb-slider"><span className="mb-sname">b</span><input type="range" min={lo} max={hi} step={1} value={b} onChange={(e) => setB(Number(e.target.value))} /><output>{b}</output></label>
        <Goals tasks={tasks} done={done} />
      </div>
    </div>
  );
}
