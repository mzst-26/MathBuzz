// @ts-nocheck
//diagram kinds: grid world, timeline, bars, scatter, and the safe formula helpers (split out of diagram.js, the Study Hub port; code unchanged)
import { GROUPS, H, ID, K, W, arr, arrowHead, fit, fmt, parseNum, str, tw, wrap } from './core.js';
import { TONE } from './kinds-boxes.js';
/* grid world: rows × cols (≤ 8); cells [{r,c,type: goal|pit|wall|start, label}]; beat.agent = [r,c] moves the agent
   (its trail stays); beat.values = [{cell:'r-c', v}] writes values; beat.arrows = [{cell, dir}] draws policy arrows.
   Cell ids "r-c" (0-based). */
K.grid = (s, B) => {
  const R = Math.max(1, Math.min(8, Math.round(+s.rows || 4))), C = Math.max(1, Math.min(8, Math.round(+s.cols || 4)));
  const side = Math.min((H - 30) / R, (W * 0.62) / C, 96), gx = (W - side * C) / 2 - (s.legend === false ? 0 : 120), gy = (H - side * R) / 2;
  const at = (r, c) => [gx + (c + 0.5) * side, gy + (r + 0.5) * side];
  const ok = (r, c) => Number.isInteger(r) && Number.isInteger(c) && r >= 0 && c >= 0 && r < R && c < C;
  const typ = {};
  for (const x of arr(s.cells)) { const r = Math.round(+x.r), c = Math.round(+x.c); if (ok(r, c)) typ[r + '-' + c] = x; else B.issue(`grid: cell (${x.r},${x.c}) is outside the ${R}×${C} grid`); }
  const FILL = { goal: 'green', pit: 'red', wall: 'mute', start: 'line2' };
  for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
    const id = r + '-' + c, t = typ[id] || {};
    B.own(id);
    B.rect(id, gx + c * side, gy + r * side, side, side, { fill: t.type === 'wall' ? 'mute' : t.type === 'start' ? 'panel' : 'bg', stroke: 'line2', sw: 1.4, rx: 0, hlFill: 'hl', hlStroke: 'accent' });
    if (t.type === 'goal' || t.type === 'pit') {
      const p = at(r, c);
      B.rect(id, gx + c * side + 5, gy + r * side + 5, side - 10, side - 10, { fill: 'none', stroke: FILL[t.type], sw: 3, rx: 8 });
      // MathBuzz: the label sits in the top part of the cell, clear of the agent when it stands there (DEF-11)
      if (t.label) B.text(id, p[0], p[1] - side * 0.31, [str(t.label, 6)], { size: Math.min(18, side * 0.2), weight: 750, fill: FILL[t.type] });
    } else if (t.label) { const p = at(r, c); B.text(id, p[0], p[1] - side * 0.16, [str(t.label, 6)], { size: Math.min(20, side * 0.26), weight: 650, fill: 'mute' }); }
  }
  const beats = arr(s.beats);
  // values written per beat (they persist until overwritten)
  const vals = {};   // cell → per-beat text
  beats.forEach((b, k) => {
    for (const v of arr(b && b.values)) {
      const m = String(v && v.cell || '').match(/^(\d)-(\d)$/);
      if (!m || !ok(+m[1], +m[2])) { B.issue(`beat ${k + 1}: value cell "${v && v.cell}" is not r-c inside the grid`); continue; }
      (vals[v.cell] = vals[v.cell] || [])[k] = str(v.v, 7);
    }
  });
  for (const id of Object.keys(vals)) {
    const per = []; let cur = '';
    for (let k = 0; k < beats.length; k++) { if (vals[id][k] !== undefined) cur = vals[id][k]; per.push(cur); }
    const [r, c] = id.split('-').map(Number), p = at(r, c);
    B.text(id + ':v', p[0], p[1] + side * 0.2, [per[per.length - 1] || ''], { size: Math.min(21, side * 0.27), weight: 700, font: 'math', fill: 'teal', txt: per, noCheck: true });
    for (const x of per) if (x) B.num(x);
  }
  // policy arrows per beat
  const ARW = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
  const arrowsAt = {};
  beats.forEach((b, k) => { for (const a of arr(b && b.arrows)) { if (ARW[a && a.dir] && /^\d-\d$/.test(a.cell || '')) arrowsAt[a.cell + ':' + a.dir] = Math.min(arrowsAt[a.cell + ':' + a.dir] ?? k, k); } });
  for (const key of Object.keys(arrowsAt)) {
    const [cell, dir] = key.split(':'), [r, c] = cell.split('-').map(Number);
    if (!ok(r, c)) continue;
    const p = at(r, c), d = ARW[dir], L = side * 0.26, oid = cell + ':a:' + dir;
    B.own(oid, null); (B.startAt = B.startAt || {})[oid] = arrowsAt[key];
    const tip = [p[0] + d[0] * L, p[1] + d[1] * L - side * 0.08], tail = [p[0] - d[0] * L, p[1] - d[1] * L - side * 0.08];
    B.line(oid, tail[0], tail[1], tip[0] - d[0] * 6, tip[1] - d[1] * 6, { stroke: 'acc', sw: 3 });
    arrowHead(B, oid, tip, tail, { fill: 'acc', len: 11, wid: 6 });
  }
  // the agent: position per beat (start = s.agent or the start cell)
  let start = Array.isArray(s.agent) ? s.agent.map(Math.round) : null;
  if (!start) { const st = Object.keys(typ).find(k => typ[k].type === 'start'); if (st) start = st.split('-').map(Number); }
  const moves = beats.map(b => (b && Array.isArray(b.agent) ? b.agent.map(Math.round) : null));
  if (start || moves.some(Boolean)) {
    let cur = start || moves.find(Boolean);
    if (!ok(cur[0], cur[1])) { B.issue('grid: agent start is outside the grid'); cur = [0, 0]; }
    const tf = [], trail = [];
    moves.forEach((m, k) => {
      if (m) { if (!ok(m[0], m[1])) B.issue(`beat ${k + 1}: agent moves outside the grid`); else { if (Math.abs(m[0] - cur[0]) + Math.abs(m[1] - cur[1]) > 1) B.issue(`beat ${k + 1}: agent jumps more than one cell (move one step per beat)`); trail.push([cur, m, k]); cur = m; } }
      tf.push(at(cur[0], cur[1]));
    });
    for (const [a, b, k] of trail) {
      const pa = at(a[0], a[1]), pb = at(b[0], b[1]), oid = '_trail' + k;
      B.own(oid); (B.startAt = B.startAt || {})[oid] = k;
      B.line(oid, pa[0], pa[1], pb[0], pb[1], { stroke: 'accent', sw: 3, dash: '2 7' });
    }
    const p0 = start && ok(start[0], start[1]) ? at(start[0], start[1]) : tf[0];
    B.circle('_agent', 0, 0, side * 0.16, { fill: 'accent', stroke: 'bg', sw: 3, tf: tf.length ? tf : [p0], role: 'agent' });
    B.agent0 = p0;
  }
  if (s.legend !== false) {
    const lx = gx + side * C + 40; let ly = gy + 16;
    const items = [['_agent', 'accent', str(s.agentLabel, 20) || 'agent']];
    const types = [...new Set(Object.values(typ).map(t => t.type).filter(t => FILL[t]))];
    for (const t of types) items.push([null, FILL[t], ({ goal: 'goal', pit: 'danger', wall: 'wall', start: 'start' })[t]]);
    for (const [, col, lab] of items) { B.circle('_legend', lx + 10, ly, 9, { fill: col }); B.text('_legend', lx + 28, ly, [lab], { size: 18, anchor: 'start', fill: 'mute' }); ly += 32; }
  }
};

/* timeline: steps [{id, label, value}] left to right (rewards); gamma → code adds γ^k weights and discounted values;
   total → a running total that grows as steps appear (code-computed). */
K.timeline = (s, B) => {
  const steps = arr(s.steps).filter(x => x && (x.label != null || x.value != null)).slice(0, 10);
  if (!steps.length) { B.issue('timeline: no steps'); return; }
  const n = steps.length, gam = s.gamma != null && s.gamma !== '' ? parseNum(s.gamma) : NaN, hasG = isFinite(gam) && gam >= 0 && gam <= 1;
  if (s.gamma != null && s.gamma !== '' && !hasG) B.issue(`timeline: gamma "${s.gamma}" is not a number between 0 and 1`);
  const left = 70, right = s.total ? W - 270 : W - 100, step = n > 1 ? (right - left) / (n - 1) : 0, notes = steps.some(x => x && x.note), axisY = (hasG ? 215 : 250) + (notes ? 30 : 0);
  const x = i => (n > 1 ? left + i * step : (left + right) / 2);
  B.line('_axis', left - 30, axisY, right + 30, axisY, { stroke: 'line2', sw: 2.4 });
  arrowHead(B, '_axis', [right + 44, axisY], [right, axisY], { fill: 'line2', len: 14, wid: 7 });
  if (str(s.axis, 16)) B.text('_axis', right + 44, axisY + 32, [str(s.axis, 16)], { size: 17, fill: 'mute', anchor: 'start' });
  const beats = arr(s.beats);
  const vals = steps.map(st => parseNum(st.value));
  let running = 0;
  const totals = [];
  steps.forEach((st, i) => {
    const id = ID.test(st.id || '') ? st.id : 's' + i;
    st._id = id; B.own(id);
    const cx = x(i), v = vals[i];
    B.circle(id, cx, axisY, 9, { fill: 'ink', hlFill: 'accent' });
    B.text(id, cx, axisY + 32, [str(st.label, 10) || String(i)], { size: 19, fill: 'mute', weight: 600, font: 'math' });
    if (st.value != null && st.value !== '') {
      const pos = !(v < 0), col = !isFinite(v) ? 'acc' : v > 0 ? 'green' : v < 0 ? 'red' : 'mute';
      const vs = str(st.value, 8), w = Math.max(54, tw(vs, 24) + 22);
      B.line(id, cx, axisY - 12, cx, axisY - 46, { stroke: col, sw: 2 });
      B.rect(id, cx - w / 2, axisY - 92, w, 44, { fill: 'bg', stroke: col, sw: 2.2, rx: 22, hlFill: 'hl', hlStroke: 'accent' });
      B.text(id, cx, axisY - 70, [vs], { size: 24, weight: 750, font: 'math', fill: col });
      if (!pos && !isFinite(v)) B.issue(`timeline step ${i + 1}: value "${st.value}" is not a number`);
    }
    if (st.note) B.text(id, cx, axisY - 118, wrap(str(st.note, 40), Math.max(90, step - 10), 16, 2), { size: 16, fill: 'mute' });
    let contrib = isFinite(v) ? v : 0;
    if (hasG) {
      const wgt = gam ** i, d = (isFinite(v) ? v : 0) * wgt;
      contrib = d;
      B.text(id, cx, axisY + 70, ['× ' + B.num(fmt(wgt, 4))], { size: 18, fill: 'acc', font: 'math', weight: 600 });
      B.text(id, cx, axisY + 100, ['= ' + B.num(fmt(d, 4))], { size: 20, fill: 'ink', font: 'math', weight: 700 });
    }
    running += contrib; totals.push(running); B.num(fmt(running, 4));
  });
  if (hasG) {
    B.text('_g', left - 30, axisY + 70, ['γ^k'], { size: 18, fill: 'acc', anchor: 'end', font: 'math', weight: 700 });
    B.num(fmt(gam, 4));
  }
  if (s.total) {
    // the running total shows the sum of the steps visible at each beat
    B.own('total');
    const per = beats.map((_, k) => k);   // filled in compile() once appear beats are known
    const bx = W - 196, by = axisY - 60;
    B.rect('total', bx, by, 170, 120, { fill: 'panel', stroke: 'accent', sw: 2, rx: 14, hlFill: 'hl' });
    B.text('total', bx + 85, by + 30, [str(s.totalLabel, 14) || (hasG ? 'return G' : 'total')], { size: 18, fill: 'mute', weight: 650 });
    const it = B.text('total', bx + 85, by + 76, [fmt(running, 4)], { size: 34, font: 'math', weight: 750, fill: 'accent', noCheck: true });
    it.totalOf = { steps: steps.map(st => st._id), totals, per };
  }
};

/* bars: [{id, label, value}] with value axis; beat.pick = bar id marks the largest / chosen one */
K.bars = (s, B) => {
  const bars = arr(s.bars).filter(b => b && b.label != null).slice(0, 8);
  if (!bars.length) { B.issue('bars: no bars'); return; }
  const vals = bars.map(b => parseNum(b.value));
  vals.forEach((v, i) => { if (!isFinite(v)) B.issue(`bars: value of "${str(bars[i].label, 20)}" is not a number`); });
  const vmax = Math.max(0, ...vals.filter(isFinite)), vmin = Math.min(0, ...vals.filter(isFinite)), span = (vmax - vmin) || 1;
  const top = 40, bot = H - 70, zeroY = bot - ((0 - vmin) / span) * (bot - top);
  const n = bars.length, slot = Math.min(150, (W - 120) / n), bw = slot * 0.6, x0 = (W - slot * n) / 2;
  B.line('_axis', x0 - 10, zeroY, x0 + slot * n + 10, zeroY, { stroke: 'ink', sw: 2 });
  const picks = arr(s.beats).map(b => b && b.pick).filter(Boolean);
  bars.forEach((b, i) => {
    const id = ID.test(b.id || '') ? b.id : 'b' + (i + 1); B.own(id);
    const v = isFinite(vals[i]) ? vals[i] : 0, cx = x0 + slot * (i + 0.5), y = zeroY - (v / span) * (bot - top);
    B.rect(id, cx - bw / 2, Math.min(y, zeroY), bw, Math.max(2, Math.abs(zeroY - y)), { fill: GROUPS[i % 5], stroke: 'none', sw: 0, rx: 5, hlStroke: 'accent' });
    B.text(id, cx, Math.min(y, zeroY) - 18, [str(b.value, 10)], { size: 22, weight: 750, font: 'math', fill: 'ink' });
    const f = fit(str(b.label, 40), slot - 8, 19, 14, 2);
    B.text(id, cx, bot + 34, f.lines, { size: f.size, fill: 'mute', weight: 600 });
    if (picks.includes(id)) { const oid = id + ':pick'; B.own(oid); (B.pickAt = B.pickAt || {})[oid] = id; B.rect(oid, cx - bw / 2 - 8, Math.min(y, zeroY) - 46, bw + 16, Math.abs(zeroY - y) + 52, { fill: 'none', stroke: 'accent', sw: 3, rx: 10 }); }
  });
  if (s.unit) B.text('_axis', x0 - 6, top - 14, [str(s.unit, 24)], { size: 17, fill: 'mute', anchor: 'start' });
};

/* scatter: points [{x, y, g}] in data units; centroids drawn per beat; kmeans {k, init:[[x,y]…]} → code runs Lloyd's
   algorithm and beat.iter = i shows centroids and assignments after i updates (0 = initial). line {m, c} draws y = mx + c. */
K.scatter = (s, B) => {
  const pts = arr(s.points).map(p => (Array.isArray(p) ? { x: +p[0], y: +p[1] } : p && { x: parseNum(p.x), y: parseNum(p.y), g: p.g })).filter(p => p && isFinite(p.x) && isFinite(p.y)).slice(0, 60);
  if (pts.length < 2 && !arr(s.ellipses).length) { B.issue('scatter: fewer than 2 points'); return; }
  const km = s.kmeans && arr(s.kmeans.init).length ? arr(s.kmeans.init).map(c => [parseNum(c[0]), parseNum(c[1])]).filter(c => isFinite(c[0]) && isFinite(c[1])).slice(0, 5) : null;
  const el2 = arr(s.ellipses).filter(e => e && [e.cx, e.cy, e.sx, e.sy].every(v => isFinite(parseNum(v))));
  const xsAll = pts.map(p => p.x).concat(km ? km.map(c => c[0]) : [], el2.flatMap(e => [parseNum(e.cx) - 2 * parseNum(e.sx), parseNum(e.cx) + 2 * parseNum(e.sx)])),
    ysAll = pts.map(p => p.y).concat(km ? km.map(c => c[1]) : [], el2.flatMap(e => [parseNum(e.cy) - 2 * parseNum(e.sy), parseNum(e.cy) + 2 * parseNum(e.sy)]));
  let xmin = Math.min(...xsAll), xmax = Math.max(...xsAll), ymin = Math.min(...ysAll), ymax = Math.max(...ysAll);
  const px = (xmax - xmin) * 0.08 || 1, py = (ymax - ymin) * 0.1 || 1; xmin -= px; xmax += px; ymin -= py; ymax += py;
  const L = 110, R = W - (km ? 260 : 80), T = 24, Bt = H - 60;
  const X = v => L + ((v - xmin) / (xmax - xmin)) * (R - L), Y = v => Bt - ((v - ymin) / (ymax - ymin)) * (Bt - T);
  B.line('_axis', L, Bt, R, Bt, { stroke: 'ink', sw: 1.8 }); B.line('_axis', L, T, L, Bt, { stroke: 'ink', sw: 1.8 });
  B.text('_axis', (L + R) / 2, Bt + 36, [str(s.xLabel, 30) || 'x'], { size: 18, fill: 'mute', weight: 600 });
  B.text('_axis', L + 10, T + 4, [str(s.yLabel, 16) || 'y'], { size: 17, fill: 'mute', weight: 600, anchor: 'start' });
  for (const v of [xmin + px, xmax - px]) B.text('_axis', X(v), Bt + 14, [fmt(v, 2)], { size: 14, fill: 'mute', noCheck: true });
  const beats = arr(s.beats);
  let steps = null;
  if (km) {
    // Lloyd's iterations, computed here: steps[i] = {centroids, assign}
    steps = [];
    let cents = km.map(c => c.slice());
    const assign = cs => pts.map(p => { let best = 0, bd = Infinity; cs.forEach((c, j) => { const d = (p.x - c[0]) ** 2 + (p.y - c[1]) ** 2; if (d < bd - 1e-12) { bd = d; best = j; } }); return best; });
    for (let it = 0; it <= 8; it++) {
      const a = assign(cents);
      steps.push({ cents: cents.map(c => c.slice()), assign: a });
      const next = cents.map((c, j) => { const mine = pts.filter((_, i) => a[i] === j); return mine.length ? [mine.reduce((t, p) => t + p.x, 0) / mine.length, mine.reduce((t, p) => t + p.y, 0) / mine.length] : c; });
      if (next.every((c, j) => Math.abs(c[0] - cents[j][0]) < 1e-9 && Math.abs(c[1] - cents[j][1]) < 1e-9)) break;
      cents = next;
    }
    for (const st of steps) for (const c of st.cents) { B.num(fmt(c[0], 2)); B.num(fmt(c[1], 2)); }
  }
  let iter = 0;
  const iterAt = beats.map(b => { if (b && b.iter != null && isFinite(+b.iter)) iter = Math.max(0, Math.min(steps ? steps.length - 1 : 0, Math.round(+b.iter))); return iter; });
  pts.forEach((p, i) => {
    const st = steps ? iterAt.map(k => ({ fill: GROUPS[steps[Math.max(0, k)].assign[i] % 5] })) : null;
    const g = p.g != null ? GROUPS[Math.abs(parseInt(String(p.g).replace(/\D/g, '') || '0', 10)) % 5] : 'ink';
    B.circle('_pts', X(p.x), Y(p.y), 7, { fill: steps ? 'mute' : g, stroke: 'bg', sw: 1.6, st: st && beats.some(b => b && b.iter != null) ? st : null });
  });
  if (steps) {
    const K0 = steps[0].cents.length;
    for (let j = 0; j < K0; j++) {
      const tf = iterAt.map(k => [X(steps[k].cents[j][0]), Y(steps[k].cents[j][1])]);
      B.own('centroids');
      B.circle('centroids', 0, 0, 13, { fill: GROUPS[j % 5], stroke: 'ink', sw: 2.4, tf: tf.length ? tf : [[X(steps[0].cents[j][0]), Y(steps[0].cents[j][1])]], role: 'centroid' });
    }
    const it = B.text('centroids', W - 130, 80, ['step 0'], { size: 22, weight: 700, fill: 'ink', noCheck: true, txt: iterAt.map(k => k === 0 ? 'start' : 'update ' + k) });
    void it;
    const done = B.text('centroids', W - 130, 116, [''], { size: 17, fill: 'mute', noCheck: true, txt: iterAt.map(k => (k === steps.length - 1 && k > 0 ? 'no change: done' : '')) });
    void done;
  }
  // covariance ellipses (Gaussian components, 2 standard deviations): {id, cx, cy, sx, sy, rho}
  arr(s.ellipses).slice(0, 4).forEach((e, j) => {
    const id = ID.test(e && e.id || '') ? e.id : 'g' + (j + 1); B.own(id);
    const cx = parseNum(e.cx), cy = parseNum(e.cy), sx = parseNum(e.sx), sy = parseNum(e.sy), rho = isFinite(parseNum(e.rho)) ? Math.max(-0.99, Math.min(0.99, parseNum(e.rho))) : 0;
    if (![cx, cy, sx, sy].every(isFinite) || sx <= 0 || sy <= 0) { B.issue(`scatter: ellipse ${j + 1} needs numbers cx, cy, sx > 0, sy > 0`); return; }
    const a = sx * sx, b = rho * sx * sy, c = sy * sy, tr = (a + c) / 2, det = Math.sqrt(((a - c) / 2) ** 2 + b * b), l1 = tr + det, l2 = tr - det;
    const th = Math.atan2(l1 - a, b || 1e-12) * (b ? 1 : 0) + (b ? 0 : (a >= c ? 0 : Math.PI / 2));
    let d = '';
    for (let k = 0; k <= 64; k++) { const t = (2 * Math.PI * k) / 64, u = 2 * Math.sqrt(l1) * Math.cos(t), v = 2 * Math.sqrt(Math.max(0, l2)) * Math.sin(t); const x = cx + u * Math.cos(th) - v * Math.sin(th), y = cy + u * Math.sin(th) + v * Math.cos(th); d += (k ? 'L' : 'M') + X(x).toFixed(1) + ' ' + Y(y).toFixed(1); }
    const tone = TONE[e.tone] || GROUPS[j % 5];
    B.path(id, d + 'Z', { stroke: tone, sw: 2.6, fill: 'none', hlStroke: 'accent' });
    B.circle(id, X(cx), Y(cy), 6, { fill: tone, stroke: 'bg', sw: 2 });
    if (e.label) B.text(id, X(cx) + 10, Y(cy) - 16, [str(e.label, 20)], { size: 17, fill: tone, weight: 700, anchor: 'start' });
  });
  if (s.line && isFinite(parseNum(s.line.m)) && isFinite(parseNum(s.line.c))) {
    const m = parseNum(s.line.m), c = parseNum(s.line.c);
    // clipped to the plotted box, so a steep line never runs past the axes
    let xa = xmin, xb = xmax;
    if (m) { const xl = (ymin - c) / m, xh = (ymax - c) / m; xa = Math.max(xa, Math.min(xl, xh)); xb = Math.min(xb, Math.max(xl, xh)); }
    B.own('line'); if (xb > xa) B.line('line', X(xa), Y(m * xa + c), X(xb), Y(m * xb + c), { stroke: 'accent', sw: 3 });
  }
};

/* calc: worked lines [{id, left, expr, result}]; code checks result against expr (numbers, + − × ÷ ^, brackets).
   The expression is SHOWN with × and ÷ for * and / (a student reads "0.1 × 10", not "0.1 * 10"); it is evaluated
   exactly as written. */
const showOps = (e) => String(e).replace(/\s*\*\s*/g, ' × ').replace(/\s*\/\s*/g, ' ÷ ');
function evalExpr(src) {
  const s = String(src).replace(/[×·]/g, '*').replace(/÷/g, '/').replace(/[−–]/g, '-').replace(/\s+/g, '');
  if (!/^(?:[\d.+\-*/^()%]|sqrt|exp|ln|log)+$/.test(s) || s.length > 120) return NaN;
  let i = 0;
  const peek = () => s[i];
  function num() { const m = /^\d*\.?\d+(?:e[+-]?\d+)?%?/.exec(s.slice(i)); if (!m) throw 0; i += m[0].length; return m[0].endsWith('%') ? parseFloat(m[0]) / 100 : parseFloat(m[0]); }
  const FN = { sqrt: Math.sqrt, exp: Math.exp, ln: Math.log, log: Math.log };
  function atom() { const fm = /^(sqrt|exp|ln|log)\(/.exec(s.slice(i)); if (fm) { i += fm[1].length; return FN[fm[1]](atom()); } if (peek() === '(') { i++; const v = add(); if (peek() !== ')') throw 0; i++; return v; } if (peek() === '-') { i++; return -atom(); } return num(); }
  function pow() { const b = atom(); if (peek() === '^') { i++; return b ** unaryPow(); } return b; }
  function unaryPow() { if (peek() === '-') { i++; return -pow(); } return pow(); }
  function mul() { let v = unaryPow(); while (peek() === '*' || peek() === '/') { const o = s[i++]; const r = unaryPow(); v = o === '*' ? v * r : v / r; } return v; }
  function add() { let v = mul(); while (peek() === '+' || peek() === '-') { const o = s[i++]; const r = mul(); v = o === '+' ? v + r : v - r; } return v; }
  try { const v = add(); return i === s.length ? v : NaN; } catch { return NaN; }
}
/* y = f(x) (and z = f(x, y)) from a short formula: numbers, x, y, + − × ÷ ^, brackets, exp log ln sqrt abs sin cos
   tan tanh sigmoid relu min max, pi, e. Parsed into a closure; nothing is evaluated as code. null if not valid. */
const FN = { exp: Math.exp, log: Math.log, ln: Math.log, sqrt: Math.sqrt, abs: Math.abs, sin: Math.sin, cos: Math.cos, tan: Math.tan, tanh: Math.tanh,
  sigmoid: v => 1 / (1 + Math.exp(-v)), relu: v => Math.max(0, v), min: Math.min, max: Math.max };
function compileFn(src, vars = ['x']) {
  const s = String(src || '').replace(/[×·]/g, '*').replace(/÷/g, '/').replace(/[−–]/g, '-').replace(/\*\*/g, '^').replace(/π/g, 'pi').replace(/\s+/g, '');
  if (!s || s.length > 120 || !/^[\w.+\-*/^(),]+$/.test(s)) return null;
  let i = 0;
  const peek = () => s[i];
  function num() { const m = /^\d*\.?\d+(?:e[+-]?\d+)?/.exec(s.slice(i)); if (!m) throw 0; i += m[0].length; const v = parseFloat(m[0]); return () => v; }
  function atom() {
    if (peek() === '(') { i++; const v = add(); if (peek() !== ')') throw 0; i++; return v; }
    if (peek() === '-') { i++; const a = pow(); return (e) => -a(e); }
    const m = /^[a-z]+/i.exec(s.slice(i));
    if (m) {
      const id = m[0].toLowerCase(); i += m[0].length;
      if (vars.includes(id)) return (e) => e[id];
      if (id === 'pi') return () => Math.PI;
      if (id === 'e') return () => Math.E;
      if (FN[id] && peek() === '(') { i++; const args = [add()]; while (peek() === ',') { i++; args.push(add()); } if (peek() !== ')') throw 0; i++; const f = FN[id]; return (e) => f(...args.map(a => a(e))); }
      throw 0;
    }
    return num();
  }
  function pow() { const b = atom(); if (peek() === '^') { i++; const x = pow(); return (e) => b(e) ** x(e); } return b; }
  function mul() { let v = pow(); while (peek() === '*' || peek() === '/' || (peek() && /[a-z(]/i.test(peek()))) { const o = peek() === '*' || peek() === '/' ? s[i++] : '*'; const a = v, b = pow(); v = o === '*' ? (e) => a(e) * b(e) : (e) => a(e) / b(e); } return v; }
  function add() { let v = mul(); while (peek() === '+' || peek() === '-') { const o = s[i++]; const a = v, b = mul(); v = o === '+' ? (e) => a(e) + b(e) : (e) => a(e) - b(e); } return v; }
  try { const f = add(); if (i !== s.length) return null; return f; } catch { return null; }
}

export { showOps, evalExpr, FN, compileFn };
