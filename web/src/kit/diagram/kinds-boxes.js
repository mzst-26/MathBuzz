// @ts-nocheck
//diagram kinds drawn as boxes: flow, canvas, table and compare (split out of diagram.js, the Study Hub port; code unchanged)
import { H, ICONS, ID, K, W, arr, edge, fit, nodeBox, own, str, tw } from './core.js';
/* flow: boxes and arrows. layout loop (2–6 nodes around a loop), row, col, grid (node.at = [col,row]). groups put a
   labelled frame round some nodes (e.g. agent = policy + learning). beat.token = edge id: a dot travels that arrow. */
K.flow = (s, B) => {
  const nodes = arr(s.nodes).filter(n => n && ID.test(n.id)).slice(0, 8);
  const ids = new Set(nodes.map(n => n.id));
  const groups = arr(s.groups).filter(g => g && ID.test(g.id) && arr(g.nodes).some(x => ids.has(x))).slice(0, 3);
  let layout = ['loop', 'row', 'col', 'grid'].includes(s.layout) ? s.layout : (nodes.some(n => Array.isArray(n.at)) ? 'grid' : nodes.length <= 4 ? 'loop' : 'row');
  if (layout === 'loop' && nodes.length < 2) layout = 'row';
  if (!nodes.length) { B.issue('flow: no nodes'); return; }
  const pos = {}, n = nodes.length;
  let maxw = 260;
  if (layout === 'row') {
    maxw = Math.min(260, (W - 60 - (n - 1) * 80) / n);
    nodes.forEach((nd, i) => { pos[nd.id] = [30 + maxw / 2 + i * (maxw + 80), H / 2]; });
  } else if (layout === 'col') {
    nodes.forEach((nd, i) => { pos[nd.id] = [W / 2, 50 + (i + 0.5) * ((H - 100) / n)]; });
    if (n > 4) B.issue('flow col: more than 4 nodes do not fit vertically (use row or grid)');
  } else if (layout === 'grid') {
    const cs = nodes.map(nd => (Array.isArray(nd.at) ? nd.at : [0, 0]).map(v => Math.max(0, Math.min(3, Math.round(+v || 0)))));
    const nc = Math.max(...cs.map(c => c[0])) + 1, nr = Math.max(...cs.map(c => c[1])) + 1;
    const cw = (W - 40) / nc, ch = (H - 40) / nr;
    maxw = Math.min(270, cw - 70);
    nodes.forEach((nd, i) => { pos[nd.id] = [20 + (cs[i][0] + 0.5) * cw, 20 + (cs[i][1] + 0.5) * ch]; });
    const seen = {}; cs.forEach((c, i) => { const k = c.join(','); if (seen[k]) B.issue(`flow: nodes "${seen[k]}" and "${nodes[i].id}" share the cell at ${k}`); seen[k] = nodes[i].id; });
  } else if (n === 2) {
    pos[nodes[0].id] = [W / 2, 82]; pos[nodes[1].id] = [W / 2, H - 82];
  } else {
    const rx = W * 0.34, ry = H * 0.33;
    nodes.forEach((nd, i) => { const a = -Math.PI / 2 + (2 * Math.PI * i) / n; pos[nd.id] = [W / 2 + rx * Math.cos(a), H / 2 + ry * Math.sin(a) + 6]; });
    maxw = n > 4 ? 200 : 230;
  }
  // groups first (behind), sized after the boxes are known
  const boxes = {};
  const grpItems = groups.map(g => { const r = B.rect(g.id, 0, 0, 0, 0, { fill: 'bg2', stroke: 'line2', sw: 1.6, rx: 16, dash: '6 5', hlStroke: 'accent' }); B.own(g.id); return { g, r }; });
  for (const nd of nodes) { B.own(nd.id); boxes[nd.id] = nodeBox(B, nd.id, str(nd.label, 60) || nd.id, str(nd.sub, 80), pos[nd.id][0], pos[nd.id][1], maxw, { icon: nd.icon }); }
  for (const { g, r } of grpItems) {
    const mb = arr(g.nodes).filter(x => boxes[x]).map(x => boxes[x]);
    const x0 = Math.min(...mb.map(b => b.x)) - 24, y0 = Math.min(...mb.map(b => b.y)) - 42, x1 = Math.max(...mb.map(b => b.x + b.w)) + 24, y1 = Math.max(...mb.map(b => b.y + b.h)) + 20;
    Object.assign(r, { x: Math.max(4, x0), y: Math.max(4, y0), w: Math.min(W - 4, x1) - Math.max(4, x0), h: Math.min(H - 4, y1) - Math.max(4, y0) });
    B.text(g.id, r.x + 16, r.y + 18, [str(g.label, 40) || g.id], { size: 18, anchor: 'start', weight: 700, fill: 'mute', hlFill: 'accent' });
    for (const x of arr(g.nodes)) if (ids.has(x)) B.own(x, null);   // a group shown in a beat reveals its nodes
    B.groupOf = B.groupOf || {}; for (const x of arr(g.nodes)) if (ids.has(x)) B.groupOf[x] = g.id;
  }
  const edges = arr(s.edges).filter(e => e && ids.has(e.from) && ids.has(e.to) && e.from !== e.to).slice(0, 10);
  const pairCount = {}, dirCount = {}, dirTotal = {};
  for (const e of edges) dirTotal[e.from + '>' + e.to] = (dirTotal[e.from + '>' + e.to] || 0) + 1;
  const geomOf = {};
  edges.forEach((e, i) => {
    const eid = ID.test(e.id || '') ? e.id : 'e' + (i + 1);
    e._id = eid;
    const key = [e.from, e.to].sort().join('|');
    const k = pairCount[key] = (pairCount[key] || 0) + 1;
    let bend = 0, labelIn = false;
    const dk = e.from + '>' + e.to, di = dirCount[dk] = (dirCount[dk] || 0) + 1;
    const back = edges.some((x, j) => j !== i && x.from === e.to && x.to === e.from);
    if (layout === 'loop') {
      if (n === 2) { bend = -(165 + 100 * (di - 1)); labelIn = di < dirTotal[dk]; }   // A→B down the right, B→A up the left; inner arcs label inwards
      else { const ia = nodes.findIndex(x => x.id === e.from), ib = nodes.findIndex(x => x.id === e.to); bend = (ib - ia + n) % n === 1 ? -60 : 0; }
    } else if (back || k > 1) bend = (k % 2 ? 1 : -1) * 34 * Math.ceil(k / 2);
    B.own(eid, null, [e.from, e.to]);
    geomOf[eid] = edge(B, eid, boxes[e.from], boxes[e.to], { bend, labelIn, label: str(e.label, 50), labelW: layout === 'loop' && n === 2 ? 200 : 180 });
  });
  // tokens: one dot per beat that names an edge
  const beats = arr(s.beats), along = beats.map(b => (b && geomOf[b.token] !== undefined ? geomOf[b.token] : null));
  if (along.some(x => x !== null)) B.circle('_token', 0, 0, 10, { fill: 'accent', along, role: 'token' });
  beats.forEach((b, i) => { if (b && b.token && geomOf[b.token] === undefined) B.issue(`beat ${i + 1}: token "${b.token}" is not an edge id`); });
};

/* canvas: a free illustration on an 8 × 5 grid. elements [{id, type: icon|box|circle|zone|text|number, at:[col,row],
   w, h (cells), icon, label, sub, tone}], arrows [{id, from, to, label, dashed, bend}]; beat.move = [{id, to:[col,row]}]
   slides an element (and everything drawn for it) to another cell; beat.token = arrow id sends a dot along it. */
const TONE = Object.assign(Object.create(null), { accent: 'accent', teal: 'teal', slate: 'acc', green: 'green', red: 'red', ink: 'ink', mute: 'mute', gold: 'c5', plum: 'c3' });
K.canvas = (s, B) => {
  const CW = W / 8, CH = H / 5;
  const els = arr(s.elements).filter(e => e && ID.test(e.id || '')).slice(0, 16);
  if (!els.length) { B.issue('canvas: no elements'); return; }
  const cellOf = (at, w, h) => {
    const c = Math.max(0, Math.min(7, Math.round(+(at && at[0]) || 0))), r = Math.max(0, Math.min(4, Math.round(+(at && at[1]) || 0)));
    const ww = Math.max(1, Math.min(8 - c, Math.round(+w || 1))), hh = Math.max(1, Math.min(5 - r, Math.round(+h || 1)));
    return { c, r, w: ww, h: hh, x: c * CW, y: r * CH, W: ww * CW, H: hh * CH, cx: (c + ww / 2) * CW, cy: (r + hh / 2) * CH };
  };
  const boxes = {}, start = {};
  const order = els.slice().sort((a, b) => (a.type === 'zone' ? 0 : 1) - (b.type === 'zone' ? 0 : 1));
  for (const e of order) {
    const g = cellOf(e.at, e.w, e.h), id = e.id, tone = TONE[e.tone] || (e.type === 'zone' ? 'mute' : 'ink');
    B.own(id); start[id] = g;
    const first = B.items.length;
    const label = str(e.label, 90), sub = str(e.sub, 90);
    if (e.type === 'zone') {
      B.rect(id, g.x + 6, g.y + 6, g.W - 12, g.H - 12, { fill: 'bg2', stroke: 'line2', sw: 1.6, rx: 16, dash: '6 5', hlStroke: 'accent', hlFill: 'hl' });
      if (label) B.text(id, g.x + 22, g.y + 26, [label], { size: 18, anchor: 'start', weight: 700, fill: tone === 'ink' ? 'mute' : tone, noCheck: false });
      boxes[id] = { x: g.x + 6, y: g.y + 6, w: g.W - 12, h: g.H - 12, zone: true };
    } else if (e.type === 'icon') {
      const size = Math.min(92, Math.max(40, Math.min(g.W, g.H) * (label ? 0.58 : 0.78)));
      const iy = label ? g.cy - size * 0.28 : g.cy;
      B.circle(id, g.cx, iy, size * 0.62, { fill: 'bg', stroke: 'none', sw: 0, hlFill: 'hl' });
      B.icon(id, e.icon, g.cx, iy, size, { stroke: tone === 'ink' ? 'ink' : tone });
      let yb = iy + size * 0.62 + 4;   // MathBuzz: the label starts under the circle, not across its edge (DEF-10)
      if (label) { const f = fit(label, g.W - 10, 20, 14, 2); B.text(id, g.cx, yb + f.lines.length * f.size * 0.61, f.lines, { size: f.size, weight: 650, fill: 'ink', hlFill: 'accent' }); yb += f.lines.length * f.size * 1.22; if (f.cut) B.issue(`canvas "${id}": label too long`); }
      if (sub) { const f = fit(sub, g.W - 10, 16, 13, 2); B.text(id, g.cx, yb + 2 + f.lines.length * f.size * 0.61, f.lines, { size: f.size, fill: 'mute' }); }
      boxes[id] = { x: g.cx - size * 0.62, y: iy - size * 0.62, w: size * 1.24, h: size * 1.24 + (label ? 34 : 0) };
    } else if (e.type === 'box' || e.type === 'circle') {
      const pad = 12, bw = g.W - pad * 2, bh = Math.min(g.H - pad * 2, e.type === 'circle' ? g.W - pad * 2 : g.H);
      const ic = e.icon && ICONS[e.icon] ? e.icon : null;
      if (e.type === 'circle') { const r = Math.min(bw, g.H - pad * 2) / 2; B.circle(id, g.cx, g.cy, r, { fill: 'bg', stroke: tone, sw: 2.4, hlFill: 'hl', hlStroke: 'accent' }); boxes[id] = { x: g.cx - r, y: g.cy - r, w: 2 * r, h: 2 * r }; }
      else { B.rect(id, g.x + pad, g.y + pad, bw, g.H - pad * 2, { fill: 'bg', stroke: tone, sw: 2.2, rx: 12, hlFill: 'hl', hlStroke: 'accent' }); boxes[id] = { x: g.x + pad, y: g.y + pad, w: bw, h: g.H - pad * 2 }; }
      const inner = (boxes[id].w) - 20 - (ic ? 38 : 0);
      const big = g.H >= 180 && e.type !== 'circle', f = fit(label || id, inner, big ? 27 : 22, 14, e.type === 'circle' ? 2 : 3), fs = sub ? fit(sub, inner, big ? 20 : 16, 13, big ? 3 : 2) : null;
      const th = f.lines.length * f.size * 1.22 + (fs ? fs.lines.length * fs.size * 1.25 + 4 : 0);
      const tx = g.cx + (ic ? 19 : 0);
      if (ic) B.icon(id, ic, boxes[id].x + 12 + 16, g.cy, 30, { stroke: tone === 'ink' ? 'accent' : tone });
      B.text(id, tx, g.cy - th / 2 + (f.lines.length * f.size * 1.22) / 2, f.lines, { size: f.size, weight: 650, fill: 'ink' });
      if (fs) B.text(id, tx, g.cy + th / 2 - (fs.lines.length * fs.size * 1.25) / 2, fs.lines, { size: fs.size, fill: 'mute', lh: Math.round(fs.size * 1.25) });
      if (f.cut) B.issue(`canvas "${id}": label too long for its box (make the box wider or the label shorter)`);
    } else if (e.type === 'art') {   // a picture from the art library (embedded in spec._art by the forge)
      const key = (e.style === '3d' ? '3d:' : 'flat:') + str(e.art, 48), alt = 'flat:' + str(e.art, 48);
      const k2 = own(B.artLib, key) ? key : own(B.artLib, alt) ? alt : null;
      const size = Math.min(150, Math.max(44, Math.min(g.W, g.H) * (sub ? 0.5 : label ? 0.66 : 0.86)));
      const iy = sub ? g.cy - 30 : label ? g.cy - 14 : g.cy;
      if (k2) B.add({ k: 'art', own: id, key: k2, x: g.cx - size / 2, y: iy - size / 2, size, box: { x: g.cx - size / 2, y: iy - size / 2, w: size, h: size } });
      else { B.issue(`canvas "${id}": picture "${str(e.art, 30)}" was not found`); B.circle(id, g.cx, iy, size * 0.4, { fill: 'panel', stroke: 'line2', sw: 2 }); }
      let yb = iy + size / 2 + 6;
      if (label) { const f = fit(label, g.W - 10, 20, 14, 2); B.text(id, g.cx, yb + f.lines.length * f.size * 0.61, f.lines, { size: f.size, weight: 650, fill: 'ink', hlFill: 'accent' }); yb += f.lines.length * f.size * 1.22; if (f.cut) B.issue(`canvas "${id}": label too long`); }
      if (sub) { const f = fit(sub, g.W - 10, 17, 13, 2); B.text(id, g.cx, yb + 2 + f.lines.length * f.size * 0.61, f.lines, { size: f.size, fill: 'mute' }); yb += f.lines.length * f.size * 1.25; if (f.cut) B.issue(`canvas "${id}": sub too long`); if (yb > g.y + g.H + 4) B.issue(`canvas "${id}": picture text runs past its cells (make it taller)`); }
      boxes[id] = { x: g.cx - size / 2, y: iy - size / 2, w: size, h: size + (label ? 30 : 0) };
    } else if (e.type === 'formula') {   // TeX typeset by MathJax in the forge (spec._tex), else plain text
      const tex = str(e.tex || e.label, 160), r = own(B.texLib, tex);
      if (r) {
        const maxW = g.W - 20, maxH = Math.min(g.H - 16, 110), sc = Math.min(maxW / r.w, maxH / r.h, 2.4);
        const w = r.w * sc, h = r.h * sc;
        B.add({ k: 'tex', own: id, key: tex, x: g.cx - w / 2, y: g.cy - h / 2, w, h, fill: 'ink', hlFill: 'accent', box: { x: g.cx - w / 2, y: g.cy - h / 2, w, h },
          area: { x: g.cx - maxW / 2, y: g.cy - maxH / 2, w: maxW, h: maxH } });   // MathBuzz: the area KaTeX may fill (see SceneView)
      } else if (B.texBad.includes(tex)) B.text(id, g.cx, g.cy, ['(formula not shown)'], { size: 18, fill: 'mute' });   // MathBuzz: refused TeX is never drawn raw
      else B.text(id, g.cx, g.cy, fit(tex, g.W - 16, 28, 14, 2).lines, { size: 28, font: 'math', fill: 'ink', hlFill: 'accent' });
      if (sub) B.text(id, g.cx, g.y + g.H - 14, fit(sub, g.W - 10, 16, 12, 1).lines, { size: 16, fill: 'mute' });
      boxes[id] = { x: g.x + 8, y: g.y + 8, w: g.W - 16, h: g.H - 16 };
    } else if (e.type === 'number') {
      const longest = [label || ''].concat(arr(e.steps).map(x => str(x, 24))).sort((a, b) => b.length - a.length)[0];
      const f = fit(longest, g.W - 10, Math.min(56, g.H * 0.6), 20, 1);
      if (f.cut) B.issue(`canvas "${id}": number too long for its cells`);
      const it = B.text(id, g.cx, g.cy - (sub ? 12 : 0), [label || ''], { size: f.size, weight: 750, font: 'math', fill: tone === 'ink' ? 'accent' : tone, hlFill: 'accent' });
      if (Array.isArray(e.steps) && e.steps.length) {   // the value changes per beat (a running mean, an estimate being updated)
        let cur = label || ''; it.txt = arr(s.beats).map((_, k) => { const v = e.steps[k]; if (v !== null && v !== undefined && String(v) !== '') cur = str(v, 24); return cur; });
        it.txt.forEach(t => B.num(t));
      }
      if (sub) B.text(id, g.cx, g.cy + f.size * 0.55 + 4, fit(sub, g.W - 10, 16, 13, 1).lines, { size: 16, fill: 'mute' });
      boxes[id] = { x: g.x + 10, y: g.y + 10, w: g.W - 20, h: g.H - 20 };
    } else {   // text
      const f = fit(label || '', g.W - 16, e.type === 'math' ? 30 : 21, 14, Math.max(1, g.h * 2));
      const it = B.text(id, g.cx, g.cy, f.lines, { size: f.size, font: e.type === 'math' ? 'math' : 'ui', weight: 600, fill: tone === 'ink' ? 'ink' : tone, hlFill: 'accent' });
      if (Array.isArray(e.steps) && e.steps.length && f.lines.length === 1) {
        let cur = label || ''; it.txt = arr(s.beats).map((_, k) => { const v = e.steps[k]; if (v !== null && v !== undefined && String(v) !== '') cur = str(v, 60); return cur; });
        for (const t of it.txt) if (tw(t, f.size) > g.W - 16) B.issue(`canvas "${id}": a step text is too long for its cells`);
      }
      if (f.cut) B.issue(`canvas "${id}": text too long for its cells`);
      boxes[id] = { x: g.x + 8, y: g.y + 8, w: g.W - 16, h: g.H - 16 };
    }
    for (let i = first; i < B.items.length; i++) B.items[i].elem = id;
  }
  // elements (not zones) must not share cells
  const solid = els.filter(e => e.type !== 'zone');
  for (let i = 0; i < solid.length; i++) for (let j = i + 1; j < solid.length; j++) {
    const a = start[solid[i].id], b = start[solid[j].id];
    if (a.c < b.c + b.w && b.c < a.c + a.w && a.r < b.r + b.h && b.r < a.r + a.h) B.issue(`canvas: "${solid[i].id}" and "${solid[j].id}" overlap (put them in different cells)`);
  }
  // moves: per-beat offset of every item of a moved element
  const beats = arr(s.beats), moved = new Set();
  const offs = {};
  els.forEach(e => { offs[e.id] = []; });
  beats.forEach((b, k) => {
    for (const m of arr(b && b.move)) {
      if (!m || !offs[m.id] || !Array.isArray(m.to)) { B.issue(`beat ${k + 1}: move of unknown element "${str(m && m.id, 20)}"`); continue; }
      const g0 = start[m.id], g1 = cellOf(m.to, g0.w, g0.h);
      offs[m.id][k] = [g1.cx - g0.cx, g1.cy - g0.cy]; moved.add(m.id);
    }
  });
  for (const id of moved) {
    const per = []; let cur = [0, 0];
    for (let k = 0; k < Math.max(1, beats.length); k++) { if (offs[id][k]) cur = offs[id][k]; per.push(cur); }
    for (const it of B.items) if (it.elem === id) it.off = per;
  }
  const arrows = arr(s.arrows).filter(a => a && boxes[a.from] && boxes[a.to] && a.from !== a.to).slice(0, 12);
  const geomOf = {};
  arrows.forEach((a, i) => {
    const aid = ID.test(a.id || '') ? a.id : 'a' + (i + 1);
    if (moved.has(a.from) || moved.has(a.to)) B.issue(`arrow "${aid}" is attached to an element that moves (arrows stay put: move a different element, or redraw)`);
    B.own(aid, null, [a.from, a.to]);
    const bend = Math.max(-3, Math.min(3, Math.round(+a.bend || 0))) * 36;
    geomOf[aid] = edge(B, aid, boxes[a.from], boxes[a.to], { bend, label: str(a.label, 40), labelW: 170, dash: a.dashed ? '7 6' : undefined, stroke: a.tone && TONE[a.tone] ? TONE[a.tone] : 'edge' });
  });
  arr(s.arrows).forEach((a, i) => { if (a && (!boxes[a.from] || !boxes[a.to])) B.issue(`arrow ${i + 1}: "${str(a.from, 16)}" → "${str(a.to, 16)}" are not element ids`); });
  const along = beats.map(b => (b && geomOf[b.token] !== undefined ? geomOf[b.token] : null));
  if (along.some(x => x !== null)) B.circle('_token', 0, 0, 10, { fill: 'accent', along, role: 'token' });
  beats.forEach((b, i) => { if (b && b.token && geomOf[b.token] === undefined) B.issue(`beat ${i + 1}: token "${b.token}" is not an arrow id`); });
};

/* table / compare: header row + up to 8 rows; ids: row id, "row.col" for a cell (col = column index from 1 or column id) */
function table(s, B, compare) {
  const cols = arr(s.columns).map(c => (typeof c === 'string' ? { label: c } : c || {})).slice(0, 6);
  const rows = arr(s.rows).filter(r => r && arr(r.cells).length).slice(0, 8);
  if (!rows.length) { B.issue((compare ? 'compare' : 'table') + ': no rows'); return; }
  const nc = Math.max(cols.length, ...rows.map(r => arr(r.cells).length + (compare ? 1 : 0)));
  const cell = (r, j) => (compare ? (j === 0 ? str(r.label, 50) : str(arr(r.cells)[j - 1], 90)) : str(arr(r.cells)[j], 80));
  const head = j => str(cols[j] && cols[j].label, 50);
  // column widths from content, then scaled to the width
  const size0 = rows.length > 6 ? 20 : 23;
  const want = [];
  for (let j = 0; j < nc; j++) want[j] = Math.max(tw(head(j), 19) + 30, ...rows.map(r => Math.min(compare && j ? 330 : 280, tw(cell(r, j), size0) + 34)), 70);
  const sum = want.reduce((a, b) => a + b, 0), scale = Math.min(1.25, (W - 40) / sum);
  const widths = want.map(w => w * scale), tot = widths.reduce((a, b) => a + b, 0), x0 = (W - tot) / 2;
  const xs = widths.map((_, j) => x0 + widths.slice(0, j).reduce((a, b) => a + b, 0));
  // row heights from wrapped text
  const fits = rows.map(r => Array.from({ length: nc }, (_, j) => fit(cell(r, j) || '', widths[j] - 26, size0, 15, compare && j ? 3 : 2)));
  const hh = 48, rh = fits.map(fr => Math.max(48, ...fr.map(f => f.lines.length * f.size * 1.22 + 22)));
  const totH = hh + rh.reduce((a, b) => a + b, 0), y0 = Math.max(6, (H - totH) / 2);
  if (totH > H - 8) B.issue(`${compare ? 'compare' : 'table'}: too much text for one frame (shorten cells or use fewer rows)`);
  // header
  for (let j = 0; j < nc; j++) {
    const cid = (cols[j] && ID.test(cols[j].id || '')) ? cols[j].id : 'c' + (j + 1);
    B.own(cid);
    if (!head(j)) continue;
    if (compare) B.rect(cid, xs[j] + 4, y0 + 3, widths[j] - 8, hh - 6, { fill: j ? 'panel' : 'none', stroke: 'none', sw: 0, rx: 8, hlFill: 'hl' });
    const f = fit(head(j), widths[j] - 20, 20, 14, 1);
    B.text(cid, xs[j] + (compare || j ? widths[j] / 2 : 14), y0 + hh / 2, f.lines, { size: f.size, weight: 700, fill: compare ? 'ink' : 'mute', anchor: compare || j ? 'middle' : 'start', hlFill: 'accent' });
  }
  B.line('_frame', x0, y0 + hh, x0 + tot, y0 + hh, { stroke: 'ink', sw: 1.6 });
  let y = y0 + hh;
  rows.forEach((r, i) => {
    const rid = ID.test(r.id || '') ? r.id : 'r' + (i + 1);
    B.own(rid);
    B.rect(rid, x0, y, tot, rh[i], { fill: 'none', stroke: 'none', sw: 0, rx: 4, hlFill: 'hl', role: 'rowbg' });
    for (let j = 0; j < nc; j++) {
      const cid = rid + '.' + ((cols[j] && ID.test(cols[j].id || '')) ? cols[j].id : (j + 1));
      B.own(cid, rid); B.own(rid + '.' + (j + 1), rid);
      const f = fits[i][j]; if (!f.lines.length || !f.lines[0]) continue;
      const numeric = /^[\s−\-+=.,\d/%()×·]+$/.test(cell(r, j));
      B.rect(cid, xs[j] + 3, y + 3, widths[j] - 6, rh[i] - 6, { fill: 'none', stroke: 'none', sw: 0, rx: 6, hlFill: 'hl', hlStroke: 'accent', role: 'cellbg' });
      B.text(cid, numeric || (compare && j) ? xs[j] + widths[j] / 2 : xs[j] + 14, y + rh[i] / 2, f.lines, { size: f.size, anchor: numeric || (compare && j) ? 'middle' : 'start',
        weight: compare && j === 0 ? 700 : 500, font: numeric ? 'math' : 'ui', fill: 'ink' });
      if (f.cut) B.issue(`${compare ? 'compare' : 'table'} row ${i + 1}: cell ${j + 1} too long (shorten it)`);
    }
    y += rh[i];
    B.line('_frame', x0, y, x0 + tot, y, { stroke: 'line', sw: 1.2 });
  });
  if (compare) for (let j = 1; j < nc; j++) B.line('_frame', xs[j], y0 + hh, xs[j], y, { stroke: 'line', sw: 1.2 });
}
K.table = (s, B) => table(s, B, false);
K.compare = (s, B) => table(s, B, true);

export { TONE, table };
