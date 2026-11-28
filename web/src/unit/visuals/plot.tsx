//the plot template: curves from expressions, with sliders for their parameters (an instrument)
import { useCallback, useId, useMemo, useState } from "react";
import type { Visual, VSeries } from "../../lib/module";
import { compile, fmt, templateParts, type Compiled } from "../../lib/expr";
import { mdHtml } from "../md";
import { Figure, LINE_PAL, Lab, clamp, cleanId, f1, pt, useWidth } from "./common";

type P = { x: number; y: number };

//tick values between a and b, about n of them, on 1, 2 and 5 steps
export function niceTicks(a: number, b: number, n = 5): number[] {
  if (!(b > a)) return [a];
  const raw = (b - a) / Math.max(1, n);
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let t = Math.ceil(a / step - 1e-9) * step; t <= b + step * 1e-6; t += step) out.push(+t.toFixed(10));
  return out;
}
const decimals = (step: number) => { const s = String(step); return s.includes(".") ? Math.min(4, s.split(".")[1].length) : 0; };

export function Plot({ v, alt }: { v: Visual; alt: string }) {
  const [ref, W] = useWidth<HTMLDivElement>(520);
  const uid = cleanId(useId());
  const params = v.params ?? [];
  const [vals, setVals] = useState<Record<string, number>>(() => Object.fromEntries(params.map((p) => [p.name, p.value])));
  //eslint-disable-next-line react-hooks/exhaustive-deps
  const names = useMemo(() => ["x", ...params.map((p) => p.name)], [v]);
  const compiled = useMemo(() => (v.series ?? []).map((s: VSeries) => { try { return { s, f: compile(s.expr, names) as Compiled | null, err: "" }; } catch (e) { return { s, f: null, err: (e as Error).message }; } }), [v, names]);
  const xmin = v.x?.min ?? 0, xmax = v.x?.max ?? 1;
  const H = Math.round(clamp(W * 0.52, 210, 340));
  const N = Math.round(clamp(W / 2, 80, 400));
  const samples = compiled.map(({ f }) => {
    if (!f) return [] as P[];
    const out: P[] = [];
    for (let i = 0; i <= N; i++) { const x = xmin + ((xmax - xmin) * i) / N; out.push({ x, y: f({ ...vals, x }) }); }
    return out;
  });
  const finite = samples.flat().map((p) => p.y).filter(Number.isFinite);
  let ymin = v.y?.min ?? (finite.length ? Math.min(...finite) : 0);
  let ymax = v.y?.max ?? (finite.length ? Math.max(...finite) : 1);
  if (v.y?.min === undefined && v.y?.max === undefined && finite.length) { const pad = (ymax - ymin) * 0.06 || 1; ymin -= pad; ymax += pad; }
  if (!(ymax > ymin)) { ymin -= 1; ymax += 1; }
  const named = (v.series ?? []).some((s) => s.label);
  const narrow = W < 520;
  const Lm = 52, R = named ? (narrow ? 70 : 96) : 16, T = v.y?.label ? 30 : 14, B = v.x?.label ? 48 : 30;
  const X = (x: number) => Lm + ((x - xmin) / (xmax - xmin || 1)) * (W - Lm - R);
  const Y = (y: number) => T + (1 - (y - ymin) / (ymax - ymin || 1)) * (H - T - B);
  const xt = niceTicks(xmin, xmax, narrow ? 4 : 6), yt = niceTicks(ymin, ymax, narrow ? 3 : 5);
  const paths = samples.map((pts) => {
    let d = "", pen = false;
    pts.forEach((p) => {
      if (!Number.isFinite(p.y) || Math.abs(p.y) > 1e6) { pen = false; return; }
      d += `${pen ? "L" : "M"}${f1(X(p.x))} ${f1(Y(p.y))}`; pen = true;
    });
    return d;
  });
  //series labels at the right end, pushed apart (hub.js lineChart)
  const ends = samples.map((pts) => { const last = [...pts].reverse().find((p) => Number.isFinite(p.y)); return last ? clamp(Y(last.y), T, H - B) : H / 2; });
  const order = ends.map((_, i) => i).sort((a, b) => ends[a] - ends[b]);
  const labY: number[] = [];
  order.forEach((i, j) => { labY[i] = j > 0 ? Math.max(ends[i], labY[order[j - 1]] + 18) : ends[i]; });
  const readout = v.readout ? templateParts(v.readout, vals).map((p) => ("text" in p ? p.text : `**${fmt(p.value, 3)}**`)).join("") : "";
  const setParam = useCallback((name: string, x: number) => setVals((o) => ({ ...o, [name]: x })), []);
  return (
    <>
      {params.map((p) => {
        const id = `${uid}-${cleanId(p.name)}`;
        return (
          <label className="sl" htmlFor={id} key={p.name}>
            <span dangerouslySetInnerHTML={{ __html: mdHtml(p.label || p.name, true) }} />
            <input id={id} type="range" min={p.min} max={p.max} step={p.step || "any"} value={vals[p.name] ?? p.value} onChange={(e) => setParam(p.name, Number(e.target.value))} />
            <output htmlFor={id}>{fmt(vals[p.name] ?? p.value, decimals(p.step || 0.01))}</output>
          </label>
        );
      })}
      <Figure label={pt(v.title)} alt={alt}>
        <div ref={ref} className="vcanvas" style={{ height: H }}>
          <svg width={W} height={H} aria-hidden="true">
            <defs><clipPath id={`${uid}-clip`}><rect x={Lm} y={T - 2} width={Math.max(0, W - Lm - R)} height={Math.max(0, H - T - B + 4)} /></clipPath></defs>
            {yt.map((t) => <g key={`y${t}`}><line x1={Lm} x2={W - R} y1={f1(Y(t))} y2={f1(Y(t))} stroke="var(--line)" /><text x={Lm - 8} y={f1(Y(t) + 5)} fill="var(--mute)" fontSize={13} textAnchor="end">{fmt(t, 3)}</text></g>)}
            <line x1={Lm} x2={Lm} y1={T} y2={H - B} stroke="var(--line2)" />
            <line x1={Lm} x2={W - R} y1={H - B} y2={H - B} stroke="var(--line2)" />
            {xt.map((t) => <text key={`x${t}`} x={f1(X(t))} y={H - B + 19} fill="var(--mute)" fontSize={13} textAnchor="middle">{fmt(t, 3)}</text>)}
            <g clipPath={`url(#${uid}-clip)`}>{paths.map((d, i) => <path key={i} d={d} fill="none" stroke={LINE_PAL[i % LINE_PAL.length]} strokeWidth={2.5} strokeLinejoin="round" />)}</g>
          </svg>
          {v.y?.label ? <Lab x={Lm - 4} y={12} text={v.y.label} color="var(--mute)" anchor="l" size={13} bold={false} /> : null}
          {v.x?.label && W >= 360 ? <Lab x={(Lm + W - R) / 2} y={H - 4} text={v.x.label} color="var(--mute)" anchor="b" size={13} bold={false} /> : null}
          {(v.series ?? []).map((s, i) => (s.label ? <Lab key={i} x={W - R + 8} y={labY[i]} text={s.label} color={LINE_PAL[i % LINE_PAL.length]} anchor="l" size={13} /> : null))}
        </div>
      </Figure>
      {compiled.some((c) => !c.f) ? <p className="warn small">{compiled.filter((c) => !c.f).map((c) => `The curve "${pt(c.s.label)}" could not be drawn: ${c.err}.`).join(" ")}</p> : null}
      {readout ? <div className="work vreadout" aria-live="polite" dangerouslySetInnerHTML={{ __html: mdHtml(readout, true) }} /> : null}
    </>
  );
}
