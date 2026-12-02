// @ts-nocheck
//compile a spec into items, the state of an item at a beat, and the SVG markup (split out of diagram.js, the Study Hub port; code unchanged)
//the kinds register themselves on K when loaded, so compile always sees all of them
import './kinds-boxes.js';
import './kinds-grids.js';
import './kinds-maths.js';
import { Builder, GROUPS, H, ICONS, K, KINDS, W, arr, bez, colour, esc, fmt, own, runs, str } from './core.js';
/* ---------- compile: build, then resolve when each owner appears and is highlighted ---------- */
function compile(spec) {
  const B = new Builder();
  const s = spec && typeof spec === 'object' ? spec : {};
  const kind = KINDS.includes(s.kind) ? s.kind : null;
  const beats = arr(s.beats).filter(b => b && typeof b === 'object').slice(0, 8);
  s.beats = beats;
  B.artLib = s._art && typeof s._art === 'object' ? s._art : {};
  B.texLib = s._tex && typeof s._tex === 'object' ? s._tex : {};
  B.texBad = Array.isArray(s._texBad) ? s._texBad.map(String) : [];
  if (!kind) B.issue(`unknown kind "${str(s.kind, 20)}" (use one of ${KINDS.join(', ')})`);
  else { try { K[kind](s, B); } catch (e) { B.issue('could not draw: ' + String(e && e.message || e).slice(0, 80)); } }
  if (!beats.length) B.issue('no beats');
  const nb = Math.max(1, beats.length);
  // appear beat of every owner id
  const listed = {};
  beats.forEach((b, k) => { for (const id of arr(b.show)) if (typeof id === 'string' && listed[id] === undefined) listed[id] = k; });
  const known = id => B.owners[id] || /^\d-\d$/.test(id);
  beats.forEach((b, k) => {
    for (const id of arr(b.show).concat(arr(b.hl))) if (typeof id === 'string' && !known(id)) B.issue(`beat ${k + 1}: "${str(id, 30)}" is not an id in this diagram`);
  });
  const appear = {};
  const app = id => {
    if (appear[id] !== undefined) return appear[id];
    appear[id] = 0;   // cycle guard
    let a = listed[id];
    if (a === undefined && B.parent[id]) { const p = listed[B.parent[id]]; if (p !== undefined) a = p; }
    if (a === undefined && B.groupOf && B.groupOf[id] && listed[B.groupOf[id]] !== undefined) a = listed[B.groupOf[id]];
    if (a === undefined && B.after && B.after[id]) a = Math.max(...B.after[id].map(app));
    if (a === undefined && B.startAt && B.startAt[id] !== undefined) a = B.startAt[id];
    if (a === undefined && B.pickAt && B.pickAt[id]) { const pk = beats.findIndex(b => b.pick === B.pickAt[id]); a = pk >= 0 ? pk : 0; }
    if (a === undefined) {   // a row / group with listed children appears with its first child
      const kids = Object.keys(listed).filter(x => B.parent[x] === id || (B.groupOf && B.groupOf[x] === id));
      a = kids.length ? Math.min(...kids.map(x => listed[x])) : 0;
    }
    appear[id] = a; return a;
  };
  const hlOf = id => { const out = []; beats.forEach((b, k) => { const h = arr(b.hl); if (h.includes(id) || (B.parent[id] && h.includes(B.parent[id])) || (B.groupOf && B.groupOf[id] && h.includes(B.groupOf[id])) || (id.endsWith(':v') && h.includes(id.slice(0, -2)))) out.push(k); }); return out; };
  for (const it of B.items) {
    const base = it.own.endsWith(':v') ? it.own.slice(0, -2) : it.own;
    it.b = it.own.startsWith('_') ? (it.own === '_token' || it.own === '_agent' ? 0 : it.own.startsWith('_trail') ? (B.startAt[it.own] || 0) : 0) : app(base);
    if (it.own.endsWith(':v')) { const first = (it.txt || []).findIndex(x => x); it.b = Math.max(it.b, first < 0 ? 0 : first); }
    it.hl = it.own.startsWith('_') ? [] : hlOf(base);
    if (it.totalOf) {   // running total: sum of the steps that are visible at each beat
      it.txt = Array.from({ length: nb }, (_, k) => { let last = -1; it.totalOf.steps.forEach((sid, i) => { if (app(sid) <= k) last = i; }); return last < 0 ? '0' : fmt(it.totalOf.totals[last], 4); });
      it.txt.forEach(t => B.num(t));
    }
  }
  // layout checks: text inside the frame; texts of different owners must not overlap
  const texts = B.items.filter(it => it.k === 'text' && !it.noCheck && it.lines.join('').trim());
  for (const t of texts) {
    const b = t.box;
    if (b.x < -2 || b.y < -2 || b.x + b.w > W + 2 || b.y + b.h > H + 2) B.issue(`text "${str(t.lines.join(' '), 30)}" runs off the frame`);
  }
  for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
    const a = texts[i], c = texts[j];
    if (a.own === c.own) continue;
    const A = a.box, C = c.box, ox = Math.min(A.x + A.w, C.x + C.w) - Math.max(A.x, C.x), oy = Math.min(A.y + A.h, C.y + C.h) - Math.max(A.y, C.y);
    if (ox > 4 && oy > 4) B.issue(`"${str(a.lines.join(' '), 24)}" overlaps "${str(c.lines.join(' '), 24)}"`);
  }
  const textChars = texts.reduce((n, t) => n + t.lines.join(' ').length, 0);
  if (textChars > 420) B.issue(`too much text on screen (${textChars} characters; keep it under 420: the picture should carry the idea)`);
  // beats: something must change in most beats
  let still = 0;
  for (let k = 1; k < beats.length; k++) {
    const b = beats[k];
    const changes = arr(b.show).length + arr(b.hl).length + (b.token ? 1 : 0) + (b.agent ? 1 : 0) + arr(b.hide).length + arr(b.move).length + arr(b.values).length + arr(b.arrows).length + (b.iter != null ? 1 : 0) + (b.pick ? 1 : 0);
    if (!changes) still++;
  }
  if (beats.length > 2 && still >= Math.ceil(beats.length / 2)) B.issue('most beats change nothing on screen: each beat should show or highlight what it talks about');
  // beat.hide: an element leaves the picture from that beat on (an old value replaced by a new one)
  const gone = {};
  beats.forEach((b, k) => { for (const id of arr(b.hide)) { if (typeof id !== 'string') continue; if (!known(id)) B.issue(`beat ${k + 1}: hide "${str(id, 30)}" is not an id in this diagram`); else if (gone[id] === undefined) gone[id] = k; } });
  for (const it of B.items) { const base = it.own.endsWith(':v') ? it.own.slice(0, -2) : it.own; const g = gone[base] ?? (B.parent[base] ? gone[B.parent[base]] : undefined); if (g !== undefined && g > it.b) it.g = g; }
  const appearOf = {}, hlAt = {};
  for (const id of Object.keys(B.owners)) { appearOf[id] = app(id); hlAt[id] = hlOf(id); }
  return { w: W, h: H, kind, items: B.items, beats: nb, geom: B.geom, issues: B.issues, derived: B.derived, title: str(s.title, 90),
    art: B.artLib, tex: B.texLib, scene3d: B.scene3d || null, views: B.views || null, appear: appearOf, hlAt };
}

/* state of one item at beat k, t seconds into the beat */
function frame(c, it, k, t = 9) {
  const on = k >= it.b && !(it.g !== undefined && k >= it.g);
  const hl = it.hl.includes(k);
  const st = { on, hl };
  if (it.tf) { const p = it.tf[Math.min(k, it.tf.length - 1)] || it.tf[0]; st.tx = p[0]; st.ty = p[1]; }
  if (it.st) Object.assign(st, it.st[Math.min(k, it.st.length - 1)] || {});
  if (it.txt) st.text = it.txt[Math.min(k, it.txt.length - 1)] || '';
  if (it.off) { const o = it.off[Math.min(k, it.off.length - 1)] || [0, 0]; st.ox = o[0]; st.oy = o[1]; }
  if (it.along) {
    const gi = it.along[k];
    if (gi === null || gi === undefined) st.on = false;
    else { const g = c.geom[gi], u = Math.min(1, Math.max(0, t / 1.6)), e = u < 0.5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2; const p = bez(g.p0, g.p1, g.p2, g.p3, e); st.tx = p[0]; st.ty = p[1]; st.on = true; }
  }
  return st;
}

/* SVG markup. palette 'css' (live page) uses var(--role) through style attributes; 'light'/'dark' fixed colours.
   beat null (live mount): every item is emitted with data-i so the player can update it per frame. */
const ICON_TAG = /^<(path|circle|rect|line|polyline|polygon|ellipse)\s/, ICON_ATTR = /^(d|cx|cy|r|rx|ry|x|y|width|height|x1|y1|x2|y2|points)$/;
const FONT = { ui: 'Inter, system-ui, sans-serif', math: '"STIX Two Text", Georgia, serif', head: 'Newsreader, Georgia, serif' };
const FONTCSS = { ui: 'var(--f-ui)', math: 'var(--f-math)', head: 'var(--f-head)' };
/* one line of text as tspans: sub/superscripts shifted and smaller; maths hyphens become minus signs */
function richLine(l, it, j) {
  if (it.font === 'math') l = String(l).replace(/(^|[\s(=+×*/^_{])-(?=[\d.a-zA-Zα-ω(])/g, '$1−');
  const rs = runs(l);
  let out = `<tspan x="${it.x.toFixed(1)}" dy="${j ? it.lh : 0}">`, shift = 0;
  if (rs.length === 1 && !rs[0].v) return out + esc(rs[0].t) + '</tspan>';
  out += '</tspan>';
  for (const r of rs) {
    const want = r.v === 'sub' ? it.size * 0.3 : r.v === 'sup' ? -it.size * 0.4 : 0;
    out += `<tspan dy="${(want - shift).toFixed(1)}"${r.v ? ` font-size="${(it.size * 0.7).toFixed(1)}"` : ''}>${esc(r.t)}</tspan>`;
    shift = want;
  }
  return out;
}
/* pictures and typeset maths: node trees [tag, attrs, children] from the forge's libraries, re-checked here against
   the same allow-list (tools/build_video_assets.py), ids prefixed per picture so gradients never collide */
const ART_TAG = /^(g|path|circle|ellipse|rect|line|polyline|polygon|defs|linearGradient|radialGradient|stop|clipPath|mask|filter|feGaussianBlur|feOffset|feBlend|feColorMatrix|feFlood|feComposite|use|svg)$/;
const ART_ATTR = /^(id|d|cx|cy|r|rx|ry|x|y|width|height|x1|y1|x2|y2|fx|fy|points|fill|stroke|stroke-width|stroke-linecap|stroke-linejoin|stroke-miterlimit|opacity|fill-opacity|stroke-opacity|fill-rule|clip-rule|transform|offset|stop-color|stop-opacity|gradientUnits|gradientTransform|spreadMethod|clip-path|mask|filter|href|filterUnits|color-interpolation-filters|in|in2|result|stdDeviation|dx|dy|mode|operator|k1|k2|k3|k4|values|type|flood-color|flood-opacity|maskUnits|maskContentUnits|clipPathUnits|viewBox)$/;
const ART_VAL = /^[\w\s.,#%()+\-:;/]*$/;
function artNodes(n, pre, depth) {
  if (!Array.isArray(n) || depth > 12) return '';
  let out = '';
  for (const x of n) {
    if (!Array.isArray(x) || !ART_TAG.test(String(x[0]))) continue;
    const tag = x[0], a = x[1] && typeof x[1] === 'object' ? x[1] : {};
    let at = '';
    for (const k of Object.keys(a)) {
      let v = String(a[k]);
      if (!ART_ATTR.test(k) || !ART_VAL.test(v) || v.length > 20000) continue;
      if (k === 'href') { if (!v.startsWith('#')) continue; v = '#' + pre + v.slice(1); }
      if (k === 'id') v = pre + v;
      if (/url\(/.test(v)) { if (/url\((?!#)/.test(v)) continue; v = v.replace(/url\(#([^)]*)\)/g, (m, id) => `url(#${pre}${id})`); }
      if (k === 'style' && !/^((mask-type|color-interpolation-filters)\s*:\s*[\w-]+;?\s*)+$/.test(v)) continue;
      at += ` ${k}="${esc(v)}"`;
    }
    out += `<${tag}${at}>${artNodes(x[2], pre, depth + 1)}</${tag}>`;
  }
  return out;
}

/* 3-D: orthographic projection of the space3d geometry for camera (az, el) degrees, depth-sorted. Used for frames
   (vision check, no-WebGL fallback); the live player uses three.js with the same geometry. */
function view3d(c, k, t) {
  const v = (c.views && c.views[Math.min(k, c.views.length - 1)]) || 'turn';
  const base = { front: [-35, 22], side: [55, 18], top: [-35, 75], turn: [-35, 24] }[v];
  return [base[0] + (v === 'turn' ? (t || 0) * 14 : 0), base[1]];
}
function project(az, el, S, cx, cy) {
  const a = az * Math.PI / 180, e = el * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a), ce = Math.cos(e), se = Math.sin(e);
  return p => { const x = p[0] * ca - p[1] * sa, y = p[0] * sa + p[1] * ca, z = p[2]; const sx = x, sy = -(z * ce - y * se), d = y * ce + z * se; return [cx + sx * S, cy + sy * S, d]; };
}
function svg3d(c, o, k, pal, col) {
  const sc = c.scene3d, [az, el] = view3d(c, k, o.t), pr = project(az, el, 150, c.w / 2, c.h / 2 + 10);
  const on = id => (o.beat === null || o.beat === undefined) || (c.appear[id] ?? 0) <= k;
  const hl = id => (c.hlAt[id] || []).includes(k);
  const out = [];
  const ax = [[[-1, 0, 0], [1.25, 0, 0], sc.axes.x], [[0, -1, 0], [0, 1.25, 0], sc.axes.y], [[0, 0, -1], [0, 0, 1.25], sc.axes.z]];
  for (const [a, b, lab] of ax) { const A = pr(a), Bp = pr(b); out.push([0, `<line x1="${A[0].toFixed(1)}" y1="${A[1].toFixed(1)}" x2="${Bp[0].toFixed(1)}" y2="${Bp[1].toFixed(1)}" stroke="${col('line2')}" stroke-width="2"/><text x="${Bp[0].toFixed(1)}" y="${(Bp[1] - 8).toFixed(1)}" font-size="18" font-weight="700" fill="${col('mute')}" font-family='Inter, sans-serif' text-anchor="middle">${esc(lab)}</text>`]); }
  if (sc.surface && on('surface')) {
    const g = sc.surface.grid, zs = g.flat().map(p => p[2]), z0 = Math.min(...zs), z1 = Math.max(...zs);
    for (let i = 0; i < g.length - 1; i++) for (let j = 0; j < g[i].length - 1; j++) {
      const q = [g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]], P = q.map(pr), zm = q.reduce((s2, p) => s2 + p[2], 0) / 4, tt = (zm - z0) / ((z1 - z0) || 1);
      out.push([P.reduce((s2, p) => s2 + p[2], 0) / 4, `<path d="M${P.map(p => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('L')}Z" fill="${col(tt > 0.66 ? 'accent' : tt > 0.33 ? 'c5' : 'teal')}" fill-opacity="${(0.35 + 0.4 * tt).toFixed(2)}" stroke="${col(hl('surface') ? 'accent' : 'bg')}" stroke-width="0.8"/>`]);
    }
  }
  if (sc.plane && on('plane')) {
    const [a, b, cc] = sc.plane.n, d = sc.plane.d, m = sc.plane.mid, sp = sc.plane.span;
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, w]) => { const X = m[0] + u * sp / 2, Y = m[1] + w * sp / 2; let Z = cc ? (d - a * X - b * Y) / cc : m[2]; return [((X - m[0]) / sp) * 2, ((Y - m[1]) / sp) * 2, ((Z - m[2]) / sp) * 2]; }).map(pr);
    out.push([corners.reduce((s2, p) => s2 + p[2], 0) / 4, `<path d="M${corners.map(p => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('L')}Z" fill="${col('acc')}" fill-opacity="0.18" stroke="${col(hl('plane') ? 'accent' : 'acc')}" stroke-width="2"/>`]);
  }
  if (on('points')) sc.points.forEach(pt => { const P = pr(pt.p); const g = pt.g != null ? GROUPS[Math.abs(parseInt(String(pt.g), 10) || 0) % 5] : 'ink'; out.push([P[2], `<circle cx="${P[0].toFixed(1)}" cy="${P[1].toFixed(1)}" r="${hl('points') ? 7.5 : 6}" fill="${col(g)}" stroke="${col('bg')}" stroke-width="1.5"/>`]); });
  sc.vectors.forEach(vc => {
    if (!on(vc.id)) return;
    const A = pr(vc.a), Bp = pr(vc.b), colr = col(hl(vc.id) ? 'accent' : vc.tone), ang = Math.atan2(Bp[1] - A[1], Bp[0] - A[0]);
    const hd = [[Bp[0], Bp[1]], [Bp[0] - 14 * Math.cos(ang) + 7 * Math.sin(ang), Bp[1] - 14 * Math.sin(ang) - 7 * Math.cos(ang)], [Bp[0] - 14 * Math.cos(ang) - 7 * Math.sin(ang), Bp[1] - 14 * Math.sin(ang) + 7 * Math.cos(ang)]];
    out.push([Math.max(A[2], Bp[2]) + 5, `<line x1="${A[0].toFixed(1)}" y1="${A[1].toFixed(1)}" x2="${Bp[0].toFixed(1)}" y2="${Bp[1].toFixed(1)}" stroke="${colr}" stroke-width="3.5" stroke-linecap="round"/><path d="M${hd.map(p => p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('L')}Z" fill="${colr}"/>` +
      (vc.label ? `<text x="${(Bp[0] + 10).toFixed(1)}" y="${(Bp[1] - 10).toFixed(1)}" font-size="19" font-weight="700" fill="${colr}" font-family='Inter, sans-serif'>${esc(vc.label)}</text>` : '')]);
  });
  out.sort((a, b) => a[0] - b[0]);
  const lab = [sc.surface && on('surface') && sc.surface.label, sc.plane && on('plane') && sc.plane.label].filter(Boolean);
  return out.map(x => x[1]).join('') + lab.map((t2, i) => `<text x="${c.w - 30}" y="${40 + i * 26}" font-size="18" font-weight="700" text-anchor="end" fill="${col('mute')}" font-family='Inter, sans-serif'>${esc(t2)}</text>`).join('');
}
function svg(c, o = {}) {
  const pal = o.palette || 'light', live = o.beat === null || o.beat === undefined;
  const k = live ? 0 : Math.max(0, Math.min(c.beats - 1, o.beat | 0));
  const col = r => colour(r === 'edge' ? 'mute' : r, pal);
  const titleH = o.title ? 70 : 0;
  const out = [`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 ${-titleH} ${c.w} ${c.h + titleH}" width="${o.width || c.w}" height="${Math.round((o.width || c.w) * (c.h + titleH) / c.w)}" role="img"${o.label ? ` aria-label="${esc(o.label)}"` : ''}${pal === 'css' ? '' : ` style="background:${col('bg')}"`}>`];
  if (pal !== 'css') out.push(`<rect x="0" y="${-titleH}" width="${c.w}" height="${c.h + titleH}" fill="${col('bg')}"/>`);
  if (o.title) out.push(`<text x="40" y="-24" font-family='${FONT.head}' font-size="34" font-weight="600" fill="${col('ink')}">${esc(o.title)}</text>`);
  if (c.kind === 'space3d' && c.scene3d) { out.push(svg3d(c, o, k, pal === 'css' ? 'light' : pal, r => colour(r === 'edge' ? 'mute' : r, pal === 'css' ? 'light' : pal)), '</svg>'); return out.join(''); }
  c.items.forEach((it, i) => {
    const s = frame(c, it, k, o.t);
    if (!live && !s.on) return;
    const fill = s.fill || (s.hl && it.hlFill ? it.hlFill : it.fill), stroke = s.stroke || (s.hl && it.hlStroke ? it.hlStroke : it.stroke), swd = s.sw || it.sw;
    const sty = [];
    const fam = pal === 'css' ? FONTCSS[it.font || 'ui'] : FONT[it.font || 'ui'];
    const attrs = live ? ` data-i="${i}"` : '';
    const tfm = s.tx !== undefined ? ` transform="translate(${s.tx.toFixed(1)} ${s.ty.toFixed(1)})"` : '';
    const otf = s.ox !== undefined && (s.ox || s.oy || live) ? ` transform="translate(${s.ox.toFixed(1)} ${s.oy.toFixed(1)})"` : '';
    const paint = (f, st, sw, dash) => {
      if (pal === 'css') sty.push(`fill:${col(f)}`, `stroke:${col(st)}`, `stroke-width:${sw}`);
      return pal === 'css' ? ` style="${sty.join(';')}"${dash ? ` stroke-dasharray="${dash}"` : ''}` : ` fill="${col(f)}" stroke="${col(st)}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ''}`;
    };
    const op = it.opacity !== undefined ? ` opacity="${(+it.opacity).toFixed(2)}"` : '';
    if (it.k === 'art') {
      const a = own(c.art, it.key);
      if (!a) return;
      const sc = it.size / Math.max(a.w || 32, a.h || 32), pre = (o.idPrefix || 'dg') + i + '-';
      out.push(`<g${attrs}${otf}><g transform="translate(${it.x.toFixed(1)} ${it.y.toFixed(1)}) scale(${sc.toFixed(4)})">${artNodes(a.n, pre, 0)}</g></g>`);
      return;
    }
    if (it.k === 'tex') {
      const r = own(c.tex, it.key);
      if (!r) return;
      const colr = col(s.hl && it.hlFill ? it.hlFill : it.fill), pre = (o.idPrefix || 'dg') + i + 't-';
      const cs = pal === 'css' ? ` style="color:${colr}"` : ` color="${colr}"`;
      if (r.katex) {   // MathBuzz: KaTeX is placed into this box by SceneView (data-tex = item index); nothing model-written here
        const a = it.area || it;
        out.push(`<g${attrs}${otf}${cs}><foreignObject data-tex="${i}" x="${a.x.toFixed(1)}" y="${a.y.toFixed(1)}" width="${a.w.toFixed(1)}" height="${a.h.toFixed(1)}"></foreignObject></g>`);
        return;
      }
      out.push(`<g${attrs}${otf}${cs}><svg x="${it.x.toFixed(1)}" y="${it.y.toFixed(1)}" width="${it.w.toFixed(1)}" height="${it.h.toFixed(1)}" viewBox="${r.vb.map(v => (+v).toFixed(2)).join(' ')}" overflow="visible">${artNodes(r.n, pre, 0)}</svg></g>`);
      return;
    }
    if (it.k === 'icon') {
      const sc = it.size / 24, strokeC = col(s.hl && it.hlStroke ? it.hlStroke : it.stroke);
      const inner = (ICONS[it.name] || []).map(([tag, a]) => '<' + tag + Object.keys(a).filter(k => ICON_ATTR.test(k)).map(k => ` ${k}="${esc(a[k])}"`).join('') + '/>').filter(x => ICON_TAG.test(x)).join('');
      const sty2 = pal === 'css' ? ` style="stroke:${strokeC};fill:none"` : ` stroke="${strokeC}" fill="none"`;
      out.push(`<g${attrs}${otf}${sty2}><g transform="translate(${it.x.toFixed(1)} ${it.y.toFixed(1)}) scale(${sc.toFixed(3)})" stroke-width="${(2 / Math.max(1, sc * 0.75)).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round">${inner}</g></g>`);
      return;
    }
    if (it.k === 'rect') out.push(`<rect${attrs}${otf}${op} x="${it.x.toFixed(1)}" y="${it.y.toFixed(1)}" width="${Math.max(0, it.w).toFixed(1)}" height="${Math.max(0, it.h).toFixed(1)}" rx="${it.rx}"${paint(fill, stroke, it.sw, it.dash)}/>`);
    else if (it.k === 'line') out.push(`<line${attrs}${otf} x1="${it.x1.toFixed(1)}" y1="${it.y1.toFixed(1)}" x2="${it.x2.toFixed(1)}" y2="${it.y2.toFixed(1)}"${paint('none', stroke, swd, it.dash)} stroke-linecap="round"/>`);
    else if (it.k === 'path') out.push(`<path${attrs}${otf} d="${it.d}"${paint(fill, stroke, it.sw, it.dash)} stroke-linecap="round" stroke-linejoin="round"/>`);
    else if (it.k === 'circle') out.push(`<circle${attrs} cx="${it.cx}" cy="${it.cy}" r="${it.r}"${tfm || otf}${paint(fill, stroke, it.sw)}/>`);
    else if (it.k === 'text') {
      const lines = s.text !== undefined ? [s.text] : it.lines;
      const y0 = it.y - ((lines.length - 1) * it.lh) / 2 + it.size * 0.36;
      const tf = pal === 'css' ? ` style="fill:${col(fill)};font-family:${fam}"` : ` fill="${col(fill)}" font-family='${fam}'`;
      out.push(`<text${attrs}${otf} x="${it.x.toFixed(1)}" y="${y0.toFixed(1)}" font-size="${it.size}" font-weight="${it.weight}" text-anchor="${it.anchor}"${tf}>` +
        lines.map((l, j) => richLine(l, it, j)).join('') + '</text>');
    }
  });
  out.push('</svg>');
  return out.join('');
}

export { compile, frame, ICON_TAG, FONT, FONTCSS, richLine, ART_TAG, ART_ATTR, ART_VAL, artNodes, view3d, project, svg3d, svg };
