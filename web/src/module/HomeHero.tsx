// The home page's maths hero: a live plot that draws a curve, traces its tip, then morphs into the next one.
// Canvas only, theme colours read from the design tokens, paused when hidden, a still frame under reduced motion.
import { useEffect, useRef, useState } from "react";

type Curve = { label: string; f: (x: number, t: number) => number };

// x runs over [-2π, 2π]; every curve stays inside y ∈ [-1.6, 1.6]
const CURVES: Curve[] = [
  { label: "y = sin x", f: (x) => Math.sin(x) },
  { label: "y = e^(−x²/8) · cos 3x", f: (x) => Math.exp(-(x * x) / 8) * Math.cos(3 * x) * 1.3 },
  { label: "y = x³ / 40 − x / 2", f: (x) => (x * x * x) / 40 - x / 2 },
  { label: "square wave ≈ Σ sin((2k+1)x)/(2k+1)", f: (x) => [0, 1, 2, 3, 4].reduce((s, k) => s + Math.sin((2 * k + 1) * x) / (2 * k + 1), 0) * 1.2 },
  { label: "y = sin x · sin 5x", f: (x) => Math.sin(x) * Math.sin(5 * x) * 1.3 },
];

const DRAW_MS = 2200;   // the curve sweeps across
const HOLD_MS = 1800;   // it rests, the tip glows
const MORPH_MS = 1000;  // it morphs into the next curve
const CYCLE = DRAW_MS + HOLD_MS + MORPH_MS;

function token(el: HTMLElement, name: string): string {
  const probe = document.createElement("span");
  probe.style.color = `var(${name})`;
  probe.style.display = "none";
  el.appendChild(probe);
  const c = getComputedStyle(probe).color;
  probe.remove();
  return c;
}

const ease = (p: number) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);

export function HomeHero() {
  const box = useRef<HTMLDivElement>(null);
  const cvs = useRef<HTMLCanvasElement>(null);
  const [label, setLabel] = useState(CURVES[0].label);

  useEffect(() => {
    const host = box.current;
    const canvas = cvs.current;
    if (!host || !canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let colors = { line: "", grid: "", ink: "", mute: "", accent: "", second: "" };
    const readColors = () => {
      colors = { line: token(host, "--line"), grid: token(host, "--line2"), ink: token(host, "--ink"), mute: token(host, "--mute"), accent: token(host, "--accent"), second: token(host, "--teal") };
    };
    readColors();
    let w = 0, h = 0;
    const size = () => {
      const r = host.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      w = Math.max(1, r.width); h = Math.max(1, r.height);
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    size();

    const X = (x: number) => ((x + 2 * Math.PI) / (4 * Math.PI)) * w;
    const Y = (y: number) => h / 2 - (y / 1.9) * (h / 2);

    const frame = (raw: number) => {
      // a rAF timestamp can be a little earlier than the start time: never let the clock go negative
      const now = Math.max(0, raw);
      const cyc = Math.floor(now / CYCLE);
      const t = now % CYCLE;
      const cur = CURVES[cyc % CURVES.length];
      const nxt = CURVES[(cyc + 1) % CURVES.length];
      const drawP = still ? 1 : Math.min(1, t / DRAW_MS);
      const morphP = still ? 0 : t > DRAW_MS + HOLD_MS ? ease((t - DRAW_MS - HOLD_MS) / MORPH_MS) : 0;
      ctx.clearRect(0, 0, w, h);

      // grid and axes
      ctx.lineWidth = 1;
      ctx.strokeStyle = colors.line;
      ctx.beginPath();
      for (let k = -4; k <= 4; k++) { const gx = X((k * Math.PI) / 2); ctx.moveTo(gx, 0); ctx.lineTo(gx, h); }
      for (let k = -3; k <= 3; k++) { const gy = Y(k * 0.5); ctx.moveTo(0, gy); ctx.lineTo(w, gy); }
      ctx.stroke();
      ctx.strokeStyle = colors.grid;
      ctx.beginPath(); ctx.moveTo(0, Y(0)); ctx.lineTo(w, Y(0)); ctx.moveTo(X(0), 0); ctx.lineTo(X(0), h); ctx.stroke();

      // the ghost of the next curve, faint, while morphing
      const yAt = (x: number) => cur.f(x, now) * (1 - morphP) + nxt.f(x, now) * morphP;
      const steps = Math.max(80, Math.round(w / 2));
      const last = Math.round(steps * drawP);

      // soft fill under the drawn part
      ctx.beginPath();
      ctx.moveTo(X(-2 * Math.PI), Y(0));
      for (let i = 0; i <= last; i++) { const x = -2 * Math.PI + (4 * Math.PI * i) / steps; ctx.lineTo(X(x), Y(yAt(x))); }
      const endX = -2 * Math.PI + (4 * Math.PI * last) / steps;
      ctx.lineTo(X(endX), Y(0));
      ctx.closePath();
      ctx.globalAlpha = 0.08; ctx.fillStyle = colors.accent; ctx.fill(); ctx.globalAlpha = 1;

      // the curve
      ctx.beginPath();
      for (let i = 0; i <= last; i++) {
        const x = -2 * Math.PI + (4 * Math.PI * i) / steps;
        if (i === 0) ctx.moveTo(X(x), Y(yAt(x))); else ctx.lineTo(X(x), Y(yAt(x)));
      }
      ctx.lineWidth = 2.5; ctx.lineJoin = "round"; ctx.lineCap = "round"; ctx.strokeStyle = colors.accent; ctx.stroke();

      // the tracing tip with its tangent
      if (!still) {
        const tx = endX, ty = yAt(tx);
        const d = (yAt(tx + 0.01) - yAt(tx - 0.01)) / 0.02;
        const sx = (4 * Math.PI) / w, sy = 1.9 / (h / 2);
        const ang = Math.atan2(-d / sy, 1 / sx);
        ctx.save();
        ctx.translate(X(tx), Y(ty)); ctx.rotate(ang);
        ctx.strokeStyle = colors.second; ctx.lineWidth = 1.5; ctx.globalAlpha = drawP < 1 ? 0.9 : 0.5;
        ctx.beginPath(); ctx.moveTo(-34, 0); ctx.lineTo(34, 0); ctx.stroke();
        ctx.restore();
        const pulse = drawP < 1 ? 1 : 1 + 0.35 * Math.sin(now / 180);
        ctx.globalAlpha = 0.18; ctx.fillStyle = colors.accent;
        ctx.beginPath(); ctx.arc(X(tx), Y(ty), 11 * pulse, 0, Math.PI * 2); ctx.fill();
        ctx.globalAlpha = 1;
        ctx.beginPath(); ctx.arc(X(tx), Y(ty), 4.5, 0, Math.PI * 2); ctx.fill();
      }
      return cyc;
    };

    let raf = 0, lastCyc = -1, start = -1, paused = false;
    const loop = (ts: number) => {
      if (start < 0) start = ts;
      try {
        const c = frame(ts - start);
        if (c !== lastCyc) { lastCyc = c; setLabel(CURVES[c % CURVES.length].label); }
      } finally {
        if (!paused) raf = requestAnimationFrame(loop);
      }
    };
    if (still) frame(0); else raf = requestAnimationFrame(loop);

    const ro = new ResizeObserver(() => { size(); if (still) frame(0); });
    ro.observe(host);
    // stop when off screen or the tab is hidden, so the home page stays light
    const io = new IntersectionObserver(([e]) => {
      if (still) return;
      if (e.isIntersecting && paused) { paused = false; raf = requestAnimationFrame(loop); }
      else if (!e.isIntersecting && !paused) { paused = true; cancelAnimationFrame(raf); }
    });
    io.observe(host);
    // the Display panel can switch theme: re-read the colours
    const mo = new MutationObserver(() => { readColors(); if (still) frame(0); });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "style", "data-theme"] });
    mo.observe(document.body, { attributes: true, attributeFilter: ["class", "style", "data-theme"] });
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", readColors);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); mo.disconnect(); mq.removeEventListener("change", readColors); };
  }, []);

  return (
    <figure className="la-hero noread" aria-hidden="true">
      <div className="la-hero-plot" ref={box}><canvas ref={cvs} /></div>
      <figcaption className="la-hero-label" key={label}>{label}</figcaption>
    </figure>
  );
}
