//the flow figure: a layered chart (left to right when the labels fit between the columns, else top to bottom)
import { mergeEdges, type GEdge, type MergedEdge } from "./edges";
import { fitHeight, makeEdge, placeEdgeLabels, placeNode, sizeNodes, type EdgeStyle, type NodeStyle } from "./build";
import { fitText } from "./text";
import type { Pt } from "./geom";
import type { EdgeGeo, GNode, GraphLayout, LayoutInput, NodeBox, Seg } from "./types";

const clamp = (x: number, a: number, b: number) => Math.max(a, Math.min(b, x));

//layer of every node: back edges are dropped (depth first search) and each node sits one layer after its
//deepest parent
export function layerNodes<N extends { id: string }>(nodes: N[], edges: GEdge[]): Map<string, number> {
  const ids: string[] = [];
  for (const n of nodes) {
    ids.push(n.id);
  }
  const out = new Map<string, string[]>();
  const forward = new Map<string, string[]>();
  for (const id of ids) {
    out.set(id, []);
    forward.set(id, []);
  }
  for (const e of edges) {
    if (out.has(e.from) && out.has(e.to) && e.from !== e.to) {
      out.get(e.from)!.push(e.to);
    }
  }
  const state = new Map<string, number>();
  const visit = (u: string) => {
    state.set(u, 1);
    for (const w of out.get(u)!) {
      //an edge back to a node still being visited closes a loop, so it is not a forward edge
      if (state.get(w) === 1) {
        continue;
      }
      forward.get(u)!.push(w);
      if (!state.get(w)) {
        visit(w);
      }
    }
    state.set(u, 2);
  };
  for (const id of ids) {
    if (!state.get(id)) {
      visit(id);
    }
  }
  const indeg = new Map<string, number>();
  const layer = new Map<string, number>();
  for (const id of ids) {
    indeg.set(id, 0);
    layer.set(id, 0);
  }
  forward.forEach((ws) => {
    for (const w of ws) {
      indeg.set(w, indeg.get(w)! + 1);
    }
  });
  const queue = ids.filter((id) => indeg.get(id) === 0);
  while (queue.length) {
    const u = queue.shift()!;
    for (const w of forward.get(u)!) {
      layer.set(w, Math.max(layer.get(w)!, layer.get(u)! + 1));
      indeg.set(w, indeg.get(w)! - 1);
      if (indeg.get(w) === 0) {
        queue.push(w);
      }
    }
  }
  return layer;
}

//an edge drawn from layer to layer: back edges are turned round for routing (and drawn the right way round), and
//an edge that skips layers gets a waypoint (a dummy node) in every layer it crosses, so it never runs through a box
interface Chain {
  edge: MergedEdge;
  from: string;
  to: string;
  rev: boolean;
  dummies: string[];
}

function chains(merged: MergedEdge[], layer: Map<string, number>): Chain[] {
  const out: Chain[] = [];
  merged.forEach((m, k) => {
    const rev = (layer.get(m.to) ?? 0) < (layer.get(m.from) ?? 0);
    const from = rev ? m.to : m.from;
    const to = rev ? m.from : m.to;
    const dummies: string[] = [];
    const a = layer.get(from) ?? 0;
    const b = layer.get(to) ?? 0;
    for (let l = a + 1; l < b; l++) {
      const id = `~${k}~${l}`;
      layer.set(id, l);
      dummies.push(id);
    }
    out.push({ edge: m, from, to, rev, dummies });
  });
  return out;
}

//items per layer, each layer ordered by the mean place of its neighbours in the layer before (two passes)
function columns(nodes: GNode[], links: [string, string][], layer: Map<string, number>): string[][] {
  let count = 1;
  layer.forEach((l) => {
    count = Math.max(count, l + 1);
  });
  const cols: string[][] = [];
  for (let i = 0; i < count; i++) {
    cols.push([]);
  }
  for (const n of nodes) {
    cols[layer.get(n.id) ?? 0].push(n.id);
  }
  layer.forEach((l, id) => {
    if (id.startsWith("~")) {
      cols[l].push(id);
    }
  });
  for (let pass = 0; pass < 2; pass++) {
    for (let l = 1; l < count; l++) {
      const prev = cols[l - 1];
      const score = (id: string) => {
        let sum = 0;
        let n = 0;
        for (const [a, b] of links) {
          if (b === id && prev.includes(a)) {
            sum += prev.indexOf(a);
            n += 1;
          }
        }
        return n ? sum / n : 1e3 + cols[l].indexOf(id);
      };
      const scores = new Map<string, number>();
      for (const id of cols[l]) {
        scores.set(id, score(id));
      }
      cols[l].sort((a, b) => scores.get(a)! - scores.get(b)!);
    }
  }
  return cols;
}

function labelMap(nodes: GNode[]): Map<string, string> {
  const m = new Map<string, string>();
  for (const n of nodes) {
    m.set(n.id, n.label);
  }
  return m;
}

interface Plan {
  dir: "lr" | "tb";
  boxes: NodeBox[];
  //centre of every dummy waypoint
  ways: Map<string, Pt>;
  //half the depth of a layer: a waypoint is a straight pass right across its layer
  half: number;
  height: number;
}

function nodeStyle(input: LayoutInput, maxW: number, k: number): NodeStyle {
  const ck = input.ck ?? 1;
  return {
    maxW, minW: Math.min(maxW, 60), minH: Math.round(44 * k), px: clamp(15 * k, 13, 16) * ck, minPx: 11 * ck,
    padX: 8, padY: Math.round(6 * k + 3), iconS: 0, measure: input.measure,
  };
}

const isDummy = (id: string) => id.startsWith("~");

function realNodes(cols: string[][], byId: Map<string, GNode>): GNode[] {
  const all: GNode[] = [];
  for (const c of cols) {
    for (const id of c) {
      if (!isDummy(id)) {
        all.push(byId.get(id)!);
      }
    }
  }
  return all;
}

//left to right: columns of boxes with room between them for the widest label; a waypoint takes a thin row
function planLR(input: LayoutInput, cols: string[][], byId: Map<string, GNode>, gapX: number, k: number): Plan | null {
  const W = input.width;
  const L = cols.length;
  const margin = 8;
  const bw = Math.floor((W - 2 * margin - (L - 1) * gapX) / L);
  const ck = input.ck ?? 1;
  if (bw < 84 * ck) {
    return null;
  }
  const st = nodeStyle(input, Math.min(bw, 200), k);
  const all = realNodes(cols, byId);
  const sizes = sizeNodes(all, st);
  for (const sz of sizes) {
    if (sz.text.lines.length > 3) {
      return null;
    }
  }
  const bh = sizes[0].h;
  const boxW = sizes[0].w;
  const wayH = 14;
  const rowGap = Math.round(22 * k);
  const colH = (c: string[]) => {
    let h = 0;
    c.forEach((id, i) => {
      h += (isDummy(id) ? wayH : bh) + (i ? rowGap : 0);
    });
    return h;
  };
  let contentH = 0;
  for (const c of cols) {
    contentH = Math.max(contentH, colH(c));
  }
  const used = L * boxW + (L - 1) * gapX;
  const x0 = (W - used) / 2;
  const boxes: NodeBox[] = [];
  const ways = new Map<string, Pt>();
  let i = 0;
  cols.forEach((c, l) => {
    let y = margin + (contentH - colH(c)) / 2;
    const x = x0 + boxW / 2 + l * (boxW + gapX);
    for (const id of c) {
      const h = isDummy(id) ? wayH : bh;
      if (isDummy(id)) {
        ways.set(id, { x, y: y + h / 2 });
      } else {
        boxes.push(placeNode(byId.get(id)!, i, sizes[i], { x, y: y + h / 2 }, st));
        i += 1;
      }
      y += h + rowGap;
    }
  });
  return { dir: "lr", boxes, ways, half: boxW / 2, height: Math.round(contentH + 2 * margin) };
}

//top to bottom: rows of boxes with room between them for the tallest label; a waypoint takes a narrow slot
function planTB(input: LayoutInput, cols: string[][], byId: Map<string, GNode>, gapY: number, k: number): Plan {
  const W = input.width;
  const margin = 8;
  const wayW = 0.3;
  let most = 1;
  for (const c of cols) {
    let weight = 0;
    for (const id of c) {
      weight += isDummy(id) ? wayW : 1;
    }
    most = Math.max(most, weight);
  }
  const usable = W - 2 * margin;
  const unit = usable / most;
  const st = nodeStyle(input, Math.max(56, Math.min(220, Math.floor(unit - 14))), k);
  const all = realNodes(cols, byId);
  const sizes = sizeNodes(all, st);
  const bh = sizes[0].h;
  const boxes: NodeBox[] = [];
  const ways = new Map<string, Pt>();
  let i = 0;
  cols.forEach((c, l) => {
    let weight = 0;
    for (const id of c) {
      weight += isDummy(id) ? wayW : 1;
    }
    let x = margin + (usable - weight * unit) / 2;
    const y = margin + bh / 2 + l * (bh + gapY);
    for (const id of c) {
      const w = (isDummy(id) ? wayW : 1) * unit;
      if (isDummy(id)) {
        ways.set(id, { x: x + w / 2, y });
      } else {
        boxes.push(placeNode(byId.get(id)!, i, sizes[i], { x: x + w / 2, y }, st));
        i += 1;
      }
      x += w;
    }
  });
  return { dir: "tb", boxes, ways, half: bh / 2, height: Math.round(cols.length * bh + (cols.length - 1) * gapY + 2 * margin) };
}

//where each chain leaves and enters its boxes: the ends on one side of a box are spread out along that side,
//in the order of the points they head for, so arrowheads never pile up on one spot
function ports(plan: Plan, list: Chain[]): Map<string, Pt> {
  const box = new Map<string, NodeBox>();
  for (const b of plan.boxes) {
    box.set(b.id, b);
  }
  const lr = plan.dir === "lr";
  const sides = new Map<string, { key: string; toward: number }[]>();
  const centreOf = (other: Chain, end: "from" | "to") => {
    const ws = other.dummies;
    const id2 = end === "from" ? (ws[0] ?? other.to) : (ws[ws.length - 1] ?? other.from);
    const p = plan.ways.get(id2) ?? (() => {
      const r = box.get(id2)!.rect;
      return { x: r.x + r.w / 2, y: r.y + r.h / 2 };
    })();
    return lr ? p.y : p.x;
  };
  list.forEach((c, k) => {
    const out = `${c.from}|out`;
    const inn = `${c.to}|in`;
    if (!sides.has(out)) {
      sides.set(out, []);
    }
    if (!sides.has(inn)) {
      sides.set(inn, []);
    }
    sides.get(out)!.push({ key: `${k}|from`, toward: centreOf(c, "from") });
    sides.get(inn)!.push({ key: `${k}|to`, toward: centreOf(c, "to") });
  });
  const out = new Map<string, Pt>();
  sides.forEach((ends, side) => {
    const [id, which] = side.split("|");
    const r = box.get(id)!.rect;
    ends.sort((a, b) => a.toward - b.toward);
    const span = lr ? r.h : r.w;
    const step = Math.min(14, (span - 12) / Math.max(1, ends.length));
    ends.forEach((e, i) => {
      const off = (i - (ends.length - 1) / 2) * step;
      if (lr) {
        out.set(e.key, { x: which === "out" ? r.x + r.w : r.x, y: r.y + r.h / 2 + off });
      } else {
        out.set(e.key, { x: r.x + r.w / 2 + off, y: which === "out" ? r.y + r.h : r.y });
      }
    });
  });
  return out;
}

//one cubic piece between two points, leaving and arriving straight along the flow
function piece(a: Pt, b: Pt, lr: boolean): Seg {
  if (lr) {
    const dx = (b.x - a.x) / 2;
    return [a, { x: a.x + dx, y: a.y }, { x: b.x - dx, y: b.y }, b];
  }
  const dy = (b.y - a.y) / 2;
  return [a, { x: a.x, y: a.y + dy }, { x: b.x, y: b.y - dy }, b];
}

function edgeCurves(plan: Plan, list: Chain[], st: EdgeStyle): EdgeGeo[] {
  const lr = plan.dir === "lr";
  const at = ports(plan, list);
  const out: EdgeGeo[] = [];
  list.forEach((c, k) => {
    const pts: Pt[] = [at.get(`${k}|from`)!];
    for (const d of c.dummies) {
      const w = plan.ways.get(d)!;
      if (lr) {
        pts.push({ x: w.x - plan.half, y: w.y }, { x: w.x + plan.half, y: w.y });
      } else {
        pts.push({ x: w.x, y: w.y - plan.half }, { x: w.x, y: w.y + plan.half });
      }
    }
    pts.push(at.get(`${k}|to`)!);
    let segs: Seg[] = [];
    for (let i = 0; i + 1 < pts.length; i++) {
      segs.push(piece(pts[i], pts[i + 1], lr));
    }
    //a back edge was routed forwards; turn it round so its arrow points at its real target
    if (c.rev) {
      const turned: Seg[] = [];
      for (let i = segs.length - 1; i >= 0; i--) {
        const q = segs[i];
        turned.push([q[3], q[2], q[1], q[0]]);
      }
      segs = turned;
    }
    out.push(makeEdge(c.edge, segs, st, { chord: false, back: c.rev }));
  });
  return out;
}

export function flowLayout(input: LayoutInput): GraphLayout {
  const W = input.width;
  const ck = input.ck ?? 1;
  const nodes = input.nodes;
  const byId = new Map<string, GNode>();
  for (const n of nodes) {
    byId.set(n.id, n);
  }
  const merged = mergeEdges(input.edges, labelMap(nodes));
  const layer = layerNodes(nodes, merged);
  const list = chains(merged, layer);
  const links: [string, string][] = [];
  for (const c of list) {
    const ids = [c.from, ...c.dummies, c.to];
    for (let i = 0; i + 1 < ids.length; i++) {
      links.push([ids[i], ids[i + 1]]);
    }
  }
  const cols = columns(nodes, links, layer);
  const k = clamp(W / 560, 0.7, 1.1);
  const st: EdgeStyle = { px: 13 * ck, minPx: 11 * ck, maxW: Math.round(clamp(W * 0.22, 64, 150)), bold: false, head: Math.round(clamp(10 * k, 8, 11)), measure: input.measure };
  const pad = { x: 6, y: 2 };
  //the widest and tallest label decide the gaps
  let labelW = 0;
  let labelH = 0;
  for (const m of merged) {
    if (!m.label) {
      continue;
    }
    const f = fitText(m.label, { maxWidth: st.maxW, px: st.px, minPx: st.minPx, maxLines: 2, bold: false, measure: input.measure });
    labelH = Math.max(labelH, f.height + 2 * pad.y);
    labelW = Math.max(labelW, f.width + 2 * pad.x);
  }
  let plan: Plan | null = null;
  const wantLR = input.direction !== "tb" && W / cols.length >= 120;
  if (wantLR) {
    const gapX = Math.max(Math.round(44 * k), Math.ceil(labelW + 2 * st.head + 16));
    plan = planLR(input, cols, byId, gapX, k);
  }
  if (!plan) {
    const gapY = Math.max(Math.round(40 * k), Math.ceil(labelH + st.head + 22));
    plan = planTB(input, cols, byId, gapY, k);
  }
  const edges = edgeCurves(plan, list, st);
  const fitted = fitHeight(plan.boxes, edges, plan.height, 8);
  const dir = plan.dir;
  const placed = placeEdgeLabels(fitted.edges, fitted.boxes, { x: 0, y: 0, w: W, h: fitted.height }, pad, () => {
    return dir === "lr" ? { x: 0, y: -1 } : { x: 1, y: 0 };
  });
  return { kind: "flow", direction: dir, width: W, height: fitted.height, boxes: fitted.boxes, edges: placed, pad, stroke: 2 };
}
