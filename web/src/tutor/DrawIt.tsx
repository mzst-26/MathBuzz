// "Draw it": renders a chart spec the server already validated (backend tutor/drawit.py). Only our own SVG code
// draws it; every text goes through React (escaped). Function charts are re-sampled with lib/expr.ts (the same safe
// parser as the visuals kit) and fall back to the server's points when the formula does not compile here.
import { useEffect, useRef, useState } from "react";
import { fmt, tryCompile } from "../lib/expr";
import type { ChartSpec } from "./api";

const fit = (s: string, px: number, size = 13) => { const n = Math.max(3, Math.floor(px / (size * 0.56))); return s.length > n ? `${s.slice(0, n - 1)}…` : s; };
const num = (v: number) => fmt(v, Math.abs(v) >= 100 ? 0 : 2);

/** The points of a function chart: expr.ts samples when it can, else the server's points. */
export function functionPoints(spec: Extract<ChartSpec, { type: "function" }>): [number, number][] {
  const f = tryCompile(spec.expr.replace(/\*\*/g, "^"), ["x"]);
  if (!f) return spec.points;
  const [a, b] = spec.x;
  const out: [number, number][] = [];
  for (let i = 0; i < 200; i++) {
    const x = a + (b - a) * i / 199;
    const y = f({ x });
    if (Number.isFinite(y) && Math.abs(y) <= 1e9) out.push([x, y]);
  }
  return out.length >= 2 ? out : spec.points;
}

function XY({ points, line, xlabel, ylabel, label, w }: { points: [number, number][]; line: boolean; xlabel: string; ylabel: string; label: string; w: number }) {
  // drawn at the figure's real width so 13 px text stays 13 px on a phone (the Study Hub drew at clientWidth too)
  const W = w;
  const H = 220, L = 46, R = 12, T = 12, B = 34;
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const pad = (a: number, b: number): [number, number] => { const d = (b - a) || Math.abs(a) || 1; return [a - d * 0.06, b + d * 0.06]; };
  const [x0, x1] = line ? [Math.min(...xs), Math.max(...xs)] : pad(Math.min(...xs), Math.max(...xs));
  const [y0, y1] = pad(Math.min(...ys), Math.max(...ys));
  const X = (v: number) => L + (v - x0) / ((x1 - x0) || 1) * (W - L - R);
  const Y = (v: number) => T + (1 - (v - y0) / ((y1 - y0) || 1)) * (H - T - B);
  const d = points.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(" ");
  const zeroY = y0 < 0 && y1 > 0 ? Y(0) : null;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} style={{ height: "auto" }}>
      <line x1={L} x2={W - R} y1={H - B} y2={H - B} stroke="var(--line2)" />
      <line x1={L} x2={L} y1={T} y2={H - B} stroke="var(--line2)" />
      {zeroY !== null && <line x1={L} x2={W - R} y1={zeroY} y2={zeroY} stroke="var(--line)" strokeDasharray="3 3" />}
      {line ? <path d={d} fill="none" stroke="var(--c2, var(--blue))" strokeWidth={2.2} /> : points.map((p, i) => <circle key={i} cx={X(p[0])} cy={Y(p[1])} r={4} fill="var(--c2, var(--blue))" />)}
      <text x={L - 4} y={T + 10} fontSize={12} textAnchor="end" fill="var(--mute)">{num(y1)}</text>
      <text x={L - 4} y={H - B} fontSize={12} textAnchor="end" fill="var(--mute)">{num(y0)}</text>
      <text x={L} y={H - 10} fontSize={12} fill="var(--mute)">{num(x0)}</text>
      <text x={W - R} y={H - 10} fontSize={12} textAnchor="end" fill="var(--mute)">{num(x1)}</text>
      <text x={(L + W - R) / 2} y={H - 10} fontSize={13} textAnchor="middle" fill="var(--mute)">{fit(xlabel, 200)}</text>
      <text x={L + 6} y={T + 10} fontSize={12} fill="var(--mute)">{fit(ylabel, 180, 12)}</text>
    </svg>
  );
}

function Bars({ labels, values, label, w }: { labels: string[]; values: number[]; label: string; w: number }) {
  // drawn at the figure's real width so 13 px text stays 13 px on a phone (the Study Hub drew at clientWidth too)
  const W = w;
  const row = 30, top = 6, n = labels.length, H = top + n * row + 8;
  const lw = Math.min(150, Math.round(W * 0.34)), vw = 64, plot = W - lw - vw - 12;
  const lo = Math.min(0, ...values), hi = Math.max(0, ...values), span = (hi - lo) || 1;
  const X = (v: number) => lw + 6 + (v - lo) / span * plot;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} style={{ height: "auto" }}>
      <line x1={X(0)} x2={X(0)} y1={top - 2} y2={top + n * row} stroke="var(--line2)" />
      {values.map((v, i) => {
        const y = top + i * row, a = Math.min(X(0), X(v)), w = Math.max(1, Math.abs(X(v) - X(0)));
        return (
          <g key={i}>
            <text x={lw} y={y + 19} fontSize={13} textAnchor="end" fill="var(--ink)">{fit(labels[i], lw - 4)}</text>
            <rect x={a} y={y + 5} width={w} height={row - 10} rx={3} fill={v < 0 ? "var(--c3, var(--red))" : "var(--c2, var(--blue))"} />
            <text x={(v < 0 ? X(0) : a + w) + 4} y={y + 19} fontSize={13} fill="var(--mute)">{num(v)}</text>
          </g>
        );
      })}
    </svg>
  );
}

function Flow({ nodes, edges, id, label, w }: { nodes: string[]; edges: [number, number, string][]; id: string; label: string; w: number }) {
  // drawn at the figure's real width so 13 px text stays 13 px on a phone (the Study Hub drew at clientWidth too)
  const W = w;
  const n = nodes.length, horiz = n * 96 + (n - 1) * 48 + 4 <= W;
  const gap = horiz ? 48 : 30, bw = horiz ? (W - 4 - (n - 1) * gap) / n : Math.min(220, W - 120), bh = 46;
  const far = edges.filter(([i, j]) => Math.abs(i - j) !== 1);
  const lane = 14;
  const boxes = nodes.map((_, i) => horiz ? { x: 2 + i * (bw + gap), y: 6 } : { x: 40, y: 6 + i * (bh + gap) });
  const H = horiz ? 6 + bh + (far.length ? 18 + far.length * lane : 10) : 6 + n * bh + (n - 1) * gap + 8;
  const both = (i: number, j: number) => edges.some(([a, b]) => a === j && b === i);
  const lines: { d: string; label: string; lx: number; ly: number }[] = [];
  let k = 0;
  for (const [i, j, label] of edges) {
    const a = boxes[i], b = boxes[j];
    if (Math.abs(i - j) === 1) {
      const fwd = j > i, off = both(i, j) ? (fwd ? -8 : 8) : 0;
      if (horiz) {
        const y = a.y + bh / 2 + off, x1 = fwd ? a.x + bw : a.x, x2 = fwd ? b.x : b.x + bw;
        lines.push({ d: `M${x1},${y} L${x2},${y}`, label, lx: (x1 + x2) / 2, ly: fwd ? y - 5 : y + 15 });
      } else {
        const x = a.x + bw / 2 + off, y1 = fwd ? a.y + bh : a.y, y2 = fwd ? b.y : b.y + bh;
        lines.push({ d: `M${x},${y1} L${x},${y2}`, label, lx: x + 8, ly: (y1 + y2) / 2 + 4 });
      }
    } else if (horiz) {
      const ly = 6 + bh + 14 + (k++) * lane, ax = a.x + bw / 2 + (j > i ? 6 : -6), bx = b.x + bw / 2 + (j > i ? -6 : 6);
      lines.push({ d: `M${ax},${6 + bh} L${ax},${ly} L${bx},${ly} L${bx},${6 + bh}`, label: far.length <= 2 ? label : "", lx: (ax + bx) / 2, ly: ly - 3 });
    } else {
      const lx = 40 + bw + 16 + (k++) * lane, ay = a.y + bh / 2 + (j > i ? 6 : -6), by = b.y + bh / 2 + (j > i ? -6 : 6);
      lines.push({ d: `M${40 + bw},${ay} L${lx},${ay} L${lx},${by} L${40 + bw},${by}`, label: far.length <= 2 ? label : "", lx: lx + 4, ly: (ay + by) / 2 });
    }
  }
  const mid = `tt-arrow-${id}`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} style={{ height: "auto" }}>
      <defs><marker id={mid} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--mute)" /></marker></defs>
      {boxes.map((b, i) => (
        <g key={i}>
          <rect x={b.x} y={b.y} width={bw} height={bh} rx={8} fill="var(--bg2)" stroke="var(--line2)" />
          <text x={b.x + bw / 2} y={b.y + bh / 2 + 5} fontSize={14} textAnchor="middle" fill="var(--ink)">{fit(nodes[i], bw - 10, 14)}</text>
        </g>
      ))}
      {lines.map((l, i) => <path key={i} d={l.d} fill="none" stroke="var(--mute)" strokeWidth={1.5} markerEnd={`url(#${mid})`} />)}
      {lines.map((l, i) => l.label ? <text key={`t${i}`} x={l.lx} y={l.ly} fontSize={12} textAnchor={horiz ? "middle" : "start"} fill="var(--mute)">{fit(l.label, 110, 12)}</text> : null)}
    </svg>
  );
}

/** One validated chart with its text alternative (caption, formula line, arrows line). */
/** The width of an element, followed as it resizes (520 until it is laid out, e.g. in tests). */
function useWidth() {
  const ref = useRef<HTMLElement>(null);
  const [w, setW] = useState(520);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => { if (el.clientWidth > 0) setW(Math.round(el.clientWidth)); };
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export function DrawIt({ spec, id }: { spec: ChartSpec; id: string }) {
  const [ref, w] = useWidth();
  const label = `${spec.title} (${spec.type} chart)`;
  return (
    <figure className="tt-fig" ref={ref}>
      {spec.type === "function" && <XY points={functionPoints(spec)} line xlabel={spec.xlabel} ylabel={spec.ylabel} label={label} w={w} />}
      {spec.type === "points" && <XY points={spec.points} line={false} xlabel={spec.xlabel} ylabel={spec.ylabel} label={label} w={w} />}
      {spec.type === "bars" && <Bars labels={spec.labels} values={spec.values} label={label} w={w} />}
      {spec.type === "flow" && <Flow nodes={spec.nodes} edges={spec.edges} id={id} label={label} w={w} />}
      <figcaption>{spec.title}</figcaption>
      {spec.type === "function" && <p className="tt-expr small mute">y = {spec.expr}</p>}
      {spec.type === "flow" && spec.edges.length > 0 && (
        <p className="tt-edges small mute">Arrows: {spec.edges.map(([i, j, l]) => `${spec.nodes[i]} → ${spec.nodes[j]}${l ? ` (${l})` : ""}`).join("; ")}</p>
      )}
    </figure>
  );
}
