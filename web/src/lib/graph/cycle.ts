//the cycle figure: nodes round a loop, neighbours joined by short arcs, other pairs by straight chords inside
import { along, borderPoint, overlaps, unit, type Pt } from "./geom";
import { mergeEdges, type GEdge, type MergedEdge } from "./edges";
import { fitHeight, makeEdge, placeEdgeLabels, placeNode, sizeNodes, type EdgeStyle, type NodeStyle } from "./build";
import type { EdgeGeo, GNode, GraphLayout, LayoutInput, NodeBox } from "./types";

const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));

function labelMap(nodes: GNode[]): Map<string, string> {
  const m = new Map<string, string>();
  for (const n of nodes) {
    m.set(n.id, n.label);
  }
  return m;
}

function isNeighbour(a: number, b: number, n: number): boolean {
  const d = (b - a + n) % n;
  return d === 1 || d === n - 1;
}

//a cycle only when most edges join neighbours round the loop; otherwise the figure is a network and is drawn as a
//layered flow so arrows never have to cross the middle of a ring
export function graphKind(nodes: GNode[], edges: GEdge[]): "cycle" | "network" {
  const shown = nodes.slice(0, 6);
  const n = shown.length;
  if (n <= 2) {
    return "cycle";
  }
  const index = new Map<string, number>();
  shown.forEach((nd, i) => index.set(nd.id, i));
  const merged = mergeEdges(edges, labelMap(shown));
  if (!merged.length) {
    return "cycle";
  }
  let ring = 0;
  for (const e of merged) {
    if (isNeighbour(index.get(e.from)!, index.get(e.to)!, n)) {
      ring += 1;
    }
  }
  return ring / merged.length >= 0.6 ? "cycle" : "network";
}

interface Sizes {
  k: number;
  ck: number;
  margin: number;
  node: NodeStyle;
  edge: EdgeStyle;
}

function styles(input: LayoutInput, n: number, shrink: number): Sizes {
  const W = input.width;
  const k = clamp(W / 540, 0.62, 1.15);
  const ck = input.ck ?? 1;
  const share = n <= 2 ? 0.34 : n <= 4 ? 0.3 : 0.25;
  const maxW = Math.round(clamp(W * share * shrink, 72, 220));
  const node: NodeStyle = {
    maxW, minW: Math.min(maxW, Math.round(84 * k)), minH: Math.round(44 * k), px: clamp(21 * k, 14, 22) * ck, minPx: 11 * ck,
    padX: Math.round(8 * k + 4), padY: Math.round(6 * k + 4), iconS: Math.round(24 * k), measure: input.measure,
  };
  const edge: EdgeStyle = { px: clamp(17 * k, 13, 18) * ck, minPx: 11 * ck, maxW: Math.round(clamp(W * 0.26, 70, 170)), bold: true, head: Math.round(clamp(12 * k, 8, 13)), measure: input.measure };
  return { k, ck, margin: 8, node, edge };
}

function anyOverlap(boxes: NodeBox[], gap: number): boolean {
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      if (overlaps(boxes[i].rect, boxes[j].rect, gap)) {
        return true;
      }
    }
  }
  return false;
}

//two nodes side by side: one arc over the top, the reverse arc under the bottom
function twoNodeEdges(boxes: NodeBox[], merged: MergedEdge[], bulge: number, st: EdgeStyle): EdgeGeo[] {
  const out: EdgeGeo[] = [];
  for (const m of merged) {
    const a = boxes.find((b) => b.id === m.from)!;
    const b = boxes.find((x) => x.id === m.to)!;
    const top = a.index === 0;
    const sy = top ? -1 : 1;
    const ax = a.rect.x + a.rect.w / 2 + (b.rect.x > a.rect.x ? 1 : -1) * a.rect.w * 0.25;
    const bx = b.rect.x + b.rect.w / 2 + (a.rect.x > b.rect.x ? 1 : -1) * b.rect.w * 0.25;
    const ay = top ? a.rect.y : a.rect.y + a.rect.h;
    const by = top ? b.rect.y : b.rect.y + b.rect.h;
    const p0 = { x: ax, y: ay };
    const p3 = { x: bx, y: by };
    const p1 = { x: ax, y: ay + sy * bulge };
    const p2 = { x: bx, y: by + sy * bulge };
    out.push(makeEdge(m, [[p0, p1, p2, p3]], st, { chord: false, back: !top }));
  }
  return out;
}

//neighbours get an arc bulging outwards (the second of a two way pair bulges inwards); other pairs a straight chord
function ringEdges(boxes: NodeBox[], merged: MergedEdge[], centreOf: Pt, st: EdgeStyle): EdgeGeo[] {
  const n = boxes.length;
  const out: EdgeGeo[] = [];
  for (const m of merged) {
    const a = boxes.find((b) => b.id === m.from)!;
    const b = boxes.find((x) => x.id === m.to)!;
    const A = { x: a.rect.x + a.rect.w / 2, y: a.rect.y + a.rect.h / 2 };
    const B = { x: b.rect.x + b.rect.w / 2, y: b.rect.y + b.rect.h / 2 };
    const d = unit({ x: B.x - A.x, y: B.y - A.y });
    let nr = { x: d.y, y: -d.x };
    const mid = { x: (A.x + B.x) / 2, y: (A.y + B.y) / 2 };
    if ((mid.x - centreOf.x) * nr.x + (mid.y - centreOf.y) * nr.y < 0) {
      nr = { x: -nr.x, y: -nr.y };
    }
    if (isNeighbour(a.index, b.index, n)) {
      if (m.twin && a.index > b.index) {
        nr = { x: -nr.x, y: -nr.y };
      }
      const dist = Math.hypot(B.x - A.x, B.y - A.y);
      const bulge = clamp(dist * 0.16, 10, 34);
      const p0 = borderPoint(a.rect, along(along(A, d, 100), nr, 60));
      const p3 = borderPoint(b.rect, along(along(B, d, -100), nr, 60));
      const p1 = along(p0, nr, bulge);
      const p2 = along(p3, nr, bulge);
      out.push(makeEdge(m, [[p0, p1, p2, p3]], st, { chord: false, back: false }));
      continue;
    }
    //a two way pair of chords becomes two parallel lines a few px apart
    const off = m.twin ? 5 : 0;
    const side = { x: -d.y, y: d.x };
    const oa = along(A, side, off);
    const ob = along(B, side, off);
    const p0 = borderPoint(a.rect, ob, oa);
    const p3 = borderPoint(b.rect, oa, ob);
    const p1 = { x: p0.x + (p3.x - p0.x) / 3, y: p0.y + (p3.y - p0.y) / 3 };
    const p2 = { x: p0.x + (2 * (p3.x - p0.x)) / 3, y: p0.y + (2 * (p3.y - p0.y)) / 3 };
    out.push(makeEdge(m, [[p0, p1, p2, p3]], st, { chord: true, back: false }));
  }
  return out;
}

//nodes round an ellipse, as tall as needed so no two boxes touch; boxes shrink a little if that is not enough
function ringBoxes(nodes: GNode[], input: LayoutInput, sz: Sizes, labelRoom: number, taller: number): { boxes: NodeBox[]; height: number } {
  const W = input.width;
  const n = nodes.length;
  const sizes = sizeNodes(nodes, sz.node);
  const bw = sizes[0].w;
  const bh = sizes[0].h;
  let H = Math.round(clamp(W * 0.72, 280, 560) * taller);
  H = Math.max(H, Math.round(bh * 3.2 + 2 * labelRoom));
  let boxes: NodeBox[] = [];
  for (let attempt = 0; attempt < 10; attempt++) {
    const rx = Math.max(0, W / 2 - bw / 2 - sz.margin - 2);
    const ry = Math.max(0, H / 2 - bh / 2 - sz.margin - labelRoom);
    boxes = [];
    nodes.forEach((nd, i) => {
      const a = -Math.PI / 2 + (2 * Math.PI * i) / n;
      boxes.push(placeNode(nd, i, sizes[i], { x: W / 2 + rx * Math.cos(a), y: H / 2 + ry * Math.sin(a) }, sz.node));
    });
    if (!anyOverlap(boxes, 14)) {
      break;
    }
    H = Math.round(H * 1.15);
  }
  return { boxes, height: H };
}

//boxes and edges for one try; taller stretches the ring to make room for labels
function drawRing(nodes: GNode[], merged: MergedEdge[], input: LayoutInput, taller: number) {
  const n = nodes.length;
  const W = input.width;
  let shrink = 1;
  let sz = styles(input, n, shrink);
  let boxes: NodeBox[] = [];
  let edges: EdgeGeo[] = [];
  let H = 0;
  for (let attempt = 0; attempt < 5; attempt++) {
    sz = styles(input, n, shrink);
    const labelH = Math.ceil(sz.edge.px * 1.2 * 2 + 6);
    const labelRoom = merged.some((m) => m.label) ? labelH + 10 : 14;
    if (n <= 2) {
      const sizes = sizeNodes(nodes, sz.node);
      const bulge = clamp(W * 0.12, 30, 80);
      H = Math.round((sizes[0].h + 2 * (0.75 * bulge + labelRoom) + 2 * sz.margin) * taller);
      boxes = [];
      nodes.forEach((nd, i) => {
        const x = n === 1 ? W / 2 : i === 0 ? sz.margin + sizes[i].w / 2 : W - sz.margin - sizes[i].w / 2;
        boxes.push(placeNode(nd, i, sizes[i], { x, y: H / 2 }, sz.node));
      });
      edges = twoNodeEdges(boxes, merged, bulge, sz.edge);
    } else {
      const ring = ringBoxes(nodes, input, sz, labelRoom, taller);
      boxes = ring.boxes;
      H = ring.height;
      edges = ringEdges(boxes, merged, { x: W / 2, y: H / 2 }, sz.edge);
    }
    if (!anyOverlap(boxes, 4)) {
      break;
    }
    shrink *= 0.85;
  }
  return { sz, boxes, edges, H };
}

export function cycleLayout(input: LayoutInput): GraphLayout {
  const nodes = input.nodes.slice(0, 6);
  const W = input.width;
  const merged = mergeEdges(input.edges, labelMap(nodes));
  const pad = { x: 6, y: 2 };
  let best: GraphLayout | null = null;
  //a label with no free spot makes the ring taller and the whole layout is tried again (a few times at most)
  for (const taller of [1, 1.2, 1.45, 1.75]) {
    const r = drawRing(nodes, merged, input, taller);
    const fitted = fitHeight(r.boxes, r.edges, r.H, r.sz.margin);
    const centre = { x: W / 2, y: fitted.height / 2 };
    const placed = placeEdgeLabels(fitted.edges, fitted.boxes, { x: 0, y: 0, w: W, h: fitted.height }, pad, (e) => {
      const mid = { x: (e.p[0].x + e.p[3].x) / 2, y: (e.p[0].y + e.p[3].y) / 2 };
      const d = unit({ x: e.p[3].x - e.p[0].x, y: e.p[3].y - e.p[0].y });
      let nr = { x: d.y, y: -d.x };
      if ((mid.x - centre.x) * nr.x + (mid.y - centre.y) * nr.y < 0) {
        nr = { x: -nr.x, y: -nr.y };
      }
      return nr;
    });
    best = { kind: "cycle", direction: "ring", width: W, height: fitted.height, boxes: fitted.boxes, edges: placed, pad, stroke: Math.max(2.2, 3.6 * r.sz.k) };
    if (!placed.some((e) => e.dropped)) {
      break;
    }
  }
  return best!;
}
