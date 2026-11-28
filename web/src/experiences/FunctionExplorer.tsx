// Move sliders and watch a graph change. The expression is parsed by expr.ts (never eval).
import { useMemo, useRef, useState } from "react";
import { compile } from "./expr";
import type { WidgetProps } from "./types";

interface Param { name: string; min: number; max: number; value: number; step: number }
interface FnSpec { expr: string; params: Param[]; xmin: number; xmax: number }
const W = 360, H = 200;

export function FunctionExplorer({ spec, report }: WidgetProps<FnSpec>) {
  const [vals, setVals] = useState<Record<string, number>>(() => Object.fromEntries(spec.params.map((p) => [p.name, p.value])));
  const moved = useRef(false);
  const f = useMemo(() => { try { return compile(spec.expr); } catch { return null; } }, [spec.expr]);
  const pts = useMemo(() => {
    if (!f) return [] as [number, number][];
    const out: [number, number][] = [];
    for (let i = 0; i <= 160; i++) {
      const x = spec.xmin + (i / 160) * (spec.xmax - spec.xmin);
      let y = NaN;
      try { y = f({ ...vals, x }); } catch { /* unknown name: no point */ }
      out.push([x, y]);
    }
    return out;
  }, [f, vals, spec.xmin, spec.xmax]);
  // the y range is fixed over every slider extreme, so moving a slider visibly changes the curve
  const range = useMemo(() => {
    const ys: number[] = [];
    if (!f) return [0, 1];
    const n = spec.params.length;
    for (let c = 0; c < 1 << n; c++) {
      const v: Record<string, number> = {};
      spec.params.forEach((p, i) => { v[p.name] = c & (1 << i) ? p.max : p.min; });
      for (let i = 0; i <= 80; i++) {
        try { const y = f({ ...v, x: spec.xmin + (i / 80) * (spec.xmax - spec.xmin) }); if (Number.isFinite(y)) ys.push(y); } catch { /* skip */ }
      }
    }
    ys.sort((a, b) => a - b);
    // the outer 2% are cut so a single spike (tan, 1/x) does not flatten the curve
    const cut = Math.floor(ys.length * 0.02);
    return [Math.min(ys[cut] ?? 0, 0), Math.max(ys[ys.length - 1 - cut] ?? 1, 0)];
  }, [f, spec]);
  if (!f) return <p className="xp-dim">This graph could not be drawn.</p>;
  let [lo, hi] = range;
  if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
  const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
  const sx = (x: number) => ((x - spec.xmin) / (spec.xmax - spec.xmin)) * W;
  const sy = (y: number) => H - ((y - lo) / (hi - lo)) * H;
  let d = "", pen = false;
  for (const [x, y] of pts) {
    if (!Number.isFinite(y) || y < lo - (hi - lo) || y > hi + (hi - lo)) { pen = false; continue; }
    d += `${pen ? "L" : "M"}${sx(x).toFixed(1)},${sy(y).toFixed(1)}`; pen = true;
  }
  const set = (n: string, v: number) => { setVals({ ...vals, [n]: v }); if (!moved.current) { moved.current = true; report({ action: "moved" }); } };
  return (
    <div className="xp-body">
      <svg className="xp-plot" overflow="hidden" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Graph of y = ${spec.expr}`}>
        {spec.xmin < 0 && spec.xmax > 0 ? <line x1={sx(0)} x2={sx(0)} y1={0} y2={H} className="ax" /> : null}
        {lo < 0 && hi > 0 ? <line x1={0} x2={W} y1={sy(0)} y2={sy(0)} className="ax" /> : null}
        <path d={d} className="fn" />
      </svg>
      <div className="xp-formula">y = {spec.params.reduce((s, p) => s.replace(new RegExp(`\\b${p.name}\\b`, "g"), String(+vals[p.name].toFixed(2))), spec.expr)}</div>
      {spec.params.map((p) => (
        <label key={p.name} className="xp-slider"><b>{p.name}</b><input type="range" min={p.min} max={p.max} step={p.step} value={vals[p.name]} onChange={(ev) => set(p.name, Number(ev.target.value))} /><output>{+vals[p.name].toFixed(2)}</output></label>
      ))}
    </div>
  );
}
