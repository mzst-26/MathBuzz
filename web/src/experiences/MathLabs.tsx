// Game-style maths and science labs: drag a shape and watch its measures, fire a projectile at a target,
// roll dice until the bars match the probability, flip bits to make a number.
import { useEffect, useRef, useState } from "react";
import type { WidgetProps } from "./types";

// ---------------------------------------------------------------- shape lab
interface ShapeSpec { sides: number; show: string[]; goal: { measure: "area" | "perimeter"; value: number } | null }
type Pt = { x: number; y: number };
const U = 20, GW = 20, GH = 14;
const dist = (a: Pt, b: Pt) => Math.hypot(a.x - b.x, a.y - b.y);
function startPoints(n: number): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i < n; i++) { const a = -Math.PI / 2 + (i * 2 * Math.PI) / n; out.push({ x: Math.round(10 + 4 * Math.cos(a)), y: Math.round(7 + 4 * Math.sin(a)) }); }
  return out;
}
const areaOf = (p: Pt[]) => Math.abs(p.reduce((s, a, i) => { const b = p[(i + 1) % p.length]; return s + (a.x * b.y - b.x * a.y); }, 0)) / 2;
const angleAt = (p: Pt[], i: number) => {
  const a = p[(i + p.length - 1) % p.length], b = p[i], c = p[(i + 1) % p.length];
  const v1 = { x: a.x - b.x, y: a.y - b.y }, v2 = { x: c.x - b.x, y: c.y - b.y };
  const d = (v1.x * v2.x + v1.y * v2.y) / (Math.hypot(v1.x, v1.y) * Math.hypot(v2.x, v2.y) || 1);
  return (Math.acos(Math.max(-1, Math.min(1, d))) * 180) / Math.PI;
};
export function ShapeLab({ spec, report }: WidgetProps<ShapeSpec>) {
  const [pts, setPts] = useState<Pt[]>(() => startPoints(spec.sides));
  const [drag, setDrag] = useState<number | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const won = useRef(false);
  const area = areaOf(pts);
  const per = pts.reduce((s, a, i) => s + dist(a, pts[(i + 1) % pts.length]), 0);
  const value = spec.goal?.measure === "perimeter" ? per : area;
  const hit = !!spec.goal && Math.abs(value - spec.goal.value) < 0.05 * spec.goal.value + 0.01;
  useEffect(() => { if (hit && !won.current) { won.current = true; report({ action: "goal", correct: true }); } }, [hit, report]);
  const move = (e: React.PointerEvent) => {
    if (drag === null || !svg.current) return;
    const r = svg.current.getBoundingClientRect();
    const x = Math.max(0, Math.min(GW, Math.round(((e.clientX - r.left) / r.width) * GW)));
    const y = Math.max(0, Math.min(GH, Math.round(((e.clientY - r.top) / r.height) * GH)));
    setPts(pts.map((p, i) => (i === drag ? { x, y } : p)));
  };
  const show = (k: string) => spec.show.includes(k);
  const names = "ABCDEF";
  return (
    <div className="xp-body">
      <svg ref={svg} className="xp-shape" viewBox={`0 0 ${GW * U} ${GH * U}`} onPointerMove={move} onPointerUp={() => setDrag(null)} onPointerLeave={() => setDrag(null)} role="group" aria-label="Drag the corners">
        {Array.from({ length: GW + 1 }, (_, i) => <line key={`v${i}`} x1={i * U} x2={i * U} y1={0} y2={GH * U} className="xp-grid" />)}
        {Array.from({ length: GH + 1 }, (_, i) => <line key={`h${i}`} y1={i * U} y2={i * U} x1={0} x2={GW * U} className="xp-grid" />)}
        <polygon points={pts.map((p) => `${p.x * U},${p.y * U}`).join(" ")} className={`xp-poly${hit ? " win" : ""}`} />
        {show("sides") ? pts.map((a, i) => { const b = pts[(i + 1) % pts.length]; return <text key={i} x={((a.x + b.x) / 2) * U} y={((a.y + b.y) / 2) * U - 5} textAnchor="middle" className="xp-len">{dist(a, b).toFixed(1)}</text>; }) : null}
        {show("angles") ? pts.map((p, i) => <text key={i} x={p.x * U} y={p.y * U + (p.y > 7 ? 20 : -12)} textAnchor="middle" className="xp-ang">{Math.round(angleAt(pts, i))}°</text>) : null}
        {pts.map((p, i) => <g key={i} onPointerDown={(e) => { (e.target as Element).setPointerCapture?.(e.pointerId); setDrag(i); }} className="xp-vertex"><circle cx={p.x * U} cy={p.y * U} r={11} /><text x={p.x * U} y={p.y * U + 4} textAnchor="middle">{names[i]}</text></g>)}
      </svg>
      <div className="xp-stats">
        {show("area") ? <span>Area <b>{area.toFixed(1)}</b></span> : null}
        {show("perimeter") ? <span>Perimeter <b>{per.toFixed(1)}</b></span> : null}
        {show("angles") ? <span>Angles add to <b>{Math.round(pts.reduce((s, _, i) => s + angleAt(pts, i), 0))}°</b></span> : null}
      </div>
      {spec.goal ? <div className={`xp-res ${hit ? "ok" : ""}`} role="status">{hit ? `✓ ${spec.goal.measure} is ${spec.goal.value}` : `Goal: make the ${spec.goal.measure} about ${spec.goal.value}`}</div> : null}
    </div>
  );
}

// ---------------------------------------------------------------- projectile game
interface ProjSpec { gravity: number; targetX: number; targetR: number; maxSpeed: number }
export function Projectile({ spec, report }: WidgetProps<ProjSpec>) {
  const [angle, setAngle] = useState(45);
  const [speed, setSpeed] = useState(Math.round(spec.maxSpeed / 2));
  const [trail, setTrail] = useState<Pt[]>([]);
  const [flying, setFlying] = useState(false);
  const [msg, setMsg] = useState("");
  const raf = useRef(0);
  const WX = 60, WY = 30, W = 480, H = 240;
  const sx = (x: number) => (x / WX) * W, sy = (y: number) => H - (y / WY) * H;
  const fire = () => {
    cancelAnimationFrame(raf.current);
    const th = (angle * Math.PI) / 180, vx = speed * Math.cos(th), vy = speed * Math.sin(th);
    const start = performance.now();
    setFlying(true); setMsg(""); setTrail([]);
    const step = (now: number) => {
      const t = ((now - start) / 1000) * 2.2;
      const x = vx * t, y = vy * t - 0.5 * spec.gravity * t * t;
      if (y < 0) {
        const landX = vx * ((2 * vy) / spec.gravity);
        const ok = Math.abs(landX - spec.targetX) <= spec.targetR;
        setMsg(ok ? `✓ Hit! It landed ${landX.toFixed(1)} m away.` : `Landed ${landX.toFixed(1)} m away, the target is at ${spec.targetX} m.`);
        report({ action: "fire", correct: ok });
        setFlying(false);
        return;
      }
      setTrail((tr) => [...tr, { x, y }]);
      raf.current = requestAnimationFrame(step);
    };
    raf.current = requestAnimationFrame(step);
  };
  useEffect(() => () => cancelAnimationFrame(raf.current), []);
  const last = trail[trail.length - 1];
  return (
    <div className="xp-body">
      <svg className="xp-proj" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Projectile game">
        <rect x={0} y={H - 14} width={W} height={14} className="xp-ground" />
        <rect x={sx(spec.targetX - spec.targetR)} y={H - 20} width={sx(spec.targetR * 2)} height={10} className="xp-target" />
        <polyline points={trail.map((p) => `${sx(p.x)},${sy(p.y)}`).join(" ")} className="xp-trail" />
        <g transform={`rotate(${-angle} 14 ${H - 14})`}><rect x={14} y={H - 20} width={34} height={8} rx={3} className="xp-cannon" /></g>
        <circle cx={last ? sx(last.x) : 14} cy={last ? sy(last.y) : H - 14} r={6} className="xp-ball" />
      </svg>
      <label className="xp-slider"><b>Angle {angle}°</b><input type="range" min={5} max={85} value={angle} onChange={(e) => setAngle(Number(e.target.value))} /></label>
      <label className="xp-slider"><b>Speed {speed} m/s</b><input type="range" min={5} max={spec.maxSpeed} value={speed} onChange={(e) => setSpeed(Number(e.target.value))} /></label>
      <div className="xp-row"><button type="button" className="xp-btn" disabled={flying} onClick={fire}>Fire</button><span className={`xp-res ${msg.startsWith("✓") ? "ok" : ""}`} role="status">{msg}</span></div>
    </div>
  );
}

// ---------------------------------------------------------------- dice lab
interface DiceSpec { mode: "dice" | "coin"; count: number }
export function DiceLab({ spec, report }: WidgetProps<DiceSpec>) {
  const faces = spec.mode === "coin" ? 2 : 6;
  const lo = spec.count, hi = spec.count * faces;
  const [tally, setTally] = useState<Record<number, number>>({});
  const [last, setLast] = useState<number[]>([]);
  const total = Object.values(tally).reduce((a, b) => a + b, 0);
  const roll = (n: number) => {
    const t = { ...tally };
    let l: number[] = [];
    for (let i = 0; i < n; i++) {
      l = Array.from({ length: spec.count }, () => 1 + Math.floor(Math.random() * faces));
      const s = l.reduce((a, b) => a + b, 0);
      t[s] = (t[s] ?? 0) + 1;
    }
    setTally(t); setLast(l);
    if (total + n >= 100 && total < 100) report({ action: "hundred" });
  };
  // the chance of each total by counting the ways (convolution)
  let ways: number[] = [1];
  for (let d = 0; d < spec.count; d++) { const next = new Array(ways.length + faces - 1).fill(0); ways.forEach((w, i) => { for (let f = 0; f < faces; f++) next[i + f] += w; }); ways = next; }
  const sums = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
  const maxP = Math.max(...ways) / faces ** spec.count;
  const maxSeen = Math.max(1, ...sums.map((s) => (tally[s] ?? 0) / Math.max(1, total)), maxP);
  return (
    <div className="xp-body">
      <div className="xp-dice" aria-live="polite">{last.map((v, i) => <span key={i} className="xp-die">{spec.mode === "coin" ? (v === 1 ? "H" : "T") : v}</span>)}{!last.length ? <span className="xp-dim">Roll to start.</span> : null}</div>
      <div className="xp-hist" role="img" aria-label="How often each total came up">
        {sums.map((s, i) => {
          const seen = (tally[s] ?? 0) / Math.max(1, total), p = ways[i] / faces ** spec.count;
          return <div key={s} className="xp-hcol"><div className="xp-hbar" style={{ height: `${(seen / maxSeen) * 100}%` }} /><i style={{ bottom: `${(p / maxSeen) * 100}%` }} /><small>{spec.mode === "coin" && spec.count === 1 ? (s === 1 ? "H" : "T") : s}</small></div>;
        })}
      </div>
      <div className="xp-row"><button type="button" className="xp-btn" onClick={() => roll(1)}>Roll</button><button type="button" className="xp-btn ghost" onClick={() => roll(100)}>Roll 100</button><button type="button" className="xp-btn ghost" onClick={() => { setTally({}); setLast([]); }}>Reset</button><span className="xp-dim">{total} rolls · the dashes show the true chance</span></div>
    </div>
  );
}

// ---------------------------------------------------------------- bit flipper
interface BitSpec { bits: number; target: number | null }
export function BitFlipper({ spec, report }: WidgetProps<BitSpec>) {
  const [bits, setBits] = useState<boolean[]>(() => new Array(spec.bits).fill(false));
  const value = bits.reduce((s, b, i) => s + (b ? 2 ** (spec.bits - 1 - i) : 0), 0);
  const done = useRef(false);
  useEffect(() => { if (spec.target !== null && value === spec.target && !done.current) { done.current = true; report({ action: "target", correct: true }); } }, [value, spec.target, report]);
  return (
    <div className="xp-body">
      <div className="xp-bits">
        {bits.map((b, i) => <button key={i} type="button" aria-pressed={b} aria-label={`Bit worth ${2 ** (spec.bits - 1 - i)}`} className={b ? "on" : ""} onClick={() => setBits(bits.map((v, j) => (j === i ? !v : v)))}><b>{b ? 1 : 0}</b><small>{2 ** (spec.bits - 1 - i)}</small></button>)}
      </div>
      <div className="xp-stats"><span>Decimal <b>{value}</b></span><span>Hex <b>{value.toString(16).toUpperCase()}</b></span>{value >= 32 && value < 127 ? <span>Letter <b>{String.fromCharCode(value)}</b></span> : null}</div>
      {spec.target !== null ? <div className={`xp-res ${value === spec.target ? "ok" : ""}`} role="status">{value === spec.target ? `✓ ${spec.target}` : `Goal: make ${spec.target}`}</div> : null}
    </div>
  );
}
