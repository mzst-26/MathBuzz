// JSXGraph renderer: interactive constructions built from the spec with JavaScript functions only. Formulas are
// compiled by lib/expr.ts, never by JessieCode; every text is drawn as SVG text with parse switched off.
import { useEffect, useId, useRef, useState } from "react";
import { fixed, formula, integral, normalPdf, normalProbability, orthocentre, riemann, slidersOf, slope } from "./jsxMath";
import { listOf, numberOf, textOf, type RendererProps } from "./types";

type Item = Record<string, unknown>;
// JSXGraph has its own loose types; this file only needs a few calls
type Board = { create(kind: string, parents: unknown[], attrs?: Item): any; suspendUpdate(): void; unsuspendUpdate(): void; on(event: string, f: () => void): void };
type Jxg = { JSXGraph: { initBoard(id: string, attrs: Item): Board; freeBoard(b: Board): void }; Options: { jc: { compile: boolean } } };

let lib: Promise<Jxg> | null = null;
function loadJsx(): Promise<Jxg> {
  if (!lib) {
    lib = Promise.all([import("jsxgraph"), import("./jsxgraph.css")]).then(([m]) => ((m as { default?: Jxg }).default ?? m) as Jxg);
  }
  return lib;
}

const BLUE = "#2563a8";
const RED = "#c0392b";
const GREEN = "#2e7d4f";

// The bounding box [left, top, right, bottom] of a window spec, or a default
function box(spec: Item, fallback: number[]): number[] {
  const w = spec.window as Item | undefined;
  if (!w) {
    return fallback;
  }
  return [numberOf(w.xMin, -5), numberOf(w.yMax, 5), numberOf(w.xMax, 5), numberOf(w.yMin, -5)];
}

// Live read outs shown under the board as plain text, filled by the builders
let readouts: (() => string)[] = [];

// Add one read out line; the old name is kept so builders read the same
function corner(_board: Board, _bb: number[], _line: number, text: () => string) {
  readouts.push(text);
}

// The graph of y = f(x) across the view, as a curve of JS functions (functiongraph would send "x" through JessieCode)
function graph(board: Board, bb: number[], f: (x: number) => number, attrs: Item) {
  return board.create("curve", [(t: number) => t, f, bb[0], bb[2]], attrs);
}

// Sliders stacked in the top left corner
function makeSliders(board: Board, bb: number[], list: { name: string; min: number; max: number; value: number; step: number }[], fromLine = 0) {
  const h = bb[1] - bb[3];
  const w = bb[2] - bb[0];
  const out: Record<string, { Value(): number }> = {};
  list.forEach((s, i) => {
    const y = bb[1] - h * (0.07 + 0.08 * (i + fromLine));
    out[s.name] = board.create("slider", [[bb[0] + w * 0.05, y], [bb[0] + w * 0.35, y], [s.min, s.value, s.max]],
      { name: s.name, snapWidth: s.step, digits: s.step >= 1 ? 0 : 2, label: { display: "internal", parse: false, fontSize: 13 } });
  });
  return out;
}

function values(sliders: Record<string, { Value(): number }>): Record<string, number> {
  const scope: Record<string, number> = {};
  for (const name of Object.keys(sliders)) {
    scope[name] = sliders[name].Value();
  }
  return scope;
}

const BUILDERS: Record<string, (board: Board, spec: Item, bb: number[]) => void> = {
  functions(board, spec, bb) {
    const sliders = makeSliders(board, bb, slidersOf(spec));
    const colours = [BLUE, RED, GREEN];
    listOf<string>(spec.functions).forEach((text, i) => {
      const f = formula(text, ["x", ...Object.keys(sliders)]);
      graph(board, bb, (x: number) => f({ x, ...values(sliders) }), { strokeColor: colours[i % 3], strokeWidth: 2.5 });
    });
  },
  tangent(board, spec, bb) {
    const f = formula(spec.function, ["x"]);
    const g = (x: number) => f({ x });
    const curve = graph(board, bb, g, { strokeColor: BLUE, strokeWidth: 2.5 });
    const x0 = numberOf(spec.x0, 0);
    const p = board.create("glider", [x0, g(x0), curve], { name: "P", size: 5, color: RED, label: { display: "internal", parse: false } });
    board.create("tangent", [p], { strokeColor: RED, strokeWidth: 1.5, dash: 2 });
    corner(board, bb, 0, () => `x = ${fixed(p.X(), 2)}   gradient = ${fixed(slope(g, p.X()), 3)}`);
    corner(board, bb, 1, () => "Drag P along the curve");
  },
  unitCircle(board, spec, bb) {
    const o = board.create("point", [0, 0], { fixed: true, visible: false });
    const circle = board.create("circle", [o, 1], { strokeColor: "#555", fixed: true });
    const start = (numberOf(spec.angle, 30) * Math.PI) / 180;
    const p = board.create("glider", [Math.cos(start), Math.sin(start), circle], { name: "P", size: 5, color: RED, label: { display: "internal", parse: false } });
    const angle = () => {
      const a = Math.atan2(p.Y(), p.X());
      return a < 0 ? a + 2 * Math.PI : a;
    };
    board.create("segment", [o, p], { strokeColor: "#333" });
    board.create("segment", [[0, 0], [() => p.X(), 0]], { strokeColor: BLUE, strokeWidth: 3 });
    board.create("segment", [[() => p.X(), 0], p], { strokeColor: RED, strokeWidth: 3 });
    if (spec.showTan === true) {
      board.create("segment", [[1, 0], [1, () => Math.tan(angle())]], { strokeColor: GREEN, strokeWidth: 2 });
    }
    corner(board, bb, 0, () => {
      const deg = (angle() * 180) / Math.PI;
      const rad = spec.radians === false ? "" : ` = ${fixed(angle(), 3)} rad`;
      return `angle ${fixed(deg, 1)}°${rad}`;
    });
    corner(board, bb, 1, () => `cos = ${fixed(p.X(), 3)} (blue)   sin = ${fixed(p.Y(), 3)} (red)`);
  },
  triangle(board, spec, bb) {
    const pts = listOf(spec.corners).slice(0, 3).map((c, i) =>
      board.create("point", [numberOf(c.x), numberOf(c.y)], { name: "ABC"[i], size: 4, color: BLUE, label: { display: "internal", parse: false } }));
    if (pts.length < 3) {
      return;
    }
    const [a, b, c] = pts;
    board.create("polygon", [a, b, c], { fillColor: "#cfe0f3", fillOpacity: 0.3, borders: { strokeColor: BLUE } });
    const centres = listOf<string>(spec.centres);
    const made: Record<string, any> = {};
    const style = (colour: string, name: string) => ({ name, size: 4, color: colour, fixed: true, label: { display: "internal", parse: false } });
    if (centres.includes("centroid")) {
      made.centroid = board.create("point", [() => (a.X() + b.X() + c.X()) / 3, () => (a.Y() + b.Y() + c.Y()) / 3], style(RED, "G"));
      for (const [v, p, q] of [[a, b, c], [b, c, a], [c, a, b]]) {
        board.create("segment", [v, board.create("midpoint", [p, q], { visible: false })], { strokeColor: RED, dash: 2, strokeWidth: 1 });
      }
    }
    if (centres.includes("circumcentre")) {
      made.circumcentre = board.create("circumcenter", [a, b, c], style(GREEN, "O"));
      board.create("circumcircle", [a, b, c], { strokeColor: GREEN, dash: 1, center: { visible: false } });
    }
    if (centres.includes("incentre")) {
      made.incentre = board.create("incenter", [a, b, c], style("#7a3cc2", "I"));
      board.create("incircle", [a, b, c], { strokeColor: "#7a3cc2", dash: 1, center: { visible: false } });
    }
    if (centres.includes("orthocentre")) {
      const corners = (): [[number, number], [number, number], [number, number]] => [[a.X(), a.Y()], [b.X(), b.Y()], [c.X(), c.Y()]];
      made.orthocentre = board.create("point", [() => orthocentre(...corners())[0], () => orthocentre(...corners())[1]], style("#b7791f", "H"));
    }
    const key: Record<string, string> = { centroid: "G centroid (red)", circumcentre: "O circumcentre (green)", incentre: "I incentre (violet)", orthocentre: "H orthocentre (orange)" };
    corner(board, bb, 0, () => centres.map((n) => key[n]).filter(Boolean).join(", ") + ". Drag A, B or C.");
    if (spec.eulerLine === true && made.centroid && made.circumcentre) {
      board.create("line", [made.centroid, made.circumcentre], { strokeColor: "#555", strokeWidth: 1.5 });
    }
  },
  vectors(board, spec, bb) {
    const av = (spec.a ?? {}) as Item;
    const bv = (spec.b ?? {}) as Item;
    const o = board.create("point", [0, 0], { fixed: true, name: "O", size: 2, color: "#333", label: { display: "internal", parse: false } });
    const a = board.create("point", [numberOf(av.x, 3), numberOf(av.y, 1)], { name: "a", color: BLUE, size: 4, label: { display: "internal", parse: false } });
    const b = board.create("point", [numberOf(bv.x, 1), numberOf(bv.y, 3)], { name: "b", color: RED, size: 4, label: { display: "internal", parse: false } });
    const arrow = (from: unknown, to: unknown, colour: string, dash = 0) => board.create("arrow", [from, to], { strokeColor: colour, strokeWidth: 2.5, dash });
    arrow(o, a, BLUE);
    arrow(o, b, RED);
    const sum = [() => a.X() + b.X(), () => a.Y() + b.Y()];
    arrow(a, sum, RED, 2);
    arrow(o, sum, GREEN);
    if (spec.showDifference === true) {
      arrow(o, [() => a.X() - b.X(), () => a.Y() - b.Y()], "#7a3cc2", 3);
    }
    if (spec.showComponents === true) {
      board.create("segment", [[0, 0], [() => a.X(), 0]], { strokeColor: BLUE, dash: 1 });
      board.create("segment", [[() => a.X(), 0], a], { strokeColor: BLUE, dash: 1 });
    }
    corner(board, bb, 0, () => `a = (${fixed(a.X(), 1)}, ${fixed(a.Y(), 1)})   b = (${fixed(b.X(), 1)}, ${fixed(b.Y(), 1)})`);
    corner(board, bb, 1, () => `a + b = (${fixed(a.X() + b.X(), 1)}, ${fixed(a.Y() + b.Y(), 1)}) in green`);
  },
  riemann(board, spec, bb) {
    const f = formula(spec.function, ["x"]);
    const g = (x: number) => f({ x });
    const a = numberOf(spec.a, 0);
    const b = numberOf(spec.b, 1);
    const rule = textOf(spec.rule, "left");
    const n = makeSliders(board, bb, [{ name: "n", min: 1, max: 100, value: Math.round(numberOf(spec.n, 6)), step: 1 }]).n;
    const count = () => Math.max(1, Math.round(n.Value()));
    graph(board, bb, g, { strokeColor: BLUE, strokeWidth: 2.5 });
    board.create("riemannsum", [g, count, rule, a, b], { fillColor: "#f2c14e", fillOpacity: 0.45, strokeColor: "#b7791f" });
    const exact = integral(g, a, b);
    corner(board, bb, 1, () => `${rule} sum with n = ${count()}: ${fixed(riemann(g, a, b, count(), rule), 4)}`);
    corner(board, bb, 2, () => `area (exact to 4 dp): ${fixed(exact, 4)}`);
  },
  transform(board, spec, bb) {
    const f = formula(spec.function, ["x"]);
    const s = makeSliders(board, bb, [
      { name: "a", min: -3, max: 3, value: 1, step: 0.1 }, { name: "b", min: -3, max: 3, value: 1, step: 0.1 },
      { name: "c", min: -5, max: 5, value: 0, step: 0.1 }, { name: "d", min: -5, max: 5, value: 0, step: 0.1 },
    ]);
    graph(board, bb, (x: number) => f({ x }), { strokeColor: "#888", strokeWidth: 1.5, dash: 2 });
    graph(board, bb, (x: number) => s.a.Value() * f({ x: s.b.Value() * (x - s.c.Value()) }) + s.d.Value(), { strokeColor: BLUE, strokeWidth: 2.5 });
    corner(board, bb, 4.3, () => `y = ${fixed(s.a.Value(), 1)} f(${fixed(s.b.Value(), 1)}(x - ${fixed(s.c.Value(), 1)})) + ${fixed(s.d.Value(), 1)}`);
  },
  circleTheorem(board, spec, bb) {
    const o = board.create("point", [0, 0], { fixed: true, name: "O", size: 3, color: "#333", label: { display: "internal", parse: false } });
    const circle = board.create("circle", [o, 3], { strokeColor: "#555", fixed: true });
    const glide = (deg: number, name: string, fixedPoint = false) => {
      const r = (deg * Math.PI) / 180;
      return board.create(fixedPoint ? "point" : "glider", fixedPoint ? [3 * Math.cos(r), 3 * Math.sin(r)] : [3 * Math.cos(r), 3 * Math.sin(r), circle],
        { name, size: 4, color: fixedPoint ? "#333" : RED, fixed: fixedPoint, label: { display: "internal", parse: false } });
    };
    const theorem = textOf(spec.theorem, "centre");
    const degrees = (p: any, v: any, q: any) => {
      const a1 = Math.atan2(p.Y() - v.Y(), p.X() - v.X());
      const a2 = Math.atan2(q.Y() - v.Y(), q.X() - v.X());
      let d = Math.abs(a1 - a2) * 180 / Math.PI;
      if (d > 180) {
        d = 360 - d;
      }
      return d;
    };
    const angle = (p: unknown, v: unknown, q: unknown, colour: string) => board.create("nonreflexangle", [p, v, q], { radius: 0.7, fillColor: colour, strokeColor: colour, name: "", label: { visible: false } });
    if (theorem === "semicircle") {
      const a = glide(180, "A", true);
      const b = glide(0, "B", true);
      const c = glide(70, "C");
      board.create("segment", [a, b], { strokeColor: "#333" });
      board.create("polygon", [a, c, b], { fillOpacity: 0.05, borders: { strokeColor: BLUE } });
      angle(a, c, b, RED);
      corner(board, bb, 0, () => `angle ACB = ${fixed(degrees(a, c, b), 1)}°`);
      corner(board, bb, 1, () => "Move C: the angle in a semicircle stays 90°");
      return;
    }
    const a = glide(210, "A");
    const b = glide(330, "B");
    const c = glide(100, "C");
    board.create("segment", [a, c], { strokeColor: BLUE });
    board.create("segment", [b, c], { strokeColor: BLUE });
    angle(a, c, b, RED);
    if (theorem === "sameSegment") {
      const d = glide(40, "D");
      board.create("segment", [a, d], { strokeColor: GREEN });
      board.create("segment", [b, d], { strokeColor: GREEN });
      angle(a, d, b, GREEN);
      corner(board, bb, 0, () => `ACB = ${fixed(degrees(a, c, b), 1)}°   ADB = ${fixed(degrees(a, d, b), 1)}°`);
      corner(board, bb, 1, () => "Move C and D on the same arc: the angles stay equal");
      return;
    }
    board.create("segment", [a, o], { strokeColor: GREEN });
    board.create("segment", [b, o], { strokeColor: GREEN });
    angle(a, o, b, GREEN);
    corner(board, bb, 0, () => `at centre AOB = ${fixed(degrees(a, o, b), 1)}°   at circumference ACB = ${fixed(degrees(a, c, b), 1)}°`);
    corner(board, bb, 1, () => "Move A, B or C: the centre angle is twice the other");
  },
  parametric(board, spec, bb) {
    const fx = formula(spec.x, ["t"]);
    const fy = formula(spec.y, ["t"]);
    const t0 = numberOf(spec.tMin, 0);
    const t1 = numberOf(spec.tMax, 6.283);
    board.create("curve", [(t: number) => fx({ t }), (t: number) => fy({ t }), t0, t1], { strokeColor: BLUE, strokeWidth: 2.5 });
    const t = makeSliders(board, bb, [{ name: "t", min: t0, max: t1, value: t0, step: (t1 - t0) / 200 }]).t;
    board.create("point", [() => fx({ t: t.Value() }), () => fy({ t: t.Value() })], { name: "", size: 5, color: RED, fixed: true });
    corner(board, bb, 1, () => `(x, y) = (${fixed(fx({ t: t.Value() }), 2)}, ${fixed(fy({ t: t.Value() }), 2)})`);
  },
  normal(board, spec, bb) {
    const mean = numberOf(spec.mean, 0);
    const sd = Math.max(0.01, numberOf(spec.sd, 1));
    const pdf = (x: number) => normalPdf(x, mean, sd);
    graph(board, bb, pdf, { strokeColor: BLUE, strokeWidth: 2.5 });
    const axisPoint = (x: number, name: string) => board.create("glider", [x, 0, board.create("line", [[0, 0], [1, 0]], { visible: false })],
      { name, size: 5, color: RED, label: { display: "internal", parse: false } });
    const lo = axisPoint(numberOf(spec.lower, mean - sd), "a");
    const hi = axisPoint(numberOf(spec.upper, mean + sd), "b");
    const shade = board.create("curve", [[0], [0]], { fillColor: "#f2c14e", fillOpacity: 0.5, strokeWidth: 0 });
    shade.updateDataArray = function (this: { dataX: number[]; dataY: number[] }) {
      const l = Math.min(lo.X(), hi.X());
      const u = Math.max(lo.X(), hi.X());
      const xs = [l];
      const ys = [0];
      for (let i = 0; i <= 80; i++) {
        const x = l + ((u - l) * i) / 80;
        xs.push(x);
        ys.push(pdf(x));
      }
      xs.push(u);
      ys.push(0);
      this.dataX = xs;
      this.dataY = ys;
    };
    corner(board, bb, 0, () => {
      const l = Math.min(lo.X(), hi.X());
      const u = Math.max(lo.X(), hi.X());
      return `P(${fixed(l, 2)} < X < ${fixed(u, 2)}) = ${fixed(normalProbability(l, u, mean, sd), 4)}`;
    });
    corner(board, bb, 1, () => `mean ${fixed(mean, 2)}, sd ${fixed(sd, 2)}; drag a and b`);
  },
};

// The default view of templates that have no window param
function defaultBox(spec: Item): number[] {
  const kind = textOf(spec.kind);
  if (kind === "unitCircle") {
    return [-1.7, 1.6, 1.7, -1.4];
  }
  if (kind === "circleTheorem") {
    return [-5, 5, 5, -4];
  }
  if (kind === "normal") {
    const m = numberOf(spec.mean, 0);
    const s = Math.max(0.01, numberOf(spec.sd, 1));
    return [m - 4 * s, 0.55 / s, m + 4 * s, -0.08 / s];
  }
  return [-7, 7, 7, -7];
}

const SQUARE = new Set(["unitCircle", "circleTheorem", "triangle", "vectors"]);

export default function JsxGraphView({ spec }: RendererProps) {
  const host = useRef<HTMLDivElement>(null);
  const readout = useRef<HTMLParagraphElement>(null);
  const id = "la-jxg-" + useId().replace(/[^A-Za-z0-9]/g, "");
  const [error, setError] = useState("");
  const kind = textOf(spec.kind);

  useEffect(() => {
    let live = true;
    let board: Board | null = null;
    let jxg: Jxg | null = null;
    loadJsx()
      .then((JXG) => {
        if (!live || !host.current) {
          return;
        }
        jxg = JXG;
        const build = BUILDERS[kind];
        if (!build) {
          setError("Unknown graph template.");
          return;
        }
        const bb = box(spec, defaultBox(spec));
        board = JXG.JSXGraph.initBoard(id, {
          boundingbox: bb, axis: kind !== "triangle" && kind !== "circleTheorem", keepaspectratio: SQUARE.has(kind),
          showCopyright: false, showNavigation: false, pan: { enabled: false }, zoom: { enabled: false }, renderer: "svg",
        });
        //JessieCode would compile any string snippet with eval, which the CSP blocks, so it must interpret instead
        JXG.Options.jc.compile = false;
        readouts = [];
        board.suspendUpdate();
        build(board, spec, bb);
        const lines = readouts;
        const refresh = () => {
          if (readout.current) {
            readout.current.textContent = lines.map((line) => line()).join("\n");
          }
        };
        board.on("update", refresh);
        board.unsuspendUpdate();
        refresh();
      })
      .catch(() => live && setError("This graph could not be drawn."));
    return () => {
      live = false;
      if (board && jxg) {
        jxg.JSXGraph.freeBoard(board);
      }
    };
  }, [spec, kind, id]);

  return (
    <>
      <div id={id} ref={host} className={`la-br-jxg jxgbox${SQUARE.has(kind) ? " square" : ""}`} role="application" aria-label={`Interactive ${kind} graph`} />
      <p ref={readout} className="la-br-readout" aria-live="polite" />
      {error ? <p className="la-br-error" role="alert">{error}</p> : null}
    </>
  );
}
