//building blocks shared by the cycle and flow layouts: node boxes sized to their text, edges with arrowheads on the
//box border, label pills, and a final pass that keeps everything inside the figure
import { arrowHead, boundsOf, cubicAt, cubicPath, cubicSamples, cubicTangent, along, grow, type Pt, type Rect } from "./geom";
import { fitText, type Fitted, type Measure } from "./text";
import { placeLabels, type LabelReq } from "./labels";
import type { MergedEdge } from "./edges";
import type { EdgeGeo, GNode, NodeBox, Seg } from "./types";

export interface NodeStyle {
  maxW: number;
  minW: number;
  minH: number;
  px: number;
  minPx: number;
  padX: number;
  padY: number;
  iconS: number;
  measure: Measure;
}

export interface NodeSize {
  w: number;
  h: number;
  text: Fitted;
  hasIcon: boolean;
}

//fit each label into the widest box allowed, then give every node the same size (the biggest needed)
export function sizeNodes(nodes: GNode[], st: NodeStyle): NodeSize[] {
  const sizes: NodeSize[] = [];
  let w = st.minW;
  let h = st.minH;
  for (const n of nodes) {
    const hasIcon = !!n.icon;
    const iconRoom = hasIcon ? st.iconS + 6 : 0;
    const textMax = Math.max(24, st.maxW - 2 * st.padX - iconRoom);
    const text = fitText(n.label, { maxWidth: textMax, px: st.px, minPx: st.minPx, maxLines: 3, bold: true, measure: st.measure });
    const needW = Math.ceil(text.width + 2 * st.padX + iconRoom + 2);
    const needH = Math.ceil(Math.max(text.height, hasIcon ? st.iconS : 0) + 2 * st.padY);
    w = Math.max(w, Math.min(st.maxW, needW));
    h = Math.max(h, needH);
    sizes.push({ w: needW, h: needH, text, hasIcon });
  }
  const out: NodeSize[] = [];
  for (const s of sizes) {
    out.push({ w: Math.max(w, Math.min(st.maxW, s.w)), h, text: s.text, hasIcon: s.hasIcon });
  }
  return out;
}

//put a sized node at a centre point
export function placeNode(n: GNode, index: number, size: NodeSize, c: Pt, st: NodeStyle): NodeBox {
  const rect: Rect = { x: c.x - size.w / 2, y: c.y - size.h / 2, w: size.w, h: size.h };
  const iconRoom = size.hasIcon ? st.iconS + 6 : 0;
  const textW = rect.w - 2 * st.padX - iconRoom;
  const textRect: Rect = { x: rect.x + st.padX + iconRoom, y: c.y - size.text.height / 2, w: textW, h: size.text.height };
  let icon: Rect | null = null;
  if (size.hasIcon) {
    icon = { x: rect.x + st.padX, y: c.y - st.iconS / 2, w: st.iconS, h: st.iconS };
  }
  return { id: n.id, label: n.label, index, rect, textRect, text: size.text, icon };
}

export function moveNode(b: NodeBox, dx: number, dy: number): NodeBox {
  const shift = (r: Rect) => ({ x: r.x + dx, y: r.y + dy, w: r.w, h: r.h });
  return { ...b, rect: shift(b.rect), textRect: shift(b.textRect), icon: b.icon ? shift(b.icon) : null };
}

export interface EdgeStyle {
  px: number;
  minPx: number;
  maxW: number;
  bold: boolean;
  head: number;
  measure: Measure;
}

//an edge from its four curve points: the last point is the arrow tip on the target border, and the drawn line stops
//at the base of the arrowhead so the tip stays sharp
export function edgePath(segs: Seg[], headLen: number): string {
  const parts: string[] = [];
  segs.forEach((q, i) => {
    let end = q[3];
    if (i === segs.length - 1) {
      const dir = cubicTangent(q[0], q[1], q[2], q[3], 1);
      end = along(q[3], dir, -headLen * 0.6);
    }
    const piece = cubicPath(q[0], q[1], q[2], end);
    parts.push(i === 0 ? piece : piece.replace(/^M[^C]*/, ""));
  });
  return parts.join(" ");
}

//an edge from its cubic pieces: the end of the last piece is the arrow tip on the target border, and the drawn line
//stops at the base of the arrowhead so the tip stays sharp
export function makeEdge(m: MergedEdge, segs: Seg[], st: EdgeStyle, flags: { chord: boolean; back: boolean }): EdgeGeo {
  const last = segs[segs.length - 1];
  const tip = last[3];
  const dir = cubicTangent(last[0], last[1], last[2], last[3], 1);
  const base = along(tip, dir, -st.head);
  const head = arrowHead(tip, base, st.head, st.head * 0.55);
  const d = edgePath(segs, st.head);
  let text: Fitted | null = null;
  if (m.label) {
    text = fitText(m.label, { maxWidth: st.maxW, px: st.px, minPx: st.minPx, maxLines: 2, bold: st.bold, measure: st.measure });
  }
  const p = segs[Math.floor((segs.length - 1) / 2)];
  return { from: m.from, to: m.to, d, segs, p, tip, head, headLen: st.head, label: m.label, title: m.title, text, labelRect: null, dropped: false, chord: flags.chord, back: flags.back };
}

export function moveEdge(e: EdgeGeo, dx: number, dy: number): EdgeGeo {
  const mv = (q: Pt) => ({ x: q.x + dx, y: q.y + dy });
  const segs: Seg[] = [];
  let p = e.p;
  for (const q of e.segs) {
    const moved: Seg = [mv(q[0]), mv(q[1]), mv(q[2]), mv(q[3])];
    if (q === e.p) {
      p = moved;
    }
    segs.push(moved);
  }
  const head: Pt[] = [];
  for (const q of e.head) {
    head.push(mv(q));
  }
  return { ...e, segs, p, tip: mv(e.tip), head, d: edgePath(segs, e.headLen) };
}

//the box that holds every node, curve and arrowhead
export function extent(boxes: NodeBox[], edges: EdgeGeo[]): Rect {
  const pts: Pt[] = [];
  for (const b of boxes) {
    pts.push({ x: b.rect.x, y: b.rect.y }, { x: b.rect.x + b.rect.w, y: b.rect.y + b.rect.h });
  }
  for (const e of edges) {
    for (const q of e.segs) {
      pts.push(...cubicSamples(q[0], q[1], q[2], q[3], 20));
    }
    pts.push(...e.head);
  }
  return boundsOf(pts);
}

export interface Shifted {
  boxes: NodeBox[];
  edges: EdgeGeo[];
  height: number;
}

//shift the drawing down when it pokes above the top and grow the height so nothing is cut at the bottom
export function fitHeight(boxes: NodeBox[], edges: EdgeGeo[], height: number, margin: number): Shifted {
  const ex = extent(boxes, edges);
  let dy = 0;
  if (ex.y < margin) {
    dy = margin - ex.y;
  }
  const outBoxes: NodeBox[] = [];
  const outEdges: EdgeGeo[] = [];
  for (const b of boxes) {
    outBoxes.push(dy ? moveNode(b, 0, dy) : b);
  }
  for (const e of edges) {
    outEdges.push(dy ? moveEdge(e, 0, dy) : e);
  }
  const h = Math.max(height + dy, ex.y + ex.h + dy + margin);
  return { boxes: outBoxes, edges: outEdges, height: Math.ceil(h) };
}

//place every label pill: at the middle of its curve, pushed across the edge (towards normalOf) off boxes and labels
export function placeEdgeLabels(edges: EdgeGeo[], boxes: NodeBox[], bounds: Rect, pad: { x: number; y: number }, normalOf: (e: EdgeGeo) => Pt): EdgeGeo[] {
  const reqs: LabelReq[] = [];
  const which: number[] = [];
  edges.forEach((e, i) => {
    if (!e.text) {
      return;
    }
    const mid = cubicAt(e.p[0], e.p[1], e.p[2], e.p[3], 0.5);
    const tangent = cubicTangent(e.p[0], e.p[1], e.p[2], e.p[3], 0.5);
    reqs.push({ anchor: mid, normal: normalOf(e), tangent, w: e.text.width + 2 * pad.x, h: e.text.height + 2 * pad.y });
    which.push(i);
  });
  const obstacles: Rect[] = [];
  for (const b of boxes) {
    obstacles.push(grow(b.rect, 1));
  }
  //a label never hides an arrow tip
  for (const e of edges) {
    obstacles.push(grow(boundsOf(e.head), 1));
  }
  const placed = placeLabels(reqs, obstacles, bounds, { maxShift: Math.max(48, bounds.h * 0.12) });
  const out = edges.slice();
  placed.forEach((p, j) => {
    const i = which[j];
    out[i] = { ...out[i], labelRect: p.dropped ? null : p.rect, dropped: p.dropped };
  });
  return out;
}
