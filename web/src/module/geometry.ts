// Curved links between DOM boxes (concept map and materials graph). Pure maths, measured from the DOM by the caller.

export interface Box { x: number; y: number; w: number; h: number; col: number }
export interface Curve { d: string; mid: [number, number] }

const r1 = (v: number) => Math.round(v * 10) / 10;

function cubic(p: [number, number][]): Curve {
  const q = p.map(([x, y]) => [r1(x), r1(y)] as [number, number]);
  const mid: [number, number] = [0, 1].map((i) => (q[0][i] + 3 * q[1][i] + 3 * q[2][i] + q[3][i]) / 8) as [number, number];
  return { d: `M${q[0]}C${q[1]} ${q[2]} ${q[3]}`, mid };
}

/** A link from box A to box B: side to side across columns, a bulge on the left within one column. */
export function link(A: Box, B: Box): Curve {
  if (A.col === B.col) {
    const x = A.x;
    const bu = Math.min(26, 10 + Math.abs(B.y + B.h / 2 - (A.y + A.h / 2)) * 0.18);
    const ay = A.y + A.h / 2, by = B.y + B.h / 2;
    return cubic([[x, ay], [x - bu, ay], [x - bu, by], [x, by]]);
  }
  const right = B.col > A.col;
  const x1 = right ? A.x + A.w : A.x, x2 = right ? B.x : B.x + B.w;
  const y1 = A.y + A.h / 2, y2 = B.y + B.h / 2;
  const m = (x1 + x2) / 2;
  return cubic([[x1, y1], [m, y1], [m, y2], [x2, y2]]);
}

/** A vertical link from the top of A (a goal in the band below) to the bottom of B (a concept above). */
export function upLink(A: Box, B: Box): Curve {
  const x1 = A.x + A.w / 2, y1 = A.y, x2 = B.x + B.w / 2, y2 = B.y + B.h;
  const dy = Math.max(30, (y1 - y2) * 0.45);
  return cubic([[x1, y1], [x1, y1 - dy], [x2, y2 + dy], [x2, y2]]);
}

/** Measure every element with [data-node] inside the container, relative to it. */
export function measure(container: HTMLElement): { boxes: Map<string, Box>; w: number; h: number } {
  const c = container.getBoundingClientRect();
  const boxes = new Map<string, Box>();
  container.querySelectorAll<HTMLElement>("[data-node]").forEach((el) => {
    const r = el.getBoundingClientRect();
    boxes.set(el.dataset.node as string, { x: r.left - c.left, y: r.top - c.top, w: r.width, h: r.height, col: Number(el.dataset.col ?? 0) });
  });
  return { boxes, w: container.scrollWidth, h: container.scrollHeight };
}

/** Nearest box in an arrow-key direction (Study Hub map keyboard rule). */
export function nearest(from: Box, all: [string, Box][], dir: [number, number]): string | null {
  let best: string | null = null, bs = Infinity;
  const ax = from.x + from.w / 2, ay = from.y + from.h / 2;
  for (const [k, b] of all) {
    const dx = b.x + b.w / 2 - ax, dy = b.y + b.h / 2 - ay;
    const p = dx * dir[0] + dy * dir[1];
    if (p <= 1) continue;
    const s = p + 2.5 * Math.abs(dir[0] ? dy : dx);
    if (s < bs) { bs = s; best = k; }
  }
  return best;
}
