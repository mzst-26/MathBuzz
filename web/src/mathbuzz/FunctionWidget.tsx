// Function lesson widget: a JSXGraph board, parameter sliders, key points and live goals. Parsed by expr.ts (never eval).
import { useEffect, useMemo, useRef, useState } from "react";
import { compile } from "../experiences/expr";
import { useLang } from "./i18n";
import { M } from "./Math";
import type { Task, Widget } from "./api";

// Backend SymPy-style expression ("a*(x - h)**2 + k") to TeX for KaTeX ("a\,(x - h)^{2} + k").
export function toTex(expr: string): string {
  return expr
    .replace(/\*\*/g, "^")
    .replace(/\^(\([^()]*\)|[A-Za-z0-9_.]+)/g, "^{$1}")
    .replace(/\*/g, "\\,");
}

type Fn = Extract<Widget, { kind: "function" }>;
type Board = { create(k: string, p: unknown[], a?: Record<string, unknown>): any; update(): void; removeObject?(o: unknown): void };
type Jxg = { JSXGraph: { initBoard(id: string, a: Record<string, unknown>): Board; freeBoard(b: Board): void } };
let lib: Promise<Jxg> | null = null;
const loadJxg = () => (lib ??= import("jsxgraph").then((m) => ((m as { default?: Jxg }).default ?? m) as Jxg));
const css = (el: Element, v: string, d: string) => getComputedStyle(el).getPropertyValue(v).trim() || d;

type F = (x: number) => number;
export function keyPoints(f: F, spec: Fn): { kind: string; x: number; y: number }[] {
  const out: { kind: string; x: number; y: number }[] = [];
  const want = spec.points ?? [];
  const ok = (y: number) => Number.isFinite(y);
  if (want.includes("intercept") && ok(f(0)) && spec.xmin <= 0 && spec.xmax >= 0) out.push({ kind: "intercept", x: 0, y: f(0) });
  if (want.includes("roots")) {
    const N = 400;
    for (let i = 0; i < N; i++) {
      let a = spec.xmin + ((spec.xmax - spec.xmin) * i) / N, b = spec.xmin + ((spec.xmax - spec.xmin) * (i + 1)) / N;
      const fa = f(a), fb = f(b);
      if (!ok(fa) || !ok(fb) || fa * fb > 0) continue;
      for (let k = 0; k < 30; k++) { const m = (a + b) / 2; if (f(a) * f(m) <= 0) b = m; else a = m; }
      const x = (a + b) / 2; if (!out.some((p) => p.kind === "roots" && Math.abs(p.x - x) < 1e-3)) out.push({ kind: "roots", x, y: 0 });
    }
  }
  if (want.includes("vertex")) {
    let best = { x: 0, y: -Infinity }, worst = { x: 0, y: Infinity };
    for (let i = 0; i <= 800; i++) { const x = spec.xmin + ((spec.xmax - spec.xmin) * i) / 800, y = f(x); if (!ok(y)) continue; if (y > best.y) best = { x, y }; if (y < worst.y) worst = { x, y }; }
    const inner = (p: { x: number }) => p.x > spec.xmin + 0.02 * (spec.xmax - spec.xmin) && p.x < spec.xmax - 0.02 * (spec.xmax - spec.xmin);
    const v = [best, worst].find(inner); if (v) out.push({ kind: "vertex", x: v.x, y: v.y });
  }
  return out;
}

export function taskDone(t: Task, vals: Record<string, number>, f: F): boolean {
  const g = t.target;
  if (g.param && typeof g.value === "number") return Math.abs((vals[g.param] ?? NaN) - g.value) < 1e-6;
  if (g.vertex) return Math.abs((vals.h ?? NaN) - g.vertex[0]) < 1e-6 && Math.abs((vals.k ?? NaN) - g.vertex[1]) < 1e-6;
  if (g.passesThrough) return Math.abs(f(g.passesThrough[0]) - g.passesThrough[1]) < 0.05;
  return false;
}

// A round tick step (1, 2 or 5 times a power of ten) so each axis carries roughly 8-10 labels.
export function tickStep(range: number, target = 9): number {
  const raw = Math.abs(range) / target;
  if (!(raw > 0) || !Number.isFinite(raw)) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  return [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw) ?? 10 * p;
}

export function FunctionWidget({ spec, tasks }: { spec: Fn; tasks: Task[] }) {
  const { t } = useLang();
  const host = useRef<HTMLDivElement>(null);
  const id = useRef("mb-board-" + Math.random().toString(36).slice(2, 8));
  const [vals, setVals] = useState<Record<string, number>>(() => Object.fromEntries(spec.params.map((p) => [p.name, p.value])));
  const valsRef = useRef(vals); valsRef.current = vals;
  const fn = useMemo(() => { try { return compile(spec.expr.replace(/\*\*/g, "^"))  /* backend writes powers in SymPy form */; } catch { return null; } }, [spec.expr]);
  const f: F = (x) => { try { return fn ? fn({ ...vals, x }) : NaN; } catch { return NaN; } };
  const pts = fn ? keyPoints(f, spec) : [];
  const ptsRef = useRef(pts); ptsRef.current = pts;
  const board = useRef<Board | null>(null);
  const dots = useRef<any[]>([]);

  useEffect(() => {
    let dead = false;
    void loadJxg().then((J) => {
      if (dead || !host.current || !fn) return;
      const el = host.current;
      const line = css(el, "--line2", "#888"), ink = css(el, "--ink", "#222"), acc = css(el, "--blue", "#a3492a"), teal = css(el, "--teal", "#2c6b63");
      const xStep = tickStep(spec.xmax - spec.xmin), yStep = tickStep(spec.ymax - spec.ymin);
      const b = J.JSXGraph.initBoard(id.current, { boundingbox: [spec.xmin, spec.ymax, spec.xmax, spec.ymin], axis: true, showCopyright: false, showNavigation: false, pan: { enabled: false }, zoom: { enabled: false },
        defaultAxes: {
          x: { strokeColor: line, ticks: { ticksDistance: xStep, minorTicks: 0, label: { strokeColor: ink, fontSize: 11 } } },
          y: { strokeColor: line, ticks: { ticksDistance: yStep, minorTicks: 0, label: { strokeColor: ink, fontSize: 11 } } } }, grid: true });
      const at = (x: number) => { try { return fn({ ...valsRef.current, x }); } catch { return NaN; } };
      b.create("curve", [(x: number) => x, at, spec.xmin, spec.xmax], { strokeColor: acc, strokeWidth: 3, highlight: false });
      board.current = b; void teal;
      b.update();
    });
    return () => { dead = true; if (board.current) { void loadJxg().then((J) => board.current && J.JSXGraph.freeBoard(board.current)); board.current = null; dots.current = []; } };
  }, [fn, spec]);

  useEffect(() => {
    const b = board.current; if (!b || !host.current) return;
    const teal = css(host.current, "--teal", "#2c6b63");
    for (const d of dots.current) { try { b.removeObject?.(d); } catch { /* gone */ } }
    // Labels sit beside the point, on the side away from the curve: a minimum (vertex of an upward parabola) is labelled below, everything else above.
    dots.current = pts.map((p) => {
      const isMin = p.kind === "vertex" && f(p.x + 0.05) > p.y && f(p.x - 0.05) > p.y;
      return b.create("point", [p.x, p.y], { name: `${+p.x.toFixed(2)}, ${+p.y.toFixed(2)}`, fixed: true, size: 4, strokeColor: teal, fillColor: teal, highlight: false, label: { fontSize: 11, offset: [8, isMin ? 14 : -14], strokeColor: teal } });
    });
    b.update();
  });
  // redraw when a slider moves
  useEffect(() => { board.current?.update(); }, [vals]);

  if (!fn) return <p className="mb-dim">…</p>;
  return (
    <div className="mb-widget mb-fn">
      <div className="mb-boardwrap"><div ref={host} id={id.current} className="mb-board" role="img" aria-label={`y = ${spec.expr}`} /></div>
      <div className="mb-side">
        <p className="mb-eq" aria-live="polite"><M tex={`y = ${toTex(spec.expr)}`} /></p>
        {spec.params.map((p) => (
          <label key={p.name} className="mb-slider"><span className="mb-sname">{p.name}</span>
            <input type="range" min={p.min} max={p.max} step={p.step} value={vals[p.name]} onChange={(e) => setVals({ ...vals, [p.name]: Number(e.target.value) })} />
            <output>{vals[p.name]}</output></label>
        ))}
        {pts.length > 0 && <ul className="mb-pts" aria-label={t("keyPoints")}>{pts.map((p, i) => <li key={i}><b>{t(p.kind as "intercept" | "vertex" | "roots")}</b> ({+p.x.toFixed(2)}, {+p.y.toFixed(2)})</li>)}</ul>}
        <Goals tasks={tasks} done={(k) => taskDone(tasks[k], vals, f)} />
      </div>
    </div>
  );
}

export function Goals({ tasks, done }: { tasks: Task[]; done: (i: number) => boolean }) {
  const { t } = useLang();
  if (!tasks.length) return null;
  return (
    <div className="mb-goalbox" role="group" aria-label={t("goalsTitle")}>
      <p className="mb-goaltitle">{t("goalsTitle")} · <b>{tasks.filter((_, i) => done(i)).length}/{tasks.length} {t("reached")}</b></p>
      <ul className="mb-goals">{tasks.map((k, i) => <li key={i} data-ok={done(i)}><span className="mb-tick" aria-hidden="true">{done(i) ? "✓" : "◎"}</span><span className="mb-target">{t("target")}:</span><span className="sr-only">{done(i) ? "done: " : "to do: "}</span>{k.text}</li>)}</ul>
    </div>
  );
}
