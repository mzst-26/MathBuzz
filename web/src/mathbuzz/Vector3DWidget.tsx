// 3D lesson widgets on JSXGraph's view3d: vectors3d (two vectors, their sum and plane) and surface3d (z = f(x, y)).
// Expressions go through expr.ts (never eval); colours come from the CSS tokens like FunctionWidget.
import { useEffect, useMemo, useRef, useState } from "react";
import { compile } from "../experiences/expr";
import { M } from "./Math";
import { Goals, toTex } from "./FunctionWidget";
import type { Param, Task } from "./api";

type V3 = [number, number, number];
export interface Vectors3DSpec { kind: "vectors3d"; vectors: { name: string; x: number; y: number; z: number }[]; show?: ("sum" | "cross" | "plane")[] }
export interface Surface3DSpec { kind: "surface3d"; expr: string; params: Param[]; range: number }

export const mag = (v: V3) => Math.hypot(v[0], v[1], v[2]);
export const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
/** Angle in degrees between two vectors, or NaN if either is zero. */
export const angleDeg = (a: V3, b: V3) => { const d = mag(a) * mag(b); return d === 0 ? NaN : (Math.acos(Math.max(-1, Math.min(1, dot(a, b) / d))) * 180) / Math.PI; };

/** Does the current vector set satisfy a task target ({vector, equals} or {dot})? */
export function vectorTaskDone(t: Task, vs: Record<string, V3>): boolean {
  const g = t.target as { vector?: string; equals?: number[]; dot?: number };
  if (g.vector && g.equals) { const v = vs[g.vector]; return !!v && g.equals.length === 3 && v.every((c, i) => c === g.equals![i]); }
  if (typeof g.dot === "number") { const [a, b] = Object.values(vs); return !!a && !!b && Math.abs(dot(a, b) - g.dot) < 1e-9; }
  return false;
}

type View = { create(k: string, p: unknown[], a?: Record<string, unknown>): any };
type Board = { create(k: string, p: unknown[], a?: Record<string, unknown>): any; update(): void };
type Jxg = { JSXGraph: { initBoard(id: string, a: Record<string, unknown>): Board; freeBoard(b: Board): void } };
let lib: Promise<Jxg> | null = null;
const loadJxg = () => (lib ??= import("jsxgraph").then((m) => ((m as { default?: Jxg }).default ?? m) as Jxg));
const css = (el: Element, v: string, d: string) => getComputedStyle(el).getPropertyValue(v).trim() || d;

/** Mount a JSXGraph board with a view3d inside `host`; build(view, colours) adds the elements. Guarded so a jsdom/SVG failure never throws.
 *  opts.pos = [lower-left, size] of the view on the board; opts.az / opts.el = initial camera angles (radians). */
function useView3D(box: [[number, number], [number, number], [number, number]], build: (v: View, c: Record<string, string>) => void, deps: unknown[], opts: { pos?: [[number, number], [number, number]]; az?: number; el?: number } = {}) {
  const host = useRef<HTMLDivElement>(null);
  const id = useRef("mb-3d-" + Math.random().toString(36).slice(2, 8));
  const board = useRef<Board | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let dead = false;
    void loadJxg().then((J) => {
      if (dead || !host.current) return;
      try {
        const el = host.current;
        const c = { line: css(el, "--line2", "#888"), ink: css(el, "--ink", "#222"), blue: css(el, "--blue", "#a3492a"), teal: css(el, "--teal", "#2c6b63"), warm: css(el, "--warm", "#b8860b") };
        const b = J.JSXGraph.initBoard(id.current, { boundingbox: [-8, 8, 8, -8], axis: false, showCopyright: false, showNavigation: false, pan: { enabled: false }, zoom: { enabled: false } });
        const view = b.create("view3d", [...(opts.pos ?? [[-6, -6], [12, 12]]), box], {
          trackball: { enabled: true }, projection: "parallel",
          axesPosition: "center", xAxis: { strokeColor: c.line }, yAxis: { strokeColor: c.line }, zAxis: { strokeColor: c.line },
          xPlaneRear: { visible: false }, yPlaneRear: { visible: false }, zPlaneRear: { fillColor: c.line, fillOpacity: 0.08 },
          az: { ...(opts.az !== undefined ? { start: opts.az } : {}), slider: { visible: true } },
          el: { ...(opts.el !== undefined ? { start: opts.el } : {}), slider: { visible: true } },
          bank: { slider: { visible: false } },
        });
        build(view, c);
        board.current = b; b.update();
      } catch { if (!dead) setFailed(true); }
    });
    return () => { dead = true; const b = board.current; board.current = null; if (b) void loadJxg().then((J) => { try { J.JSXGraph.freeBoard(b); } catch { /* gone */ } }); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { host, id, board, failed };
}

const COMP = ["x", "y", "z"] as const;
const ARROW = { lastArrow: { type: 2, size: 6 }, straightFirst: false, straightLast: false, point1: { visible: false }, point2: { visible: false }, highlight: false };
const VEC_RANGE = 5; // components are in -5..5
const VEC_CAMERA = { az: 1.0, el: 0.3 };

export function Vectors3DWidget({ spec, tasks }: { spec: Vectors3DSpec; tasks: Task[] }) {
  const names = spec.vectors.map((v) => v.name);
  const [vals, setVals] = useState<Record<string, V3>>(() => Object.fromEntries(spec.vectors.map((v) => [v.name, [v.x, v.y, v.z] as V3])));
  const ref = useRef(vals); ref.current = vals;
  const show = spec.show ?? [];
  const [u, v] = [vals[names[0]], vals[names[1]]];
  const { host, id, board, failed } = useView3D([[-VEC_RANGE, VEC_RANGE], [-VEC_RANGE, VEC_RANGE], [-VEC_RANGE, VEC_RANGE]], (view, c) => {
    const g = (n: string) => ref.current[n];
    const pt = (f: () => V3) => view.create("point3d", [() => f()[0], () => f()[1], () => f()[2]], { visible: false, fixed: true });
    const O = view.create("point3d", [0, 0, 0], { visible: false, fixed: true });
    const arrow = (f: () => V3, color: string, label: string, extra: Record<string, unknown> = {}) => {
      view.create("line3d", [O, pt(f)], { ...ARROW, strokeColor: color, strokeWidth: 3, ...extra });
      // label sits just beyond the tip
      view.create("text3d", [() => f()[0] + 0.3, () => f()[1] + 0.3, () => f()[2] + 0.3, label], { fontSize: 14, strokeColor: color, fixed: true });
    };
    const [a, b] = names;
    arrow(() => g(a), c.blue, a);
    arrow(() => g(b), c.teal, b);
    if (show.includes("sum")) {
      const sum = (): V3 => [g(a)[0] + g(b)[0], g(a)[1] + g(b)[1], g(a)[2] + g(b)[2]];
      arrow(sum, c.ink, `${a}+${b}`, { dash: 0 });
      const S = pt(sum);
      // parallelogram edges
      view.create("line3d", [pt(() => g(a)), S], { straightFirst: false, straightLast: false, dash: 2, strokeColor: c.teal, strokeWidth: 1, point1: { visible: false }, point2: { visible: false } });
      view.create("line3d", [pt(() => g(b)), S], { straightFirst: false, straightLast: false, dash: 2, strokeColor: c.blue, strokeWidth: 1, point1: { visible: false }, point2: { visible: false } });
    }
    if (show.includes("cross")) arrow(() => cross(g(a), g(b)).map((x) => Math.max(-VEC_RANGE, Math.min(VEC_RANGE, x))) as V3, c.warm, `${a}×${b}`);
    // plane3d normalises its direction vectors in place, so it gets copies, never the widget state
    if (show.includes("plane")) view.create("plane3d", [O, () => [...g(a)], () => [...g(b)], [-1, 1], [-1, 1]], { fillColor: c.blue, fillOpacity: 0.15, strokeColor: c.line, strokeWidth: 1 });
  }, [spec], { pos: [[-8, -8], [16, 16]], ...VEC_CAMERA });
  useEffect(() => { board.current?.update(); }, [vals, board]);
  const ang = u && v ? angleDeg(u, v) : NaN;
  return (
    <div className="mb-widget mb-fn">
      <div className="mb-boardwrap">
        <div ref={host} id={id.current} className="mb-board" role="img" aria-label={names.join(", ")} data-testid="vectors3d-board" />
        {failed && <p className="mb-dim">3D view unavailable</p>}
      </div>
      <div className="mb-side">
        {spec.vectors.map((vec) => (
          <fieldset key={vec.name} className="mb-vec">
            <legend><b>{vec.name}</b> = ({vals[vec.name].join(", ")})</legend>
            {COMP.map((cn, i) => (
              <label key={cn} className="mb-slider"><span className="mb-sname">{vec.name}<sub>{cn}</sub></span>
                <input type="range" min={-5} max={5} step={1} value={vals[vec.name][i]}
                  onChange={(e) => { const nv = [...vals[vec.name]] as V3; nv[i] = Number(e.target.value); setVals({ ...vals, [vec.name]: nv }); }} />
                <output>{vals[vec.name][i]}</output></label>
            ))}
          </fieldset>
        ))}
        {u && v && (
          <ul className="mb-pts" aria-live="polite">
            <li>|{names[0]}| = {+mag(u).toFixed(2)}</li><li>|{names[1]}| = {+mag(v).toFixed(2)}</li>
            <li>{names[0]}·{names[1]} = {dot(u, v)}</li>
            <li>angle = {Number.isNaN(ang) ? "–" : `${+ang.toFixed(1)}°`}</li>
          </ul>
        )}
        <Goals tasks={tasks} done={(k) => vectorTaskDone(tasks[k], vals)} />
      </div>
    </div>
  );
}

export function Surface3DWidget({ spec, tasks }: { spec: Surface3DSpec; tasks: Task[] }) {
  const [vals, setVals] = useState<Record<string, number>>(() => Object.fromEntries(spec.params.map((p) => [p.name, p.value])));
  const ref = useRef(vals); ref.current = vals;
  const fn = useMemo(() => { try { return compile(spec.expr.replace(/\*\*/g, "^")); } catch { return null; } }, [spec.expr]);
  const R = spec.range || 3, zm = R * 3;
  const { host, id, board, failed } = useView3D([[-R, R], [-R, R], [-zm, zm]], (view, c) => {
    if (!fn) return;
    const F = (x: number, y: number) => { try { const z = fn({ ...ref.current, x, y }); return Number.isFinite(z) ? Math.max(-zm, Math.min(zm, z)) : NaN; } catch { return NaN; } };
    view.create("functiongraph3d", [F, [-R, R], [-R, R]], { stepsU: 30, stepsV: 30, strokeWidth: 0.5, strokeColor: c.line, fillColor: c.blue, fillOpacity: 0.6 });
  }, [fn, spec]);
  useEffect(() => { board.current?.update(); }, [vals, board]);
  if (!fn) return <p className="mb-dim">…</p>;
  return (
    <div className="mb-widget mb-fn">
      <div className="mb-boardwrap">
        <div ref={host} id={id.current} className="mb-board" role="img" aria-label={`z = ${spec.expr}`} data-testid="surface3d-board" />
        {failed && <p className="mb-dim">3D view unavailable</p>}
      </div>
      <div className="mb-side">
        <p className="mb-eq" aria-live="polite"><M tex={`z = ${toTex(spec.expr)}`} /></p>
        {spec.params.map((p) => (
          <label key={p.name} className="mb-slider"><span className="mb-sname">{p.name}</span>
            <input type="range" min={p.min} max={p.max} step={p.step} value={vals[p.name]} onChange={(e) => setVals({ ...vals, [p.name]: Number(e.target.value) })} />
            <output>{vals[p.name]}</output></label>
        ))}
        <Goals tasks={tasks} done={(k) => { const g = tasks[k].target; return !!g.param && typeof g.value === "number" && Math.abs((vals[g.param] ?? NaN) - g.value) < 1e-6; }} />
      </div>
    </div>
  );
}
