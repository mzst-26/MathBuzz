// Builds Excalidraw element skeletons for a board spec: rectangles, ellipses, text and arrows at fixed places.
// Labels are plain strings in text fields; Excalidraw draws them on a canvas, never as HTML.
import { listOf, safeLabel, textOf } from "./types";

type Item = Record<string, unknown>;
export type Skeleton = Record<string, unknown>;

const FILL: Record<string, string> = {
  plain: "#ffffff", blue: "#a5d8ff", green: "#b2f2bb", yellow: "#ffec99", red: "#ffc9c9", violet: "#d0bfff",
};
const BOX_W = 180;
const BOX_H = 70;

function text(value: unknown, max = 80): string {
  return safeLabel(value, max);
}

// Where each box is, so arrows can be drawn edge to edge; filled while a board is built
let boxes = new Map<string, { x: number; y: number; w: number; h: number }>();

function rect(id: string, x: number, y: number, label: string, fill = "#ffffff", w = BOX_W, h = BOX_H): Skeleton {
  boxes.set(id, { x, y, w, h });
  return { type: "rectangle", id, x, y, width: w, height: h, backgroundColor: fill, fillStyle: "solid", roundness: { type: 3 },
    label: { text: label || " ", fontSize: 18 } };
}

// The point where the line from a box centre towards a target leaves the box
function edge(b: { x: number; y: number; w: number; h: number }, tx: number, ty: number): [number, number] {
  const cx = b.x + b.w / 2;
  const cy = b.y + b.h / 2;
  const dx = tx - cx;
  const dy = ty - cy;
  const scale = Math.min(Math.abs(dx) > 0 ? b.w / 2 / Math.abs(dx) : Infinity, Math.abs(dy) > 0 ? b.h / 2 / Math.abs(dy) : Infinity);
  const k = Number.isFinite(scale) ? scale + 8 / Math.hypot(dx, dy) : 0;
  return [cx + dx * k, cy + dy * k];
}

function arrow(from: string, to: string, label = ""): Skeleton {
  const a0 = boxes.get(from);
  const b0 = boxes.get(to);
  let x = 0;
  let y = 0;
  let points: [number, number][] = [[0, 0], [100, 0]];
  if (a0 && b0) {
    const [sx, sy] = edge(a0, b0.x + b0.w / 2, b0.y + b0.h / 2);
    const [ex, ey] = edge(b0, a0.x + a0.w / 2, a0.y + a0.h / 2);
    x = sx;
    y = sy;
    points = [[0, 0], [ex - sx, ey - sy]];
  }
  const a: Skeleton = { type: "arrow", x, y, points, strokeColor: "#1e1e1e" };
  if (label) {
    a.label = { text: label, fontSize: 14 };
  }
  return a;
}

// Words wrapped into lines of at most n characters
export function wrap(value: string, n = 34): string {
  const lines: string[] = [];
  let line = "";
  for (const word of value.split(/\s+/)) {
    if (line && (line + " " + word).length > n) {
      lines.push(line);
      line = word;
    } else {
      line = line ? line + " " + word : word;
    }
  }
  if (line) {
    lines.push(line);
  }
  return lines.join("\n");
}

function prompt(spec: Item, y = -90): Skeleton[] {
  const p = text(spec.prompt, 160);
  return p ? [{ type: "text", x: 0, y: y - (wrap(p).split("\n").length - 1) * 26, text: wrap(p), fontSize: 20, strokeColor: "#1971c2" }] : [];
}

function grid(spec: Item): Skeleton[] {
  const boxes = listOf(spec.boxes);
  const cols = Math.min(4, Math.ceil(Math.sqrt(boxes.length)));
  const out: Skeleton[] = [...prompt(spec)];
  boxes.forEach((b, i) => {
    const x = (i % cols) * (BOX_W + 110);
    const y = Math.floor(i / cols) * (BOX_H + 110);
    out.push(rect("b_" + textOf(b.id), x, y, text(b.label, 60), FILL[textOf(b.colour)] ?? FILL.plain));
  });
  for (const a of listOf(spec.arrows)) {
    out.push(arrow("b_" + textOf(a.from), "b_" + textOf(a.to), text(a.label, 30)));
  }
  return out;
}

function row(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec)];
  const steps = listOf<string>(spec.steps);
  steps.forEach((s, i) => {
    out.push(rect(`s_${i}`, i * (BOX_W + 80), 0, text(s, 40)));
    if (i > 0) {
      out.push(arrow(`s_${i - 1}`, `s_${i}`));
    }
  });
  return out;
}

function cycle(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec, -340)];
  const steps = listOf<string>(spec.steps);
  const r = 160 + steps.length * 18;
  steps.forEach((s, i) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / steps.length;
    out.push(rect(`c_${i}`, Math.round(r * Math.cos(a)) - BOX_W / 2, Math.round(r * Math.sin(a)) - BOX_H / 2, text(s, 30)));
  });
  steps.forEach((_, i) => out.push(arrow(`c_${i}`, `c_${(i + 1) % steps.length}`)));
  return out;
}

function venn(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec, -60)];
  const sets = listOf<string>(spec.sets);
  const colours = ["#a5d8ff", "#ffc9c9", "#b2f2bb"];
  const places = sets.length === 3 ? [[0, 0], [220, 0], [110, 190]] : [[0, 0], [240, 0]];
  sets.forEach((s, i) => {
    const [x, y] = places[i];
    out.push({ type: "ellipse", x, y, width: 380, height: 320, backgroundColor: colours[i], fillStyle: "hachure", opacity: 60 });
    out.push({ type: "text", x: x + (i === 1 ? 250 : 30), y: y + (i === 2 ? 290 : 10), text: text(s, 30), fontSize: 22 });
  });
  listOf<string>(spec.items).forEach((item, i) => {
    out.push({ type: "text", x: (i % 4) * 170, y: (sets.length === 3 ? 560 : 380) + Math.floor(i / 4) * 50, text: text(item, 40), fontSize: 18 });
  });
  return out;
}

function labels(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec, -300)];
  out.push({ type: "ellipse", id: "centre", x: -120, y: -80, width: 240, height: 160, backgroundColor: "#fff3bf", fillStyle: "solid",
    label: { text: text(spec.centre, 40), fontSize: 22 } });
  const items = listOf<string>(spec.items);
  items.forEach((item, i) => {
    const a = (2 * Math.PI * i) / items.length;
    const x = Math.round(360 * Math.cos(a)) - 80;
    const y = Math.round(220 * Math.sin(a)) - 30;
    out.push(rect(`l_${i}`, x, y, text(item, 40), "#ffffff", 160, 56));
    out.push({ type: "line", x: Math.round(130 * Math.cos(a)), y: Math.round(85 * Math.sin(a)),
      points: [[0, 0], [x + 80 - Math.round(130 * Math.cos(a)), y + 28 - Math.round(85 * Math.sin(a))]], strokeStyle: "dashed" });
  });
  return out;
}

function tree(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec)];
  const nodes = listOf(spec.nodes);
  const depth: Record<string, number> = {};
  const perLevel: Record<number, number> = {};
  for (const n of nodes) {
    const parent = textOf(n.parent);
    const d = parent ? (depth[parent] ?? 0) + 1 : 0;
    depth[textOf(n.id)] = d;
    const slot = perLevel[d] ?? 0;
    perLevel[d] = slot + 1;
    out.push(rect("t_" + textOf(n.id), slot * (BOX_W + 40), d * (BOX_H + 90), text(n.label, 40)));
    if (parent) {
      out.push(arrow("t_" + parent, "t_" + textOf(n.id)));
    }
  }
  return out;
}

function columns(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec)];
  const titles = listOf<string>(spec.sets);
  const cols = listOf<string[]>(spec.columns);
  titles.forEach((t, c) => {
    out.push(rect(`h_${c}`, c * 340, 0, text(t, 30), c === 0 ? "#b2f2bb" : "#ffc9c9", 300, 60));
    listOf<string>(cols[c]).forEach((item, i) => {
      out.push({ type: "text", x: c * 340 + 10, y: 90 + i * 44, text: "• " + text(item, 50), fontSize: 18 });
    });
  });
  return out;
}

function timeline(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec, -120)];
  const marks = listOf(spec.marks);
  const width = Math.max(600, marks.length * 200);
  out.push({ type: "arrow", x: 0, y: 0, points: [[0, 0], [width, 0]], strokeWidth: 2 });
  marks.forEach((m, i) => {
    const x = 60 + (i * (width - 120)) / Math.max(1, marks.length - 1);
    out.push({ type: "line", x, y: -12, points: [[0, 0], [0, 24]] });
    out.push({ type: "text", x: x - 30, y: -50, text: text(m.date, 20), fontSize: 18 });
    out.push(rect(`m_${i}`, x - 80, 40, text(m.event, 40), "#ffffff", 160, 60));
  });
  return out;
}

function causeEffect(spec: Item): Skeleton[] {
  const out: Skeleton[] = [...prompt(spec, -160)];
  out.push(rect("event", 300, 120, text(spec.centre, 40), "#ffec99", 200, 80));
  const [causes, effects] = [listOf<string>(listOf(spec.sets)[0]), listOf<string>(listOf(spec.sets)[1])];
  causes.forEach((c, i) => {
    out.push(rect(`c_${i}`, 0, i * 90, text(c, 40), "#a5d8ff", 200, 60));
    out.push(arrow(`c_${i}`, "event"));
  });
  effects.forEach((e, i) => {
    out.push(rect(`e_${i}`, 620, i * 90, text(e, 40), "#ffc9c9", 200, 60));
    out.push(arrow("event", `e_${i}`));
  });
  return out;
}

const LAYOUTS: Record<string, (spec: Item) => Skeleton[]> = {
  blank: (spec) => prompt(spec, 0), grid, row, cycle, venn, labels, tree, columns, timeline, causeEffect,
};

// The element skeletons of a board spec
export function boardSkeleton(spec: Item): Skeleton[] {
  boxes = new Map();
  const build = LAYOUTS[textOf(spec.layout)];
  return build ? build(spec) : prompt(spec, 0);
}
