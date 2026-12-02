// @ts-nocheck
//constants, colours, text measuring and wrapping, the layout builder, edges and node boxes (split out of diagram.js, the Study Hub port; code unchanged)
import ICONS_DATA from '../icons.js';
const W = 1000, H = 470;
const ICONS = Object.assign(Object.create(null), ICONS_DATA);   // MathBuzz: null prototype, so "constructor" is not an icon
const own = (o, k) => (o != null && typeof o === 'object' && Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined);
const ICON_NAMES = Object.keys(ICONS);
const KINDS = ['canvas', 'plot', 'heatmap', 'network', 'space3d', 'flow', 'table', 'compare', 'grid', 'timeline', 'bars', 'scatter', 'calc', 'tree', 'equation'];
const ID = /^[A-Za-z][A-Za-z0-9_.-]{0,23}$/;

/* ---------- colours: css (live page, follows theme presets) or fixed hex (frame renderer) ---------- */
const ROLES = ['ink', 'mute', 'line', 'line2', 'bg', 'bg2', 'panel', 'panel2', 'accent', 'blue', 'teal', 'acc', 'green', 'red', 'hl', 'c1', 'c2', 'c3', 'c4', 'c5'];
const LIGHT = { ink: '#1f1e1d', mute: '#64635e', line: '#e5e4df', line2: '#d3d0c6', bg: '#faf9f5', bg2: '#f5f3ee', panel: '#efede5', panel2: '#e7e4da', accent: '#c15f3c',
  blue: '#a3492a', teal: '#2c6b63', acc: '#3d6286', green: '#3d6e35', red: '#a8323e', hl: '#f6e8c8', c1: '#2c6b63', c2: '#a3492a', c3: '#8a4374', c4: '#5f568c', c5: '#80600f' };
const DARK = { ink: '#eceae3', mute: '#adaaa1', line: '#3a3835', line2: '#4a4743', bg: '#1f1e1d', bg2: '#252422', panel: '#2a2927', panel2: '#353330', accent: '#e08a66',
  blue: '#e39274', teal: '#74bfb3', acc: '#93b0d6', green: '#9cc98a', red: '#f08c8f', hl: '#3a3122', c1: '#74bfb3', c2: '#e39274', c3: '#d99cc4', c4: '#b4a9e0', c5: '#d9b061' };
const colour = (role, pal) => {
  if (!role || role === 'none') return 'none';
  if (!LIGHT[role]) role = 'ink';                    // roles only ever come from this file; anything else → ink
  if (pal === 'css') return 'var(--' + role + ')';
  return (pal === 'dark' ? DARK : LIGHT)[role];
};
const GROUPS = ['c1', 'c2', 'c3', 'c4', 'c5'];

/* ---------- text ---------- */
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const str = (v, n = 120) => (typeof v === 'string' || typeof v === 'number') ? String(v).replace(/\s+/g, ' ').trim().slice(0, n) : '';
const arr = v => (Array.isArray(v) ? v : []);
// average advance of Inter / Newsreader ≈ 0.5–0.56 em; wide glyphs count more. Deliberately generous (no overflow).
function tw0(s, size) {
  let n = 0;
  for (const ch of String(s)) n += /[MWmw@%]/.test(ch) ? 0.86 : /[A-Z0-9#&=+−×÷→←↑↓≈≤≥Σ∑]/.test(ch) ? 0.64 : /[iljtf.,:;'|!()\[\] ]/.test(ch) ? 0.3 : 0.53;
  return n * size;
}
/* "R_t+1", "x_(i)", "e^{-x}", "σ^2" → runs [{t, v: 0 | 'sub' | 'sup'}]; only after a letter, digit or bracket */
function runs(s) {
  s = String(s);
  const out = []; let cur = '', i = 0;
  const push = (t, v) => { if (!t) return; const last = out[out.length - 1]; if (last && last.v === v) last.t += t; else out.push({ t, v }); };
  while (i < s.length) {
    const ch = s[i];
    if ((ch === '_' || ch === '^') && i > 0 && /[A-Za-z0-9α-ωΑ-Ω)\]}'′*]/.test(s[i - 1]) && i + 1 < s.length) {
      const v = ch === '_' ? 'sub' : 'sup';
      let j = i + 1, grp = '';
      if (s[j] === '{' || s[j] === '(') { const close = s[j] === '{' ? '}' : ')'; let d = 0, k = j; for (; k < s.length; k++) { if (s[k] === s[j]) d++; else if (s[k] === close && --d === 0) break; } grp = s.slice(j + 1, k); j = k + 1; }
      else { const m = /^[A-Za-z0-9α-ωΑ-Ω+\-−′'*,]+/.exec(s.slice(j)); if (!m) { cur += ch; i++; continue; } grp = m[0]; j += grp.length; }
      if (!grp) { cur += ch; i++; continue; }
      push(cur, 0); cur = ''; push(grp, v); i = j; continue;
    }
    cur += ch; i++;
  }
  push(cur, 0);
  return out;
}
const tw = (s, size) => runs(s).reduce((n, r) => n + tw0(r.t, r.v ? size * 0.7 : size), 0);
function wrap(s, maxw, size, maxLines = 3) {
  const words = String(s).split(/\s+/).filter(Boolean), lines = [];
  let cur = '';
  for (const w of words) {
    const t = cur ? cur + ' ' + w : w;
    if (tw(t, size) <= maxw || !cur) cur = t; else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  if (lines.length > maxLines) { const keep = lines.slice(0, maxLines); keep[maxLines - 1] = keep[maxLines - 1].replace(/\s*\S*$/, '') + '…'; return keep; }
  return lines;
}
/* fit: largest size ≤ size0 (≥ min) at which s wraps into ≤ maxLines lines of width ≤ maxw */
function fit(s, maxw, size0, min = 15, maxLines = 2) {
  for (let size = size0; size >= min; size -= 1) {
    const lines = wrap(s, maxw, size, 99);
    if (lines.length <= maxLines && lines.every(l => tw(l, size) <= maxw)) return { size, lines };
  }
  return { size: min, lines: wrap(s, maxw, min, maxLines), cut: true };
}
const fmt = (x, d = 3) => {
  if (!isFinite(x)) return '';
  const r = Math.round(x * 10 ** d) / 10 ** d;
  return String(r).replace(/^-/, '−');
};
const parseNum = v => {
  if (typeof v === 'number') return v;
  const s = String(v == null ? '' : v).replace(/[−–]/g, '-').replace(/,/g, '').trim();
  const fr = s.match(/^(-?\d+(?:\.\d+)?)\s*\/\s*(\d+(?:\.\d+)?)$/);
  if (fr) return Number(fr[2]) ? Number(fr[1]) / Number(fr[2]) : NaN;
  if (/^[+-]?\d*\.?\d+(e[+-]?\d+)?%$/i.test(s)) return Number(s.slice(0, -1)) / 100;
  return /^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s) ? Number(s) : NaN;
};

/* ---------- builder: items carry an owner id (for show/hl) and optional per-beat state ---------- */
function Builder() { this.items = []; this.geom = []; this.issues = []; this.derived = []; this.owners = {}; this.parent = {}; }
Builder.prototype.add = function (it) { this.items.push(it); return it; };
Builder.prototype.own = function (id, parent, after) { this.owners[id] = true; if (parent) this.parent[id] = parent; if (after) (this.after = this.after || {})[id] = after; };
Builder.prototype.rect = function (own, x, y, w, h, o = {}) { return this.add({ k: 'rect', own, x, y, w, h, rx: o.rx ?? 10, fill: o.fill || 'bg', stroke: o.stroke || 'line2', sw: o.sw ?? 1.6, role: o.role || 'box', hlFill: o.hlFill, hlStroke: o.hlStroke, dash: o.dash }); };
Builder.prototype.text = function (own, x, y, lines, o = {}) {
  lines = Array.isArray(lines) ? lines : [String(lines)];
  const size = o.size || 22, lh = o.lh || Math.round(size * 1.22), anchor = o.anchor || 'middle';
  const wmax = Math.max(0, ...lines.map(l => tw(l, size)));
  const x0 = anchor === 'middle' ? x - wmax / 2 : anchor === 'end' ? x - wmax : x;
  const y0 = y - (lines.length * lh) / 2 + size * 0.1;   // y = vertical centre of the block
  return this.add({ k: 'text', own, x, y, lines, size, lh, anchor, fill: o.fill || 'ink', weight: o.weight || 500, font: o.font || 'ui', role: o.role || 'label',
    box: { x: x0, y: y0, w: wmax, h: lines.length * lh }, hlFill: o.hlFill, txt: o.txt, noCheck: o.noCheck });
};
Builder.prototype.line = function (own, x1, y1, x2, y2, o = {}) { return this.add({ k: 'line', own, x1, y1, x2, y2, stroke: o.stroke || 'line2', sw: o.sw ?? 2, dash: o.dash, hlStroke: o.hlStroke }); };
Builder.prototype.path = function (own, d, o = {}) { return this.add({ k: 'path', own, d, fill: o.fill || 'none', stroke: o.stroke || 'edge', sw: o.sw ?? 2.4, hlStroke: o.hlStroke, hlFill: o.hlFill, dash: o.dash }); };
Builder.prototype.circle = function (own, cx, cy, r, o = {}) { return this.add({ k: 'circle', own, cx, cy, r, fill: o.fill || 'accent', stroke: o.stroke || 'none', sw: o.sw ?? 0, hlFill: o.hlFill, hlStroke: o.hlStroke, tf: o.tf, st: o.st, along: o.along, role: o.role }); };
/* an icon from icons.js (static Lucide data), centred at (cx, cy), size px; stroke = colour role */
Builder.prototype.icon = function (own, name, cx, cy, size, o = {}) {
  if (!ICONS[name]) { this.issue(`unknown icon "${str(name, 24)}"`); return null; }
  return this.add({ k: 'icon', own, name, x: cx - size / 2, y: cy - size / 2, size, stroke: o.stroke || 'ink', hlStroke: o.hlStroke || 'accent', fill: 'none', box: { x: cx - size / 2, y: cy - size / 2, w: size, h: size } });
};
Builder.prototype.issue = function (s) { if (this.issues.length < 30 && !this.issues.includes(s)) this.issues.push(s); };
Builder.prototype.num = function (x) { const s = typeof x === 'string' ? x : fmt(x); if (s && !this.derived.includes(s)) this.derived.push(s.replace(/^−/, '-')); return s; };

/* geometry helpers */
function borderPoint(b, tx, ty) {   // point on box b's border towards (tx, ty)
  const cx = b.x + b.w / 2, cy = b.y + b.h / 2, dx = tx - cx, dy = ty - cy;
  if (!dx && !dy) return [cx, cy];
  const sx = dx ? (b.w / 2) / Math.abs(dx) : Infinity, sy = dy ? (b.h / 2) / Math.abs(dy) : Infinity, s = Math.min(sx, sy);
  return [cx + dx * s, cy + dy * s];
}
const bez = (p0, p1, p2, p3, t) => { const u = 1 - t; return [u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0], u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]]; };
function arrowHead(B, own, tip, from, o = {}) {
  const ang = Math.atan2(tip[1] - from[1], tip[0] - from[0]), L = o.len || 15, Wd = o.wid || 7.5;
  const bx = tip[0] - L * Math.cos(ang), by = tip[1] - L * Math.sin(ang);
  const p = [[tip[0], tip[1]], [bx + Wd * Math.sin(ang), by - Wd * Math.cos(ang)], [bx - Wd * Math.sin(ang), by + Wd * Math.cos(ang)]];
  return B.path(own, 'M' + p.map(q => q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('L') + 'Z', { fill: o.fill || 'edge', stroke: 'none', sw: 0, hlFill: 'accent' });
}
/* an edge from box a to box b: straight, or curved by `bend` (px, + = to the left of travel). Returns geom index. */
function edge(B, own, a, b, o = {}) {
  const ca = [a.x + a.w / 2, a.y + a.h / 2], cb = [b.x + b.w / 2, b.y + b.h / 2];
  const bend = o.bend || 0;
  let p0, p3, p1, p2;
  if (o.ports === 'tb') {
    const down = cb[1] > ca[1];
    p0 = [ca[0], down ? a.y + a.h + 3 : a.y - 3]; p3 = [cb[0], down ? b.y - 4 : b.y + b.h + 4];
    const my = (p0[1] + p3[1]) / 2;
    p1 = [p0[0], my]; p2 = [p3[0], my];
  } else if (!bend) {
    p0 = borderPoint(a, cb[0], cb[1]); p3 = borderPoint(b, ca[0], ca[1]);
    const gap = 4, d = Math.hypot(p3[0] - p0[0], p3[1] - p0[1]) || 1;
    p0 = [p0[0] + (p3[0] - p0[0]) * gap / d, p0[1] + (p3[1] - p0[1]) * gap / d]; p3 = [p3[0] - (p3[0] - p0[0]) * gap / d, p3[1] - (p3[1] - p0[1]) * gap / d];
    p1 = [p0[0] + (p3[0] - p0[0]) / 3, p0[1] + (p3[1] - p0[1]) / 3]; p2 = [p0[0] + 2 * (p3[0] - p0[0]) / 3, p0[1] + 2 * (p3[1] - p0[1]) / 3];
  } else {
    const dx = cb[0] - ca[0], dy = cb[1] - ca[1], d = Math.hypot(dx, dy) || 1, nx = -dy / d, ny = dx / d;
    const m1 = [ca[0] + dx * 0.25 + nx * bend * 1.33, ca[1] + dy * 0.25 + ny * bend * 1.33], m2 = [ca[0] + dx * 0.75 + nx * bend * 1.33, ca[1] + dy * 0.75 + ny * bend * 1.33];
    p0 = borderPoint(a, m1[0], m1[1]); p3 = borderPoint(b, m2[0], m2[1]);
    p1 = [p0[0] + nx * bend * 0.9 + dx * 0.12, p0[1] + ny * bend * 0.9 + dy * 0.12]; p2 = [p3[0] + nx * bend * 0.9 - dx * 0.12, p3[1] + ny * bend * 0.9 - dy * 0.12];
  }
  const g = { p0, p1, p2, p3 };
  const gi = B.geom.push(g) - 1;
  const tipFrom = bez(p0, p1, p2, p3, 0.93);
  // stop the line just short of the tip so the arrowhead stays sharp
  const end = bez(p0, p1, p2, p3, 0.965);
  B.path(own, `M${p0[0].toFixed(1)} ${p0[1].toFixed(1)}C${p1[0].toFixed(1)} ${p1[1].toFixed(1)} ${p2[0].toFixed(1)} ${p2[1].toFixed(1)} ${end[0].toFixed(1)} ${end[1].toFixed(1)}`,
    { stroke: o.stroke || 'edge', sw: 2.6, hlStroke: 'accent', dash: o.dash });
  arrowHead(B, own, p3, tipFrom, { fill: o.stroke || 'edge' });
  if (o.label) {
    const mid = bez(p0, p1, p2, p3, o.ports === 'tb' ? 0.55 : 0.5), dx = p3[0] - p0[0], dy = p3[1] - p0[1], d = Math.hypot(dx, dy) || 1;
    let nx = -dy / d, ny = dx / d;
    if (o.ports === 'tb') { nx = 1; ny = 0; } else if (bend) { const s = Math.sign(bend) * (o.labelIn ? -1 : 1); nx *= s; ny *= s; } else if (ny > 0 || (Math.abs(ny) < 1e-6 && nx < 0)) { nx = -nx; ny = -ny; }   // straight: label above / left
    const f = fit(o.label, o.labelW || 200, 19, 14, 2), wl = Math.max(...f.lines.map(l => tw(l, f.size))), hl = f.lines.length * f.size * 1.22;
    const off = Math.abs(nx) * (wl / 2 + 12) + Math.abs(ny) * (hl / 2 + 10);
    let lx = mid[0] + nx * off, ly = mid[1] + ny * off;
    lx = Math.max(wl / 2 + 6, Math.min(W - wl / 2 - 6, lx)); ly = Math.max(hl / 2 + 4, Math.min(H - hl / 2 - 4, ly));
    B.rect(own, lx - wl / 2 - 6, ly - hl / 2 - 3, wl + 12, hl + 6, { fill: 'bg', stroke: 'none', sw: 0, rx: 6, role: 'labelbg' });
    B.text(own, lx, ly, f.lines, { size: f.size, fill: 'mute', weight: 600, hlFill: 'accent' });
  }
  return gi;
}
function nodeBox(B, id, label, sub, cx, cy, maxw, o = {}) {
  const ic = o.icon && ICONS[o.icon] ? o.icon : null, iw = ic ? 40 : 0;
  if (ic) maxw = Math.max(120, maxw - iw);
  const f = fit(label, maxw - 28, o.size || 25, 16, 2);
  const fs = sub ? fit(sub, maxw - 24, 18, 14, 2) : null;
  const w = Math.max(o.minW || 130, Math.max(...f.lines.map(l => tw(l, f.size)), fs ? Math.max(...fs.lines.map(l => tw(l, fs.size))) : 0) + 40) + iw;
  const lh = f.size * 1.22, sh = fs ? fs.lines.length * fs.size * 1.25 + 6 : 0;
  const h = Math.max(o.minH || 64, f.lines.length * lh + sh + 30);
  const b = { x: cx - w / 2, y: cy - h / 2, w, h };
  B.rect(id, b.x, b.y, w, h, { fill: o.fill || 'bg', stroke: o.stroke || 'ink', sw: 2, rx: 12, hlFill: 'hl', hlStroke: 'accent' });
  const tx = cx + iw / 2;
  if (ic) B.icon(id, ic, b.x + 14 + 16, cy, 32, { stroke: 'accent' });
  B.text(id, tx, b.y + 15 + (f.lines.length * lh) / 2, f.lines, { size: f.size, weight: 650, fill: 'ink' });
  if (fs) B.text(id, tx, b.y + 15 + f.lines.length * lh + 4 + (fs.lines.length * fs.size * 1.25) / 2, fs.lines, { size: fs.size, fill: 'mute', weight: 500, lh: Math.round(fs.size * 1.25) });
  if (f.cut) B.issue(`node "${id}": label too long to fit (shorten it)`);
  return b;
}

/* ---------- kinds ---------- */
const K = {};

export { W, H, ICONS, own, ICON_NAMES, KINDS, ID, ROLES, LIGHT, DARK, colour, GROUPS, esc, str, arr, tw0, runs, tw, wrap, fit, fmt, parseNum, Builder, borderPoint, bez, arrowHead, edge, nodeBox, K };
