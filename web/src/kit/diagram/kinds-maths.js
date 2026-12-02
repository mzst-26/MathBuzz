// @ts-nocheck
//diagram kinds: plot, heatmap, network, space3d, calc, tree and equation (split out of diagram.js, the Study Hub port; code unchanged)
import { GROUPS, H, ID, K, W, arr, edge, fit, fmt, nodeBox, parseNum, str, tw } from './core.js';
import { TONE } from './kinds-boxes.js';
import { compileFn, evalExpr, showOps } from './kinds-grids.js';
/* plot: curves y = f(x) computed by code, points, reference lines, a shaded area, and a marker that moves along a
   curve (beat.at = x): gradient descent, a threshold sliding, the sigmoid, a Gaussian. ids: curve / point / line ids,
   "marker", "shade". */
K.plot = (s, B) => {
  const xr = s.x || {}, x0 = parseNum(xr.min), x1 = parseNum(xr.max);
  if (!(isFinite(x0) && isFinite(x1) && x1 > x0)) { B.issue('plot: x.min and x.max must be numbers with min < max'); return; }
  const curves = arr(s.curves).filter(c => c && ID.test(c.id || '')).slice(0, 4).map(c => ({ ...c, f: compileFn(c.fn) }));
  curves.forEach(c => { if (!c.f) B.issue(`plot: curve "${c.id}" formula "${str(c.fn, 40)}" is not valid (use x, numbers, + − × ÷ ^, exp, log, sqrt, sigmoid…)`); });
  const N = 160, samples = curves.map(c => { const pts = []; for (let k = 0; k <= N; k++) { const x = x0 + (x1 - x0) * k / N; let y = c.f ? c.f({ x }) : NaN; pts.push([x, isFinite(y) ? y : NaN]); } return pts; });
  const pts = arr(s.points).filter(p => p && isFinite(parseNum(p.x)) && isFinite(parseNum(p.y))).slice(0, 30).map((p, i) => ({ ...p, id: ID.test(p.id || '') ? p.id : 'p' + (i + 1), X: parseNum(p.x), Y: parseNum(p.y) }));
  let ys = samples.flat().map(p => p[1]).filter(isFinite).concat(pts.map(p => p.Y));
  let y0 = isFinite(parseNum((s.y || {}).min)) ? parseNum(s.y.min) : Math.min(0, ...ys), y1 = isFinite(parseNum((s.y || {}).max)) ? parseNum(s.y.max) : Math.max(...ys, y0 + 1);
  if (!(y1 > y0)) y1 = y0 + 1;
  const pad = (y1 - y0) * 0.06; if (!isFinite(parseNum((s.y || {}).max))) y1 += pad;
  const L = 90, R = W - 40, T = 26, Bt = H - 62;
  const X = v => L + ((v - x0) / (x1 - x0)) * (R - L), Y = v => Bt - ((Math.max(y0, Math.min(y1, v)) - y0) / (y1 - y0)) * (Bt - T);
  // axes with a few ticks
  B.line('_axis', L, Bt, R, Bt, { stroke: 'ink', sw: 1.8 }); B.line('_axis', L, T, L, Bt, { stroke: 'ink', sw: 1.8 });
  const ticks = (a, b) => { const span = b - a, st = 10 ** Math.floor(Math.log10(span / 4)), m = [1, 2, 5, 10].find(k => span / (st * k) <= 6) * st; const out = []; for (let v = Math.ceil(a / m) * m; v <= b + 1e-9; v += m) out.push(+v.toFixed(10)); return out; };
  const nums = s.ticks !== false;   // ticks: false for a shape sketch (the numbers would read as data)
  for (const v of ticks(x0, x1)) { B.line('_axis', X(v), Bt, X(v), Bt + 6, { stroke: 'ink', sw: 1.4 }); if (nums) B.text('_axis', X(v), Bt + 20, [fmt(v, 3)], { size: 14, fill: 'mute', noCheck: true }); }
  for (const v of ticks(y0, y1)) { B.line('_grid', L, Y(v), R, Y(v), { stroke: 'line', sw: 1 }); if (nums) B.text('_axis', L - 10, Y(v), [fmt(v, 3)], { size: 14, fill: 'mute', anchor: 'end', noCheck: true }); }
  if (xr.label) B.text('_axis', (L + R) / 2, Bt + 44, [str(xr.label, 30)], { size: 18, fill: 'mute', weight: 600 });
  if ((s.y || {}).label) B.text('_axis', L + 8, T + 2, [str(s.y.label, 24)], { size: 17, fill: 'mute', weight: 600, anchor: 'start' });
  // shaded area under a curve
  const sh = s.shade && curves.find(c => c.id === s.shade.curve && c.f);
  if (sh) {
    const a = Math.max(x0, parseNum(s.shade.from)), b = Math.min(x1, parseNum(s.shade.to));
    if (isFinite(a) && isFinite(b) && b > a) {
      B.own('shade'); let d = `M${X(a).toFixed(1)} ${Bt}`;
      for (let k = 0; k <= 60; k++) { const x = a + (b - a) * k / 60, y = sh.f({ x }); d += `L${X(x).toFixed(1)} ${Y(isFinite(y) ? y : y0).toFixed(1)}`; }
      d += `L${X(b).toFixed(1)} ${Bt}Z`;
      B.path('shade', d, { fill: 'hl', stroke: 'none', sw: 0, hlFill: 'hl' });
      if (s.shade.label) B.text('shade', X((a + b) / 2), Bt - 18, [str(s.shade.label, 24)], { size: 17, weight: 700, fill: 'blue' });
    }
  }
  // reference lines
  arr(s.lines).slice(0, 4).forEach((l, i) => {
    const id = ID.test(l && l.id || '') ? l.id : 'r' + (i + 1); B.own(id);
    if (isFinite(parseNum(l.x))) { const x = X(parseNum(l.x)); B.line(id, x, T, x, Bt, { stroke: 'acc', sw: 2, dash: '6 5', hlStroke: 'accent' }); if (l.label) B.text(id, x + 6, T + 14, [str(l.label, 24)], { size: 16, fill: 'acc', anchor: 'start', weight: 650 }); }
    else if (isFinite(parseNum(l.y))) { const y = Y(parseNum(l.y)); B.line(id, L, y, R, y, { stroke: 'acc', sw: 2, dash: '6 5', hlStroke: 'accent' }); if (l.label) B.text(id, R - 4, y - 12, [str(l.label, 24)], { size: 16, fill: 'acc', anchor: 'end', weight: 650 }); }
  });
  curves.forEach((c, j) => {
    B.own(c.id);
    const tone = TONE[c.tone] || GROUPS[j % 5];
    let d = '', pen = false;
    for (const [x, y] of samples[j]) { if (!isFinite(y)) { pen = false; continue; } d += (pen ? 'L' : 'M') + X(x).toFixed(1) + ' ' + Y(y).toFixed(1); pen = true; }
    if (d) B.path(c.id, d, { stroke: tone, sw: 3.2, hlStroke: 'accent', dash: c.dashed ? '8 6' : undefined });
    if (c.label) { const k = Math.round(N * 0.82), p = samples[j][k]; if (isFinite(p[1])) B.text(c.id, X(p[0]), Y(p[1]) - 18, [str(c.label, 28)], { size: 18, weight: 700, fill: tone, hlFill: 'accent' }); }
  });
  pts.forEach(p => { B.own(p.id); B.circle(p.id, X(p.X), Y(p.Y), 7, { fill: 'ink', stroke: 'bg', sw: 2, hlFill: 'accent' }); if (p.label) B.text(p.id, X(p.X) + 10, Y(p.Y) - 14, [str(p.label, 20)], { size: 16, anchor: 'start', fill: 'mute', weight: 600 }); });
  // marker along a curve: beat.at = x (it stays where the last beat put it)
  const mc = s.marker && curves.find(c => c.id === s.marker.curve && c.f);
  if (mc) {
    const beats = arr(s.beats); let cur = isFinite(parseNum(s.marker.x)) ? parseNum(s.marker.x) : x0;
    const tf = beats.map(b => { if (b && isFinite(parseNum(b.at))) cur = parseNum(b.at); const y = mc.f({ x: cur }); B.num(fmt(cur, 3)); if (isFinite(y)) B.num(fmt(y, 3)); return [X(cur), Y(isFinite(y) ? y : y0)]; });
    B.own('marker');
    B.circle('marker', 0, 0, 11, { fill: 'accent', stroke: 'bg', sw: 3, tf: tf.length ? tf : [[X(cur), Y(mc.f({ x: cur }))]], role: 'agent' });
    if (s.marker.label) B.text('marker', R - 6, T + 14, [str(s.marker.label, 30)], { size: 17, anchor: 'end', fill: 'accent', weight: 700 });
  } else if (s.marker) B.issue('plot: marker.curve is not a curve id');
};

/* heatmap: a matrix of numbers coloured by value (confusion matrix, Q-table, covariance, a kernel). ids: cell "i-j"
   (1-based row-col), row "rI", column "cJ". */
K.heatmap = (s, B) => {
  const rows = arr(s.rows).slice(0, 8).map(r => str(r, 20)), cols = arr(s.cols).slice(0, 8).map(c => str(c, 20));
  const vals = arr(s.values).slice(0, rows.length || 8).map(r => arr(r).slice(0, cols.length || 8).map(parseNum));
  const R = vals.length, C = Math.max(0, ...vals.map(r => r.length));
  if (!R || !C) { B.issue('heatmap: no values'); return; }
  if (vals.some(r => r.length !== C)) B.issue('heatmap: every row needs the same number of values');
  const all = vals.flat().filter(isFinite), lo = Math.min(...all), hi = Math.max(...all), div = lo < 0 && hi > 0;
  const rw = Math.max(60, ...rows.map(r => tw(r, 18) + 20)), top = (s.colTitle ? 84 : 64), cell = Math.min(130, (H - top - 30) / R, (W - rw - 60) / C);
  const gx = (W - rw - cell * C) / 2 + rw, gy = top + (H - top - 20 - cell * R) / 2;
  // MathBuzz: the column title sits above the tallest column header, which may wrap to two lines (DEF-12)
  const colFits = cols.map(c => fit(c, cell - 26, 17, 12, 2)), headH = Math.max(0, ...colFits.map(f => f.lines.length * f.size * 1.22));
  if (s.colTitle) B.text('_axis', gx + cell * C / 2, Math.min(gy - 64, gy - 14 - headH - 16), [str(s.colTitle, 30)], { size: 17, fill: 'mute', weight: 700 });
  if (s.rowTitle) B.text('_axis', gx - rw - 6, gy - 20, [str(s.rowTitle, 22)], { size: 16, fill: 'mute', weight: 700, anchor: 'start' });
  cols.forEach((c, j) => { B.own('c' + (j + 1)); const f = colFits[j]; B.text('c' + (j + 1), gx + cell * (j + 0.5), gy - 14 - (f.lines.length * f.size * 1.22) / 2, f.lines, { size: f.size, fill: 'mute', weight: 650, hlFill: 'accent' }); });
  vals.forEach((r, i) => {
    B.own('r' + (i + 1));
    if (rows[i]) B.text('r' + (i + 1), gx - 12, gy + cell * (i + 0.5), [rows[i]], { size: 17, fill: 'mute', weight: 650, anchor: 'end', hlFill: 'accent' });
    r.forEach((v, j) => {
      const id = (i + 1) + '-' + (j + 1); B.own(id, 'r' + (i + 1));
      const t = isFinite(v) ? (div ? (v / Math.max(-lo, hi)) : (v - lo) / ((hi - lo) || 1)) : 0;
      const role = !isFinite(v) ? 'panel' : div ? (v >= 0 ? 'teal' : 'red') : 'teal';
      const op = div ? Math.abs(t) : t;
      B.rect(id, gx + j * cell + 2, gy + i * cell + 2, cell - 4, cell - 4, { fill: 'bg2', stroke: 'line', sw: 1, rx: 6, hlStroke: 'accent', hlFill: 'hl' });
      B.add({ k: 'rect', own: id, x: gx + j * cell + 2, y: gy + i * cell + 2, w: cell - 4, h: cell - 4, rx: 6, fill: role, stroke: 'none', sw: 0, role: 'heat', opacity: 0.12 + 0.78 * Math.max(0, Math.min(1, op)) });
      const txt = isFinite(v) ? str(arr(s.values)[i][j], 8) : '';
      B.text(id, gx + cell * (j + 0.5), gy + cell * (i + 0.5), [txt], { size: Math.min(26, cell * 0.3), weight: 700, font: 'ui', fill: op > 0.6 ? 'bg' : 'ink' });
    });
  });
};

/* network: a neural network drawn by layers ([{id, label, n}], n ≤ 8 nodes); beat.active = layer id lights that layer
   and the weights into it (a forward pass, one layer per beat). ids: layer ids, node "layer.k". */
K.network = (s, B) => {
  const layers = arr(s.layers).filter(l => l && ID.test(l.id || '')).slice(0, 6);
  if (layers.length < 2) { B.issue('network: needs at least 2 layers'); return; }
  const n = layers.length, gap = (W - 160) / (n - 1), maxN = Math.max(...layers.map(l => Math.max(1, Math.min(8, Math.round(+l.n || 1)))));
  const r = Math.min(24, (H - 120) / (maxN * 2.6));
  const pos = layers.map((l, i) => { const k = Math.max(1, Math.min(8, Math.round(+l.n || 1))); const x = 80 + i * gap, sp = Math.min(70, (H - 130) / Math.max(1, k)); return Array.from({ length: k }, (_, j) => [x, H / 2 + 10 + (j - (k - 1) / 2) * sp]); });
  const beats = arr(s.beats);
  const activeAt = l => beats.map((b, k) => (b && b.active === l.id ? k : -1)).filter(k => k >= 0);
  layers.forEach((l, i) => { if (i) {
    const eid = l.id + ':in'; B.own(eid, null, [layers[i - 1].id, l.id]);
    const act = activeAt(l);
    for (const a of pos[i - 1]) for (const b of pos[i]) {
      const it = B.line(eid, a[0] + r, a[1], b[0] - r, b[1], { stroke: 'line2', sw: 1.3 });
      if (act.length) it.st = beats.map((_, k) => (act.includes(k) ? { stroke: 'accent', sw: 2.2 } : {}));
    }
  } });
  layers.forEach((l, i) => {
    B.own(l.id);
    const act = activeAt(l), tone = i === 0 ? 'acc' : i === n - 1 ? 'teal' : 'accent';
    pos[i].forEach((p, j) => {
      const nid = l.id + '.' + (j + 1); B.own(nid, l.id);
      const it = B.circle(nid, p[0], p[1], r, { fill: 'bg', stroke: tone, sw: 2.4, hlFill: 'hl', hlStroke: 'accent' });
      if (act.length) it.st = beats.map((_, k) => (act.includes(k) ? { fill: 'hl' } : {}));
    });
    const f = fit(str(l.label, 30) || l.id, Math.max(90, gap - 10), 18, 13, 2);
    B.text(l.id, pos[i][0][0], H - 28 - (f.lines.length - 1) * 10, f.lines, { size: f.size, weight: 650, fill: 'mute', hlFill: 'accent' });
    if (l.sub) B.text(l.id, pos[i][0][0], 22, [str(l.sub, 24)], { size: 15, fill: 'mute' });
  });
  beats.forEach((b, k) => { if (b && b.active && !layers.some(l => l.id === b.active)) B.issue(`beat ${k + 1}: active "${str(b.active, 20)}" is not a layer id`); });
};

/* space3d: points, vectors, a surface z = f(x, y) and a plane in 3-D. The player draws it with three.js (WebGL) and
   turns the camera; frames for checks are an SVG projection of the same geometry. beat.view: front | side | top |
   turn (slow rotation). ids: "points", vector ids, "surface", "plane". */
K.space3d = (s, B) => {
  const P = arr(s.points).map(p => (p && [parseNum(p.x), parseNum(p.y), parseNum(p.z), p.g])).filter(p => p && p.slice(0, 3).every(isFinite)).slice(0, 200);
  const V = arr(s.vectors).filter(v => v && ID.test(v.id || '') && Array.isArray(v.to)).slice(0, 6).map(v => ({ ...v, to: v.to.map(parseNum), from: Array.isArray(v.from) ? v.from.map(parseNum) : [0, 0, 0] })).filter(v => v.to.length === 3 && v.to.every(isFinite) && v.from.every(isFinite));
  const sf = s.surface && compileFn(s.surface.fn, ['x', 'y']);
  if (s.surface && !sf) B.issue(`space3d: surface formula "${str(s.surface.fn, 40)}" is not valid (use x, y, numbers, + − × ÷ ^, exp, sqrt…)`);
  const range = s.surface && Array.isArray(s.surface.range) ? s.surface.range.map(parseNum) : [-2, 2];
  const grid = [];
  if (sf) { const [a, b] = range, n = 24; for (let i = 0; i <= n; i++) { const row = []; for (let j = 0; j <= n; j++) { const x = a + (b - a) * i / n, y = a + (b - a) * j / n, z = sf({ x, y }); row.push([x, y, isFinite(z) ? z : 0]); } grid.push(row); } }
  let plane = null;
  if (s.plane && Array.isArray(s.plane.normal)) { const nrm = s.plane.normal.map(parseNum); if (nrm.length === 3 && nrm.every(isFinite) && nrm.some(Boolean)) plane = { n: nrm, d: parseNum(s.plane.d) || 0, label: str(s.plane.label, 30) }; else B.issue('space3d: plane.normal must be 3 numbers'); }
  if (!P.length && !V.length && !grid.length && !plane) { B.issue('space3d: nothing to draw (points, vectors, surface or plane)'); return; }
  // bounds → a unit cube
  const allP = P.map(p => p.slice(0, 3)).concat(V.flatMap(v => [v.to, v.from]), grid.flat());
  if (!allP.length) allP.push([-1, -1, -1], [1, 1, 1]);
  const lo = [0, 1, 2].map(k => Math.min(0, ...allP.map(p => p[k]))), hi = [0, 1, 2].map(k => Math.max(0, ...allP.map(p => p[k])));
  // equal scale on every axis (directions in data stay true), unless there is a surface: then each axis fits the cube
  const spans = [0, 1, 2].map(k => Math.max(hi[k] - lo[k], 1e-9)), span = Math.max(...spans);
  const mid = [0, 1, 2].map(k => (lo[k] + hi[k]) / 2), fitAxes = grid.length > 0 || s.aspect === 'fit';
  const norm = p => [0, 1, 2].map(k => ((p[k] - mid[k]) / (fitAxes ? spans[k] : span)) * 2);
  B.scene3d = { points: P.map(p => ({ p: norm(p), g: p[3] })), vectors: V.map(v => ({ id: v.id, a: norm(v.from), b: norm(v.to), label: str(v.label, 24), tone: TONE[v.tone] || 'accent' })),
    surface: grid.length ? { id: 'surface', grid: grid.map(r => r.map(norm)), label: str(s.surface.label, 30) } : null,
    plane: plane ? { ...plane, n: plane.n, mid, span } : null, axes: { x: str((s.axes || {}).x, 14) || 'x', y: str((s.axes || {}).y, 14) || 'y', z: str((s.axes || {}).z, 14) || 'z' } };
  B.own('points'); B.own('surface'); B.own('plane'); V.forEach(v => B.own(v.id));
  const views = arr(s.beats).map(b => (b && ['front', 'side', 'top', 'turn'].includes(b.view) ? b.view : null));
  let cur = 'turn'; B.views = views.map(v => (cur = v || cur));
};

K.calc = (s, B) => {
  const lines = arr(s.lines).filter(l => l && (l.expr || l.result)).slice(0, 6);
  if (!lines.length) { B.issue('calc: no lines'); return; }
  const n = lines.length, rowH = Math.min(78, (H - 40) / n), y0 = (H - rowH * n) / 2;
  const size = n > 4 ? 26 : 30;
  const leftW = Math.max(...lines.map(l => tw(str(l.left, 30), size)), 0);
  const xEq = Math.max(150, Math.min(380, 80 + leftW + 24));
  lines.forEach((l, i) => {
    const id = ID.test(l.id || '') ? l.id : 'l' + (i + 1); B.own(id);
    const y = y0 + rowH * (i + 0.5), left = str(l.left, 30), expr = str(l.expr, 70), res = str(l.result, 16);
    B.rect(id, 40, y - rowH / 2 + 4, W - 80, rowH - 8, { fill: 'none', stroke: 'none', sw: 0, rx: 10, hlFill: 'hl', role: 'rowbg' });
    if (left) B.text(id, xEq - 18, y, [left], { size, anchor: 'end', font: 'math', weight: 600, fill: 'mute' });
    let x = xEq;
    const pieces = [];
    if (expr) pieces.push(['= ' + showOps(expr), 'ink', 500]);
    if (res) pieces.push([(expr ? '= ' : '= ') + res, 'teal', 750]);
    for (const [t, col, wgt] of pieces) {
      const f = fit(t, W - 60 - x, size, 18, 1);
      B.text(id, x, y, f.lines, { size: f.size, anchor: 'start', font: 'math', weight: wgt, fill: col });
      x += tw(f.lines[0], f.size) + 18;
      if (f.cut) B.issue(`calc line ${i + 1}: too long for one line`);
    }
    if (res && expr) {
      const v = evalExpr(expr), r = parseNum(res);
      if (isFinite(v) && isFinite(r)) {
        const d = (String(res).split('.')[1] || '').replace(/\D/g, '').length;
        if (Math.abs(v - r) > 0.5 * 10 ** -Math.max(0, d) + 1e-9) B.issue(`calc line ${i + 1}: ${expr} is ${fmt(v, 4)}, not ${res}`);
        else B.num(res);
      }
      if (isFinite(v)) B.num(fmt(v, 4));
    }
  });
};

/* tree: nodes [{id, label, parent, edge}] drawn top-down (≤ 15 nodes, ≤ 4 levels) */
K.tree = (s, B) => {
  const nodes = arr(s.nodes).filter(n => n && ID.test(n.id)).slice(0, 15);
  const byId = {}; nodes.forEach(n => { byId[n.id] = { ...n, kids: [] }; });
  const roots = [];
  for (const n of nodes) { const p = byId[n.parent]; if (p && n.parent !== n.id) p.kids.push(byId[n.id]); else roots.push(byId[n.id]); }
  if (!roots.length) { B.issue('tree: no root'); return; }
  let depth = 0;
  const leaves = nd => (nd.kids.length ? nd.kids.reduce((a, k) => a + leaves(k), 0) : 1);
  const total = roots.reduce((a, r) => a + leaves(r), 0);
  const place = (nd, d, x0, x1) => { nd.d = d; depth = Math.max(depth, d); nd.cx = (x0 + x1) / 2; let x = x0; for (const k of nd.kids) { const w = ((x1 - x0) * leaves(k)) / leaves(nd); place(k, d + 1, x, x + w); x += w; } };
  let x = 20; for (const r of roots) { const w = ((W - 40) * leaves(r)) / total; place(r, 0, x, x + w); x += w; }
  if (depth > 3) B.issue('tree: more than 4 levels do not fit');
  const lvH = (H - 40) / (depth + 1), maxw = Math.min(240, (W - 40) / total - 16);
  const boxes = {};
  const draw = nd => { B.own(nd.id, null, nd.parent && byId[nd.parent] ? [nd.parent] : null); boxes[nd.id] = nodeBox(B, nd.id, str(nd.label, 50) || nd.id, str(nd.sub, 50), nd.cx, 20 + lvH * (nd.d + 0.5), maxw, { size: 22, minW: 90, minH: 54, icon: nd.icon }); nd.kids.forEach(draw); };
  roots.forEach(draw);
  const link = nd => { for (const k of nd.kids) { const eid = k.id + ':edge'; B.own(eid, k.id); edge(B, k.id, boxes[nd.id], boxes[k.id], { label: str(k.edge, 30), labelW: 140, ports: 'tb' }); link(k); } };
  roots.forEach(link);
};

/* equation: terms [{id, text, label}] in one line, each label under its term; beats reveal / highlight terms */
K.equation = (s, B) => {
  const terms = arr(s.terms).filter(t => t && str(t.text, 40)).slice(0, 8);
  if (!terms.length) { B.issue('equation: no terms'); return; }
  let size = 46; const gap = 24, twm = (t, sz) => tw(t, sz) * 1.12;   // maths glyphs run wider than the estimate
  const width = sz => terms.reduce((a, t) => a + twm(str(t.text, 40), sz), 0) + gap * (terms.length - 1);
  while (size > 26 && width(size) > W - 80) size -= 2;
  if (width(size) > W - 60) B.issue('equation: too long for one line (split it into two scenes)');
  let x = (W - width(size)) / 2;
  const yEq = s.full ? 170 : 190;
  const labelled = terms.filter(t => str(t.label, 60));
  const slots = [];
  terms.forEach((t, i) => {
    const id = ID.test(t.id || '') ? t.id : 't' + (i + 1); B.own(id);
    const tx = str(t.text, 40), w = twm(tx, size);
    B.rect(id, x - 6, yEq - size * 0.75, w + 12, size * 1.4, { fill: 'none', stroke: 'none', sw: 0, rx: 8, hlFill: 'hl', role: 'cellbg' });
    B.text(id, x + w / 2, yEq, [tx], { size, font: 'math', weight: 600, fill: 'ink', hlFill: 'accent' });
    if (str(t.label, 60)) slots.push({ id, x0: x, x1: x + w, label: str(t.label, 60) });
    x += w + gap;
  });
  // labels: under each term with a bracket; alternate two rows when they would collide
  let lastEnd = [-1e9, -1e9];
  slots.forEach(sl => {
    const f = fit(sl.label, Math.max(120, Math.min(260, (W - 40) / Math.max(1, labelled.length) + 60)), 19, 14, 2);
    const lw = Math.max(...f.lines.map(l => tw(l, f.size))), cx = Math.max(lw / 2 + 8, Math.min(W - lw / 2 - 8, (sl.x0 + sl.x1) / 2));
    const row = cx - lw / 2 > lastEnd[0] + 12 ? 0 : cx - lw / 2 > lastEnd[1] + 12 ? 1 : 0;
    lastEnd[row] = cx + lw / 2;
    const by = yEq + size * 0.72, ly = by + 46 + row * 62;
    B.path(sl.id, `M${(sl.x0).toFixed(1)} ${by.toFixed(1)}Q${sl.x0.toFixed(1)} ${(by + 12).toFixed(1)} ${((sl.x0 + sl.x1) / 2).toFixed(1)} ${(by + 12).toFixed(1)}Q${sl.x1.toFixed(1)} ${(by + 12).toFixed(1)} ${sl.x1.toFixed(1)} ${by.toFixed(1)}`, { stroke: 'acc', sw: 2, hlStroke: 'accent' });
    if (row) B.line(sl.id, (sl.x0 + sl.x1) / 2, by + 13, cx, ly - f.lines.length * f.size * 0.62, { stroke: 'line2', sw: 1.4 });
    B.text(sl.id, cx, ly, f.lines, { size: f.size, fill: 'acc', weight: 600, hlFill: 'accent' });
  });
  if (s.full) { const f = fit(str(s.full, 120), W - 80, 24, 16, 1); B.own('full'); B.text('full', W / 2, 60, f.lines, { size: f.size, font: 'math', fill: 'mute' }); }
};

export {  };
