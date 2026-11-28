/* SceneView: draws one diagram spec at a beat. Ported from the Study Hub's live player
   (site/assets/js/video/player.js: T.diagram, space3d, build3), as a React component for Learn Anything.
   - 2-D kinds: diagram.js svg() in live mode (every item tagged data-i), imported through the kit's allow-list
     sanitiser (sanitize.ts), then updated per beat with frame(): items appear, highlight, glide (CSS transitions),
     tokens travel along arrows. Palette 'css' uses var(--ink) etc., so it follows hub.css presets and dark mode.
   - Formulas: KaTeX (trust: false, maxSize) placed into the <foreignObject> boxes that svg() reserves, scaled to fit.
   - space3d: three.js (vendored, MIT) is imported lazily only when such a scene is shown; until then, or without
     WebGL, the SVG projection from diagram.js is drawn.
   prefers-reduced-motion: no glides, no travelling tokens, no turning camera (the end state of each beat is shown). */
import { useEffect, useMemo, useRef, useState } from "react";
import DOMPurify from "dompurify";
import katex from "katex";
import * as D from "./diagram.js";
import { enrichSpec, loadArt, specHasArt, type ArtLib } from "./art.js";
import { importSvg } from "./sanitize";
import { fitSceneText } from "./fitText";
import type { Compiled, CompiledItem, DiagramSpec } from "./types";
import "./kit.css";

export interface SceneViewProps {
  spec: DiagramSpec;
  beat?: number;          // 0-based beat to show (clamped)
  t?: number;             // seconds into the beat; omitted → animate from 0 when `animate`, else the beat's end state
  title?: string;         // drawn above the picture
  animate?: boolean;      // default true (ignored under prefers-reduced-motion)
  label?: string;         // accessible name (defaults to the title)
  className?: string;
}

const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
let uid = 0;
let ART: ArtLib | null = null;

function texHtml(tex: string): string {
  try {
    return DOMPurify.sanitize(katex.renderToString(String(tex).slice(0, 200), { displayMode: false, throwOnError: false, trust: false, strict: "ignore", maxExpand: 300, maxSize: 6, output: "html" }));
  } catch { return ""; }
}

type Item = CompiledItem & { k: string; fill?: string; stroke?: string; hlFill?: string; hlStroke?: string; along?: unknown; key?: string };
const col = (role?: string) => (role && role !== "none" ? "var(--" + (role === "edge" ? "mute" : role) + ")" : "none");

/* fill every KaTeX placeholder and scale the formula to fit its box */
function fillTex(svgEl: SVGSVGElement, c: Compiled) {
  svgEl.querySelectorAll("foreignObject[data-tex]").forEach((fo) => {
    const it = c.items[Number(fo.getAttribute("data-tex"))] as Item | undefined;
    if (!it || typeof it.key !== "string") return;
    const box = document.createElementNS("http://www.w3.org/1999/xhtml", "div");
    box.className = "dg-tex";
    const inner = document.createElementNS("http://www.w3.org/1999/xhtml", "span");
    inner.className = "dg-tex-in";
    inner.innerHTML = texHtml(it.key);           // KaTeX output (it escapes all text), sanitised again by DOMPurify
    box.appendChild(inner);
    fo.appendChild(box);
  });
  fitTex(svgEl);
}
function fitTex(svgEl: SVGSVGElement) {
  svgEl.querySelectorAll<HTMLElement>(".dg-tex-in").forEach((inner) => {
    const fo = inner.closest("foreignObject"); if (!fo) return;
    inner.style.transform = "";
    const fb = fo.getBoundingClientRect(), ib = inner.getBoundingClientRect();
    if (!fb.width || !ib.width || !ib.height) return;
    const s = Math.min(fb.width / ib.width, fb.height / ib.height, 1.3);
    inner.style.transform = `scale(${s.toFixed(3)})`;
  });
}

/* the end state of an item at beat k, t seconds in (player.js T.diagram update) */
function applyFrame(c: Compiled, els: (Element | undefined)[], last: string[], k: number, t: number, still: boolean) {
  c.items.forEach((it0, i) => {
    const it = it0 as Item, e = els[i] as (SVGElement & ElementCSSInlineStyle) | undefined; if (!e) return;
    const st = D.frame(c, it, k, still ? 9 : t);
    const sig = (st.on ? 1 : 0) + "|" + (st.hl ? 1 : 0) + "|" + (st.fill || "") + "|" + (st.stroke || "") + "|" + (st.text ?? "") + "|" + (st.tx !== undefined ? Math.round(st.tx * 10) + "," + Math.round((st.ty ?? 0) * 10) : "") + "|" + (st.ox !== undefined ? st.ox + "," + st.oy : "");
    if (last[i] === sig) return;
    last[i] = sig;
    e.classList.toggle("dg-off", !st.on);
    if (it.k === "art") { /* pictures keep their own colours */ }
    else if (it.k === "tex") e.style.color = col(st.hl && it.hlFill ? it.hlFill : it.fill);
    else if (it.k === "icon") e.style.stroke = col(st.hl && it.hlStroke ? it.hlStroke : it.stroke);
    else if (it.k === "line") { e.style.stroke = col((st.stroke as string) || (st.hl && it.hlStroke ? it.hlStroke : it.stroke)); e.style.strokeWidth = st.sw ? String(st.sw) : ""; }
    else if (it.k !== "text") { e.style.fill = col((st.fill as string) || (st.hl && it.hlFill ? it.hlFill : it.fill)); e.style.stroke = col(st.hl && it.hlStroke ? it.hlStroke : it.stroke); }
    else e.style.fill = col(st.hl && it.hlFill ? it.hlFill : it.fill);
    if (st.text !== undefined && it.k === "text") { const ts = e.querySelectorAll("tspan"); if (ts[0]) { ts[0].textContent = String(st.text); for (let j = 1; j < ts.length; j++) ts[j].textContent = ""; } }
    if (st.tx !== undefined) { e.style.transform = `translate(${st.tx.toFixed(1)}px,${(st.ty ?? 0).toFixed(1)}px)`; e.classList.toggle("dg-glide", !it.along && !still); }
    else if (st.ox !== undefined) { e.style.transform = `translate(${st.ox.toFixed(1)}px,${(st.oy ?? 0).toFixed(1)}px)`; e.classList.toggle("dg-glide", !still); }
  });
}

/* ---------- space3d with three.js (player.js build3) ---------- */
type Three = typeof import("./vendor/three/three.min.mjs");
let THREE_P: Promise<Three | null> | null = null;
const loadThree = () => THREE_P || (THREE_P = import("./vendor/three/three.min.mjs").catch(() => null));
const GL: { renderer: { dispose(): void; forceContextLoss(): void } }[] = [];
function cssColor(probe: HTMLElement, role: string) { probe.style.color = "var(--" + role + ")"; return getComputedStyle(probe).color || "#888"; }
interface Scene3d { axes: { x: string; y: string; z: string }; points: { p: number[]; g?: unknown }[]; vectors: { id: string; a: number[]; b: number[]; tone: string; label?: string }[];
  surface?: { grid: number[][][] } | null; plane?: { n: number[]; d: number; mid: number[]; span: number } | null }
/* eslint-disable @typescript-eslint/no-explicit-any */
function build3(T3: any, c: Compiled, holder: HTMLElement, still: boolean) {
  const sc = c.scene3d as Scene3d, probe = document.createElement("span"); probe.hidden = true; holder.appendChild(probe);
  const C = (r: string) => new T3.Color(cssColor(probe, r));
  while (GL.length >= 3) { const g = GL.shift(); try { g?.renderer.dispose(); g?.renderer.forceContextLoss(); } catch { /* gone */ } }
  const renderer = new T3.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  GL.push({ renderer });
  const canvas = renderer.domElement as HTMLCanvasElement; canvas.className = "dg3"; canvas.setAttribute("aria-hidden", "true"); holder.appendChild(canvas);
  const scene = new T3.Scene(), camera = new T3.PerspectiveCamera(40, 1000 / 470, 0.1, 100);
  scene.add(new T3.AmbientLight(0xffffff, 1.35)); const sun = new T3.DirectionalLight(0xffffff, 1.7); sun.position.set(3, 6, 4); scene.add(sun);
  const V = (p: number[]) => new T3.Vector3(p[0], p[2], -p[1]);
  const objs: Record<string, any[]> = {};
  const add = (id: string, o: any) => { scene.add(o); (objs[id] = objs[id] || []).push(o); return o; };
  const ax: [number[], number[], string][] = [[[-1, 0, 0], [1.25, 0, 0], sc.axes.x], [[0, -1, 0], [0, 1.25, 0], sc.axes.y], [[0, 0, -1], [0, 0, 1.25], sc.axes.z]];
  const lg = new T3.BufferGeometry(); lg.setAttribute("position", new T3.Float32BufferAttribute(ax.flatMap(([a, b]) => [...V(a).toArray(), ...V(b).toArray()]), 3));
  scene.add(new T3.LineSegments(lg, new T3.LineBasicMaterial({ color: C("line2") })));
  const label = (text: string, pos: any, colr: string) => {
    const cv = document.createElement("canvas"); cv.width = 256; cv.height = 64; const g = cv.getContext("2d");
    if (g) { g.font = "600 34px Inter, system-ui, sans-serif"; g.fillStyle = colr; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(String(text).slice(0, 24), 128, 32); }
    const sp = new T3.Sprite(new T3.SpriteMaterial({ map: new T3.CanvasTexture(cv), transparent: true, depthTest: false })); sp.scale.set(0.8, 0.2, 1); sp.position.copy(pos); return sp;
  };
  for (const [, b, t] of ax) scene.add(label(t, V(b).multiplyScalar(1.12), cssColor(probe, "mute")));
  const groups: Record<string, number[][]> = {};
  sc.points.forEach((p) => { const g = p.g != null ? Math.abs(parseInt(String(p.g), 10) || 0) % 5 : -1; (groups[g] = groups[g] || []).push(p.p); });
  for (const g of Object.keys(groups)) {
    const list = groups[g], m = new T3.InstancedMesh(new T3.SphereGeometry(0.045, 16, 12), new T3.MeshStandardMaterial({ color: C(+g < 0 ? "ink" : ["c1", "c2", "c3", "c4", "c5"][+g]), roughness: 0.5 }), list.length);
    const M = new T3.Matrix4(); list.forEach((p, i) => { M.makeTranslation(...V(p).toArray()); m.setMatrixAt(i, M); });
    add("points", m);
  }
  sc.vectors.forEach((v) => {
    const a = V(v.a), b = V(v.b), dir = b.clone().sub(a), len = dir.length() || 1e-6;
    const arr3 = new T3.ArrowHelper(dir.normalize(), a, len, C(v.tone), Math.min(0.25, len * 0.25), Math.min(0.12, len * 0.12));
    add(v.id, arr3); arr3.userData.base = C(v.tone);
    if (v.label) add(v.id, label(v.label, b.clone().multiplyScalar(1.1), cssColor(probe, v.tone)));
  });
  if (sc.surface) {
    const g = sc.surface.grid, n = g.length, m = g[0].length, pos: number[] = [], colr: number[] = [], idx: number[] = [];
    const zs = g.flat().map((p) => p[2]), z0 = Math.min(...zs), z1 = Math.max(...zs), lo = C("teal"), mid = C("c5"), hi = C("accent");
    g.forEach((row) => row.forEach((p) => { pos.push(...V(p).toArray()); const t = (p[2] - z0) / ((z1 - z0) || 1); const cc = t < 0.5 ? lo.clone().lerp(mid, t * 2) : mid.clone().lerp(hi, (t - 0.5) * 2); colr.push(cc.r, cc.g, cc.b); }));
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < m - 1; j++) { const a = i * m + j, b = (i + 1) * m + j; idx.push(a, b, a + 1, b, b + 1, a + 1); }
    const geo = new T3.BufferGeometry(); geo.setAttribute("position", new T3.Float32BufferAttribute(pos, 3)); geo.setAttribute("color", new T3.Float32BufferAttribute(colr, 3)); geo.setIndex(idx); geo.computeVertexNormals();
    add("surface", new T3.Mesh(geo, new T3.MeshStandardMaterial({ vertexColors: true, side: T3.DoubleSide, roughness: 0.65, metalness: 0.05, transparent: true, opacity: 0.92 })));
  }
  if (sc.plane) {
    const [a, b, cc] = sc.plane.n, d = sc.plane.d, mm = sc.plane.mid, sp = sc.plane.span;
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, w]) => { const X = mm[0] + u * sp / 2, Y = mm[1] + w * sp / 2, Z = cc ? (d - a * X - b * Y) / cc : mm[2]; return V([((X - mm[0]) / sp) * 2, ((Y - mm[1]) / sp) * 2, ((Z - mm[2]) / sp) * 2]); });
    const geo = new T3.BufferGeometry(); geo.setAttribute("position", new T3.Float32BufferAttribute(corners.flatMap((p: any) => p.toArray()), 3)); geo.setIndex([0, 1, 2, 0, 2, 3]); geo.computeVertexNormals();
    add("plane", new T3.Mesh(geo, new T3.MeshStandardMaterial({ color: C("acc"), transparent: true, opacity: 0.28, side: T3.DoubleSide })));
  }
  let az: number | null = null, elv: number | null = null;
  const resize = () => { const w = holder.clientWidth || 640, h = holder.clientHeight || 300; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); };
  resize();
  const accent = C("accent");
  return {
    frame(k: number, t: number, snap = false) {
      if (canvas.width !== Math.round((holder.clientWidth || 640) * renderer.getPixelRatio())) resize();
      for (const id of Object.keys(objs)) { const on = (c.appear?.[id] ?? 0) <= k, hl = (c.hlAt?.[id] || []).includes(k); for (const o of objs[id]) { o.visible = on; if (o.setColor && o.userData.base) o.setColor(hl ? accent : o.userData.base); } }
      const [ta, te] = D.view3d(c, k, still ? 0 : t);
      az = az === null || still || snap ? ta : az + (ta - az) * 0.08; elv = elv === null || still || snap ? te : elv + (te - elv) * 0.08;
      const A = az * Math.PI / 180, E = elv * Math.PI / 180, R = 4.4;
      camera.position.set(R * Math.cos(E) * Math.sin(-A), R * Math.sin(E), R * Math.cos(E) * Math.cos(A));
      camera.lookAt(0, 0, 0);
      renderer.render(scene, camera);
    },
    dispose() { try { renderer.dispose(); renderer.forceContextLoss(); } catch { /* gone */ } const i = GL.findIndex((g) => g.renderer === renderer); if (i >= 0) GL.splice(i, 1); },
  };
}
/* eslint-enable @typescript-eslint/no-explicit-any */

function isDark(el: HTMLElement): boolean {
  const m = /rgba?\(([^)]+)\)/.exec(getComputedStyle(el).getPropertyValue("color") || "");
  if (!m) return false;
  const [r, g, b] = m[1].split(/[ ,/]+/).map(Number);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 140;   // light text → dark background
}

export function SceneView({ spec, beat = 0, t, title, animate = true, label, className }: SceneViewProps) {
  const host = useRef<HTMLDivElement>(null);
  const key = useMemo(() => JSON.stringify(spec ?? null), [spec]);
  const [c, setC] = useState<Compiled | null>(null);
  const [failed, setFailed] = useState(false);
  const live = useRef<{ els: (Element | undefined)[]; last: string[]; three?: ReturnType<typeof build3> | null; flat?: HTMLElement | null } | null>(null);

  // 1. prepare (pictures + formula boxes) and lay out
  useEffect(() => {
    let gone = false;
    const s = JSON.parse(key) as DiagramSpec | null;
    if (!s || typeof s !== "object") { setFailed(true); return; }
    const go = (lib: ArtLib | null) => {
      if (gone) return;
      try { const sp = JSON.parse(key) as DiagramSpec; enrichSpec(sp, lib); setC(D.compile(sp)); setFailed(false); } catch { setFailed(true); }
    };
    if (specHasArt(s) && !ART) loadArt().then((lib) => { ART = lib; go(lib); }); else go(ART);
    return () => { gone = true; };
  }, [key]);

  const k = c ? Math.max(0, Math.min(c.beats - 1, beat | 0)) : 0;

  // 2. mount the drawing
  useEffect(() => {
    const h = host.current;
    if (!h || !c) return;
    h.textContent = "";
    const state: NonNullable<typeof live.current> = { els: [], last: [] };
    live.current = state;
    const still = reduced();
    if (c.kind === "space3d" && c.scene3d) {
      const holder = document.createElement("div"); holder.className = "dg3-holder";
      const flat = document.createElement("div"); flat.className = "dg3-flat"; holder.appendChild(flat); h.appendChild(holder);
      state.flat = flat;
      let alive = true;
      loadThree().then((T3) => {
        if (!alive || !T3 || !holder.isConnected) return;
        try { state.three = build3(T3, c, holder, still); flat.hidden = true; state.three.frame(k, 0, true); } catch { holder.classList.add("no3d"); }
      });
      return () => { alive = false; state.three?.dispose(); };
    }
    const markup = D.svg(c, { beat: null, palette: "css", title, label: label || title || "Diagram", idPrefix: "sv" + (++uid) + "-" });
    const svgEl = importSvg(markup);
    if (!svgEl) { setFailed(true); return; }
    svgEl.removeAttribute("width"); svgEl.removeAttribute("height");
    svgEl.setAttribute("class", "dg-svg"); svgEl.setAttribute("preserveAspectRatio", "xMidYMid meet");
    h.appendChild(svgEl);
    svgEl.querySelectorAll("[data-i]").forEach((e) => { state.els[Number(e.getAttribute("data-i"))] = e; });
    fillTex(svgEl, c);
    //measure every text with the real font and fit it into its card, badge or circle (fitText.ts)
    fitSceneText(c, state.els);
    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(() => fitTex(svgEl)) : null;
    ro?.observe(h);
    document.fonts?.ready.then(() => {
      fitTex(svgEl);
      fitSceneText(c, state.els);
    }).catch(() => undefined);
    return () => { ro?.disconnect(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [c, title, label]);

  // 3. show beat k (animated from t = 0 unless reduced motion, an explicit t, or animate = false)
  useEffect(() => {
    const st = live.current, h = host.current;
    if (!st || !c || !h) return;
    const still = reduced() || !animate;
    const draw = (tt: number) => {
      if (c.kind === "space3d" && c.scene3d) {
        if (st.three) { st.three.frame(k, tt); return; }
        if (st.flat) {
          const m = importSvg(D.svg(c, { beat: k, t: tt, palette: isDark(h) ? "dark" : "light" }));
          if (m) { m.removeAttribute("width"); m.removeAttribute("height"); m.removeAttribute("style"); m.setAttribute("class", "dg-svg"); m.querySelector("rect")?.setAttribute("fill", "transparent"); st.flat.textContent = ""; st.flat.appendChild(m); }
        }
        return;
      }
      applyFrame(c, st.els, st.last, k, tt, still);
    };
    if (t !== undefined || still || typeof requestAnimationFrame !== "function") { draw(t ?? 9); return; }
    let raf = 0; const t0 = performance.now(); const dur = c.kind === "space3d" ? 8 : 1.8;
    const tick = (now: number) => { const tt = (now - t0) / 1000; draw(Math.min(tt, dur)); if (tt < dur) raf = requestAnimationFrame(tick); };
    draw(0);
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [c, k, t, animate]);

  if (failed) return <div className={"scene-view scene-failed " + (className ?? "")} role="img" aria-label={label || title || "Diagram"}><p className="muted">This picture could not be drawn.</p></div>;
  // until the scene is laid out (the picture library is a lazy chunk), a small placeholder instead of a blank frame;
  // React removes it before the drawing is mounted into the same element
  return <div className={"scene-view " + (className ?? "")} ref={host} data-kind={c?.kind ?? ""} data-beat={k}>
    {c ? null : <p className="scene-drawing" role="status">Drawing…</p>}
  </div>;
}
