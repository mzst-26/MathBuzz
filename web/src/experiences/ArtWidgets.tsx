// Art widgets: a colour lab (hue, saturation, lightness and harmonies), a paint canvas with composition guides,
// and hand-drawn style scenes (pencil sketch, watercolour, ink) made from a few shapes.
import { useEffect, useRef, useState, type ReactElement } from "react";
import type { WidgetProps } from "./types";

// ---------------------------------------------------------------- colour lab
interface ColourSpec { hue: number; sat: number; light: number; scheme: string }
const hsl = (h: number, s: number, l: number) => `hsl(${((h % 360) + 360) % 360} ${s}% ${l}%)`;
function hexOf(h: number, s: number, l: number): string {
  const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
  const f = (n: number) => { const k = (n + h / 30) % 12; const c = l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); return Math.round(255 * c).toString(16).padStart(2, "0"); };
  return `#${f(0)}${f(8)}${f(4)}`;
}
const SCHEMES: Record<string, number[]> = { complementary: [0, 180], analogous: [-30, 0, 30], triadic: [0, 120, 240], "split-complementary": [0, 150, 210], tetradic: [0, 90, 180, 270], monochrome: [0] };
export function ColourLab({ spec, report }: WidgetProps<ColourSpec>) {
  const [h, setH] = useState(spec.hue);
  const [s, setS] = useState(spec.sat);
  const [l, setL] = useState(spec.light);
  const [scheme, setScheme] = useState(spec.scheme);
  const moved = useRef(false);
  const set = (fn: () => void) => { fn(); if (!moved.current) { moved.current = true; report({ action: "moved" }); } };
  const swatches = scheme === "monochrome" ? [-30, -15, 0, 15, 30].map((d) => ({ c: hsl(h, s, Math.max(8, Math.min(92, l + d))), t: hexOf(h, s, Math.max(8, Math.min(92, l + d))) })) : (SCHEMES[scheme] ?? [0]).map((d) => ({ c: hsl(h + d, s, l), t: hexOf(h + d, s, l) }));
  return (
    <div className="xp-body">
      <div className="xp-swatches">{swatches.map((w, i) => <div key={i} style={{ background: w.c }}><span>{w.t}</span></div>)}</div>
      <div className="xp-wheel" aria-hidden="true">{Array.from({ length: 24 }, (_, i) => <i key={i} style={{ background: hsl(i * 15, s, l), transform: `rotate(${i * 15}deg) translateY(-46px)`, outline: Math.abs(i * 15 - h) < 8 ? "3px solid #222" : "none" }} />)}</div>
      <label className="xp-slider"><b>Hue</b><input type="range" min={0} max={359} value={h} style={{ accentColor: hsl(h, 80, 50) }} onChange={(e) => set(() => setH(Number(e.target.value)))} /><output>{h}°</output></label>
      <label className="xp-slider"><b>Saturation</b><input type="range" min={0} max={100} value={s} onChange={(e) => set(() => setS(Number(e.target.value)))} /><output>{s}%</output></label>
      <label className="xp-slider"><b>Lightness</b><input type="range" min={5} max={95} value={l} onChange={(e) => set(() => setL(Number(e.target.value)))} /><output>{l}%</output></label>
      <div className="xp-seg" role="radiogroup" aria-label="Colour scheme">{Object.keys(SCHEMES).map((k) => <button key={k} type="button" role="radio" aria-checked={k === scheme} onClick={() => setScheme(k)}>{k}</button>)}</div>
    </div>
  );
}

// ---------------------------------------------------------------- paint canvas
interface PaintSpec { palette: string[]; brush: "watercolour" | "ink" | "pencil"; guide: string; prompt: string }
function Guide({ kind }: { kind: string }) {
  if (kind === "none") return null;
  const L = (x1: number, y1: number, x2: number, y2: number, k: string) => <line key={k} x1={x1} y1={y1} x2={x2} y2={y2} />;
  let lines: ReactElement[] = [];
  if (kind === "thirds") lines = [L(133, 0, 133, 300, "a"), L(267, 0, 267, 300, "b"), L(0, 100, 400, 100, "c"), L(0, 200, 400, 200, "d")];
  else if (kind === "golden") lines = [L(247, 0, 247, 300, "a"), L(153, 0, 153, 300, "b"), L(0, 185, 400, 185, "c"), L(0, 115, 400, 115, "d")];
  else if (kind === "grid") for (let i = 1; i < 8; i++) lines.push(L(i * 50, 0, i * 50, 300, `v${i}`), L(0, i * 37.5, 400, i * 37.5, `h${i}`));
  else lines = [L(0, 150, 400, 150, "h"), ...[-200, -100, 0, 100, 200, 300, 400, 500, 600].map((x, i) => L(x, 300, 200, 150, `p${i}`))];
  return <svg className="xp-guide" viewBox="0 0 400 300" aria-hidden="true" preserveAspectRatio="none">{lines}</svg>;
}
export function PaintCanvas({ spec, report }: WidgetProps<PaintSpec>) {
  const cv = useRef<HTMLCanvasElement>(null);
  const [colour, setColour] = useState(spec.palette[0]);
  const [size, setSize] = useState(spec.brush === "watercolour" ? 26 : 5);
  const [guide, setGuide] = useState(spec.guide);
  const stack = useRef<ImageData[]>([]);
  const drawing = useRef<{ x: number; y: number } | null>(null);
  const strokes = useRef(0);
  useEffect(() => { const c = cv.current; if (!c) return; const g = c.getContext("2d"); if (!g) return; g.fillStyle = "#fbf8f1"; g.fillRect(0, 0, c.width, c.height); }, []);
  const pos = (e: React.PointerEvent) => { const c = cv.current!; const r = c.getBoundingClientRect(); return { x: ((e.clientX - r.left) / r.width) * c.width, y: ((e.clientY - r.top) / r.height) * c.height }; };
  const down = (e: React.PointerEvent) => {
    const c = cv.current!, g = c.getContext("2d")!;
    stack.current.push(g.getImageData(0, 0, c.width, c.height)); if (stack.current.length > 20) stack.current.shift();
    c.setPointerCapture(e.pointerId); drawing.current = pos(e);
  };
  const move = (e: React.PointerEvent) => {
    if (!drawing.current) return;
    const g = cv.current!.getContext("2d")!, p = pos(e), q = drawing.current;
    g.lineCap = "round"; g.lineJoin = "round"; g.strokeStyle = colour;
    if (spec.brush === "watercolour") { g.globalAlpha = 0.16; g.lineWidth = size; g.globalCompositeOperation = "multiply"; for (let k = 0; k < 3; k++) { g.beginPath(); g.moveTo(q.x + (Math.random() - 0.5) * 4, q.y + (Math.random() - 0.5) * 4); g.lineTo(p.x, p.y); g.stroke(); } }
    else if (spec.brush === "pencil") { g.globalAlpha = 0.55; g.lineWidth = size / 2; for (let k = 0; k < 2; k++) { g.beginPath(); g.moveTo(q.x + (Math.random() - 0.5) * 1.5, q.y + (Math.random() - 0.5) * 1.5); g.lineTo(p.x, p.y); g.stroke(); } }
    else { g.globalAlpha = 1; g.lineWidth = size / 1.6; g.beginPath(); g.moveTo(q.x, q.y); g.lineTo(p.x, p.y); g.stroke(); }
    g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
    drawing.current = p;
  };
  const up = () => { if (drawing.current && ++strokes.current === 5) report({ action: "painted" }); drawing.current = null; };
  const undo = () => { const c = cv.current!, last = stack.current.pop(); if (last) c.getContext("2d")!.putImageData(last, 0, 0); };
  const clear = () => { const c = cv.current!, g = c.getContext("2d")!; stack.current.push(g.getImageData(0, 0, c.width, c.height)); g.fillStyle = "#fbf8f1"; g.fillRect(0, 0, c.width, c.height); };
  return (
    <div className="xp-body">
      {spec.prompt ? <p className="xp-dim">{spec.prompt}</p> : null}
      <div className="xp-canvas"><canvas ref={cv} width={800} height={600} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up} aria-label="Painting canvas" /><Guide kind={guide} /></div>
      <div className="xp-row">
        <div className="xp-pal" role="radiogroup" aria-label="Colours">{spec.palette.map((c) => <button key={c} type="button" role="radio" aria-checked={c === colour} aria-label={c} style={{ background: c }} onClick={() => setColour(c)} />)}</div>
        <label className="xp-slider"><b>Brush</b><input type="range" min={2} max={48} value={size} onChange={(e) => setSize(Number(e.target.value))} /></label>
      </div>
      <div className="xp-row">
        <label className="xp-sel">Guide <select value={guide} onChange={(e) => setGuide(e.target.value)}>{["none", "thirds", "golden", "grid", "perspective"].map((g) => <option key={g}>{g}</option>)}</select></label>
        <span className="xp-grow" /><button type="button" className="xp-btn ghost" onClick={undo}>Undo</button><button type="button" className="xp-btn ghost" onClick={clear}>Clear</button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- hand-drawn scenes
export interface SketchItem { shape: "circle" | "ellipse" | "rect" | "triangle" | "line" | "text"; x: number; y: number; w: number; h: number; colour: string; label: string }
interface SketchSpec { style: "sketch" | "watercolour" | "ink"; paper: string; title: string; items: SketchItem[] }
export function SketchScene({ spec, report }: WidgetProps<SketchSpec>) {
  const [again, setAgain] = useState(0);
  const id = useRef(`sk${Math.random().toString(36).slice(2, 7)}`).current;
  const X = (v: number) => v * 4, Y = (v: number) => v * 3;
  const water = spec.style === "watercolour", ink = spec.style === "ink";
  const shape = (it: SketchItem, i: number) => {
    const fill = ink ? "none" : it.colour, common = { fill, stroke: ink ? "#1d1d1d" : water ? it.colour : "#3a3a3a", strokeWidth: ink ? 3 : water ? 2 : 2.2, fillOpacity: water ? 0.55 : ink ? 0 : 0.85, filter: `url(#${id}-${water ? "w" : "s"})`, className: "xp-draw", style: { animationDelay: `${i * 0.25}s` } };
    const cx = X(it.x), cy = Y(it.y), w = X(it.w), h = Y(it.h);
    if (it.shape === "circle") return <circle key={i} cx={cx} cy={cy} r={Math.min(w, h) / 2} {...common} />;
    if (it.shape === "ellipse") return <ellipse key={i} cx={cx} cy={cy} rx={w / 2} ry={h / 2} {...common} />;
    if (it.shape === "rect") return <rect key={i} x={cx - w / 2} y={cy - h / 2} width={w} height={h} rx={3} {...common} />;
    if (it.shape === "triangle") return <polygon key={i} points={`${cx},${cy - h / 2} ${cx + w / 2},${cy + h / 2} ${cx - w / 2},${cy + h / 2}`} {...common} />;
    if (it.shape === "line") return <line key={i} x1={cx - w / 2} y1={cy - h / 2} x2={cx + w / 2} y2={cy + h / 2} {...common} fill="none" stroke={ink || !water ? "#3a3a3a" : it.colour} strokeWidth={water ? 6 : 2.4} strokeLinecap="round" />;
    return <text key={i} x={cx} y={cy} textAnchor="middle" className="xp-sk-text" fill="#3a3a3a">{it.label}</text>;
  };
  return (
    <div className="xp-body">
      <figure className="xp-art" onClick={() => { setAgain(again + 1); report({ action: "replay" }); }} title="Tap to draw it again">
        <svg key={again} viewBox="0 0 400 300" role="img" aria-label={spec.title}>
          <defs>
            <filter id={`${id}-s`}><feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="3" /><feDisplacementMap in="SourceGraphic" scale="4" /></filter>
            <filter id={`${id}-w`} x="-10%" y="-10%" width="120%" height="120%"><feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="3" seed="8" result="n" /><feDisplacementMap in="SourceGraphic" in2="n" scale="9" result="d" /><feGaussianBlur in="d" stdDeviation="1.2" /></filter>
            <filter id={`${id}-p`}><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="2" /><feColorMatrix values="0 0 0 0 0.45  0 0 0 0 0.4  0 0 0 0 0.3  0 0 0 0.09 0" /></filter>
          </defs>
          <rect width="400" height="300" fill={spec.paper} />
          {spec.items.map(shape)}
          <rect width="400" height="300" filter={`url(#${id}-p)`} pointerEvents="none" />
        </svg>
        <figcaption>{spec.title}<span>tap to draw again</span></figcaption>
      </figure>
    </div>
  );
}
