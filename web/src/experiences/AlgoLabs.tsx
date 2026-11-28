// Algorithm animations: watch sorting happen bar by bar, and watch a search find its way across a grid.
import { useEffect, useMemo, useRef, useState } from "react";
import type { WidgetProps } from "./types";

// ---------------------------------------------------------------- sorting
interface Frame { arr: number[]; a: number; b: number; kind: "compare" | "swap" | "done"; compares: number; swaps: number }
function sortFrames(name: string, start: number[]): Frame[] {
  const arr = start.slice();
  const out: Frame[] = [];
  let c = 0, s = 0;
  const push = (a: number, b: number, kind: Frame["kind"]) => out.push({ arr: arr.slice(), a, b, kind, compares: c, swaps: s });
  const swap = (i: number, j: number) => { [arr[i], arr[j]] = [arr[j], arr[i]]; s++; push(i, j, "swap"); };
  const n = arr.length;
  if (name === "bubble") {
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < n - 1 - i; j++) { c++; push(j, j + 1, "compare"); if (arr[j] > arr[j + 1]) swap(j, j + 1); }
  } else if (name === "selection") {
    for (let i = 0; i < n - 1; i++) { let m = i; for (let j = i + 1; j < n; j++) { c++; push(m, j, "compare"); if (arr[j] < arr[m]) m = j; } if (m !== i) swap(i, m); }
  } else if (name === "insertion") {
    for (let i = 1; i < n; i++) { let j = i; while (j > 0) { c++; push(j - 1, j, "compare"); if (arr[j - 1] > arr[j]) { swap(j - 1, j); j--; } else break; } }
  } else {
    const quick = (lo: number, hi: number) => {
      if (lo >= hi) return;
      const p = arr[hi]; let i = lo;
      for (let j = lo; j < hi; j++) { c++; push(j, hi, "compare"); if (arr[j] < p) { if (i !== j) swap(i, j); i++; } }
      if (i !== hi) swap(i, hi);
      quick(lo, i - 1); quick(i + 1, hi);
    };
    quick(0, n - 1);
  }
  push(-1, -1, "done");
  return out;
}
const NOTES: Record<string, string> = {
  bubble: "Swaps neighbours that are in the wrong order, again and again.",
  selection: "Finds the smallest of what is left and puts it in place.",
  insertion: "Slides each new bar back into the sorted part, like sorting cards.",
  quick: "Picks a pivot, puts smaller bars left of it and larger right, then repeats on each side.",
};
interface SortSpec { algorithms: string[]; size: number }
function shuffle(n: number): number[] {
  const a = Array.from({ length: n }, (_, i) => i + 1);
  for (let i = n - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}
export function SortVisualiser({ spec, report }: WidgetProps<SortSpec>) {
  const [name, setName] = useState(spec.algorithms[0]);
  const [data, setData] = useState(() => shuffle(spec.size));
  const [i, setI] = useState(0);
  const [on, setOn] = useState(false);
  const [speed, setSpeed] = useState(60);
  const frames = useMemo(() => sortFrames(name, data), [name, data]);
  const f = frames[Math.min(i, frames.length - 1)];
  const finished = f.kind === "done";
  useEffect(() => {
    if (!on) return;
    if (finished) { setOn(false); report({ action: "finished" }); return; }
    const t = window.setTimeout(() => setI((x) => x + 1), 1000 / (speed / 10));
    return () => window.clearTimeout(t);
  }, [on, i, speed, finished, report]);
  const reset = (d: number[]) => { setData(d); setI(0); setOn(false); };
  return (
    <div className="xp-body">
      <div className="xp-bars" role="img" aria-label="Bars being sorted">
        {f.arr.map((v, k) => <div key={k} className={`xp-bar${finished ? " ok" : k === f.a || k === f.b ? (f.kind === "swap" ? " swap" : " cmp") : ""}`} style={{ height: `${(v / spec.size) * 100}%` }} />)}
      </div>
      <div className="xp-stats"><span>Comparisons <b>{f.compares}</b></span><span>Swaps <b>{f.swaps}</b></span></div>
      <p className="xp-dim">{NOTES[name]}</p>
      <div className="xp-row">
        <button type="button" className="xp-play" aria-label={on ? "Pause" : "Play"} onClick={() => { if (finished) reset(shuffle(spec.size)); else setOn(!on); }}>{on ? "❚❚" : "▶"}</button>
        <button type="button" className="xp-btn ghost" disabled={finished} onClick={() => { setOn(false); setI(i + 1); }}>Step</button>
        <button type="button" className="xp-btn ghost" onClick={() => reset(shuffle(spec.size))}>Shuffle</button>
        <label className="xp-slider"><b>Speed</b><input type="range" min={10} max={200} value={speed} onChange={(e) => setSpeed(Number(e.target.value))} /></label>
      </div>
      {spec.algorithms.length > 1 ? <div className="xp-seg" role="radiogroup" aria-label="Algorithm">{spec.algorithms.map((a) => <button key={a} type="button" role="radio" aria-checked={a === name} onClick={() => { setName(a); setI(0); setOn(false); }}>{a}</button>)}</div> : null}
    </div>
  );
}

// ---------------------------------------------------------------- pathfinding
interface PathSpec { rows: number; cols: number; walls: number[][]; start: number[]; goal: number[]; algorithms: string[] }
type Cell = [number, number];
function search(name: string, rows: number, cols: number, walls: Set<string>, s: Cell, g: Cell) {
  const key = (c: Cell) => `${c[0]},${c[1]}`;
  const h = (c: Cell) => Math.abs(c[0] - g[0]) + Math.abs(c[1] - g[1]);
  const open: { c: Cell; cost: number }[] = [{ c: s, cost: 0 }];
  const from = new Map<string, Cell | null>([[key(s), null]]);
  const dist = new Map<string, number>([[key(s), 0]]);
  const order: Cell[] = [];
  let found = false;
  while (open.length) {
    let pick = 0;
    if (name === "dfs") pick = open.length - 1;
    else if (name === "astar") { for (let i = 1; i < open.length; i++) if (open[i].cost + h(open[i].c) < open[pick].cost + h(open[pick].c)) pick = i; }
    const { c, cost } = open.splice(pick, 1)[0];
    order.push(c);
    if (key(c) === key(g)) { found = true; break; }
    for (const [dr, dc] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const n: Cell = [c[0] + dr, c[1] + dc];
      if (n[0] < 0 || n[1] < 0 || n[0] >= rows || n[1] >= cols || walls.has(key(n))) continue;
      if (from.has(key(n)) && !(name === "astar" && (dist.get(key(n)) ?? 9e9) > cost + 1)) continue;
      from.set(key(n), c); dist.set(key(n), cost + 1);
      open.push({ c: n, cost: cost + 1 });
    }
  }
  const path: Cell[] = [];
  if (found) for (let c: Cell | null = g; c; c = from.get(key(c)) ?? null) path.unshift(c);
  return { order, path };
}
const NOTE2: Record<string, string> = {
  bfs: "Breadth-first: spreads out evenly in rings, so the first path it finds is the shortest.",
  dfs: "Depth-first: dives down one way as far as it can. It finds a path, not always the shortest.",
  astar: "A*: spreads towards the goal first, using a guess of the distance left. Usually far fewer cells.",
};
export function Pathfinder({ spec, report }: WidgetProps<PathSpec>) {
  const [name, setName] = useState(spec.algorithms[0]);
  const [walls, setWalls] = useState(() => new Set(spec.walls.map((w) => `${w[0]},${w[1]}`)));
  const [shown, setShown] = useState(0);
  const [on, setOn] = useState(false);
  const start = spec.start as Cell, goal = spec.goal as Cell;
  const res = useMemo(() => search(name, spec.rows, spec.cols, walls, start, goal), [name, walls, spec.rows, spec.cols, start, goal]);
  const reported = useRef(false);
  useEffect(() => {
    if (!on) return;
    if (shown >= res.order.length + res.path.length) { setOn(false); if (!reported.current) { reported.current = true; report({ action: "finished" }); } return; }
    const t = window.setTimeout(() => setShown((x) => x + 1), 35);
    return () => window.clearTimeout(t);
  }, [on, shown, res, report]);
  const visited = new Set(res.order.slice(0, shown).map((c) => `${c[0]},${c[1]}`));
  const pathShown = new Set(res.path.slice(0, Math.max(0, shown - res.order.length)).map((c) => `${c[0]},${c[1]}`));
  const toggle = (r: number, c: number) => {
    const k = `${r},${c}`;
    if (k === `${start[0]},${start[1]}` || k === `${goal[0]},${goal[1]}`) return;
    const n = new Set(walls); if (n.has(k)) n.delete(k); else n.add(k);
    setWalls(n); setShown(0); setOn(false); report({ action: "wall" });
  };
  return (
    <div className="xp-body">
      <div className="xp-maze" style={{ gridTemplateColumns: `repeat(${spec.cols}, 1fr)` }} role="grid" aria-label="Maze">
        {Array.from({ length: spec.rows * spec.cols }, (_, i) => {
          const r = Math.floor(i / spec.cols), c = i % spec.cols, k = `${r},${c}`;
          const cls = k === `${start[0]},${start[1]}` ? "start" : k === `${goal[0]},${goal[1]}` ? "goal" : walls.has(k) ? "wall" : pathShown.has(k) ? "path" : visited.has(k) ? "seen" : "";
          return <button key={i} type="button" className={cls} aria-label={`Row ${r + 1} column ${c + 1}${cls ? " " + cls : ""}`} onClick={() => toggle(r, c)} />;
        })}
      </div>
      <div className="xp-stats"><span>Cells explored <b>{Math.min(shown, res.order.length)}</b></span><span>Path length <b>{res.path.length ? res.path.length - 1 : "none"}</b></span></div>
      <p className="xp-dim">{NOTE2[name]} Tap cells to build walls.</p>
      <div className="xp-row">
        <button type="button" className="xp-play" aria-label={on ? "Pause" : "Play"} onClick={() => { if (shown >= res.order.length + res.path.length) setShown(0); setOn(!on); }}>{on ? "❚❚" : "▶"}</button>
        <button type="button" className="xp-btn ghost" onClick={() => { setShown(0); setOn(false); }}>Reset</button>
        {spec.algorithms.length > 1 ? <div className="xp-seg" role="radiogroup" aria-label="Algorithm">{spec.algorithms.map((a) => <button key={a} type="button" role="radio" aria-checked={a === name} onClick={() => { setName(a); setShown(0); setOn(false); }}>{a === "astar" ? "A*" : a.toUpperCase()}</button>)}</div> : null}
      </div>
    </div>
  );
}
