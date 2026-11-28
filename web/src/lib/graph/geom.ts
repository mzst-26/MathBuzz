//small geometry helpers shared by the figure layouts (points, boxes, curves, arrowheads)

export interface Pt {
  x: number;
  y: number;
}

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export function centre(r: Rect): Pt {
  return { x: r.x + r.w / 2, y: r.y + r.h / 2 };
}

export function rectAt(c: Pt, w: number, h: number): Rect {
  return { x: c.x - w / 2, y: c.y - h / 2, w, h };
}

export function grow(r: Rect, by: number): Rect {
  return { x: r.x - by, y: r.y - by, w: r.w + 2 * by, h: r.h + 2 * by };
}

//true when the two boxes come closer than gap (touching edges do not count with gap 0)
export function overlaps(a: Rect, b: Rect, gap = 0): boolean {
  const apartX = a.x + a.w + gap <= b.x || b.x + b.w + gap <= a.x;
  const apartY = a.y + a.h + gap <= b.y || b.y + b.h + gap <= a.y;
  return !(apartX || apartY);
}

//true when inner lies inside outer, with a small tolerance for rounding
export function inside(inner: Rect, outer: Rect, tol = 0.5): boolean {
  if (inner.x < outer.x - tol) {
    return false;
  }
  if (inner.y < outer.y - tol) {
    return false;
  }
  if (inner.x + inner.w > outer.x + outer.w + tol) {
    return false;
  }
  return inner.y + inner.h <= outer.y + outer.h + tol;
}

//move a box the least amount so it sits inside the bounds (a box bigger than the bounds is pinned to the top left)
export function clampInto(r: Rect, bounds: Rect): Rect {
  let x = Math.min(r.x, bounds.x + bounds.w - r.w);
  x = Math.max(x, bounds.x);
  let y = Math.min(r.y, bounds.y + bounds.h - r.h);
  y = Math.max(y, bounds.y);
  return { x, y, w: r.w, h: r.h };
}

export function unit(v: Pt): Pt {
  const l = Math.hypot(v.x, v.y);
  if (l < 1e-9) {
    return { x: 1, y: 0 };
  }
  return { x: v.x / l, y: v.y / l };
}

export function along(p: Pt, v: Pt, k: number): Pt {
  return { x: p.x + v.x * k, y: p.y + v.y * k };
}

//the point where a ray from origin (the centre unless given, always inside the box) towards a target leaves the box
export function borderPoint(r: Rect, toward: Pt, origin?: Pt): Pt {
  const o = origin ?? centre(r);
  const dx = toward.x - o.x;
  const dy = toward.y - o.y;
  if (Math.abs(dx) < 1e-9 && Math.abs(dy) < 1e-9) {
    return { x: o.x, y: r.y };
  }
  let t = Infinity;
  if (dx > 1e-9) {
    t = Math.min(t, (r.x + r.w - o.x) / dx);
  }
  if (dx < -1e-9) {
    t = Math.min(t, (r.x - o.x) / dx);
  }
  if (dy > 1e-9) {
    t = Math.min(t, (r.y + r.h - o.y) / dy);
  }
  if (dy < -1e-9) {
    t = Math.min(t, (r.y - o.y) / dy);
  }
  return { x: o.x + dx * t, y: o.y + dy * t };
}

//true when the point lies on the outline of the box (within tol)
export function onBorder(r: Rect, p: Pt, tol = 1): boolean {
  const inX = p.x >= r.x - tol && p.x <= r.x + r.w + tol;
  const inY = p.y >= r.y - tol && p.y <= r.y + r.h + tol;
  if (!inX || !inY) {
    return false;
  }
  const nearX = Math.abs(p.x - r.x) <= tol || Math.abs(p.x - (r.x + r.w)) <= tol;
  const nearY = Math.abs(p.y - r.y) <= tol || Math.abs(p.y - (r.y + r.h)) <= tol;
  return nearX || nearY;
}

export function cubicAt(p0: Pt, p1: Pt, p2: Pt, p3: Pt, t: number): Pt {
  const u = 1 - t;
  const a = u * u * u;
  const b = 3 * u * u * t;
  const c = 3 * u * t * t;
  const d = t * t * t;
  return { x: a * p0.x + b * p1.x + c * p2.x + d * p3.x, y: a * p0.y + b * p1.y + c * p2.y + d * p3.y };
}

//the direction the curve travels at t
export function cubicTangent(p0: Pt, p1: Pt, p2: Pt, p3: Pt, t: number): Pt {
  const u = 1 - t;
  const a = 3 * u * u;
  const b = 6 * u * t;
  const c = 3 * t * t;
  const x = a * (p1.x - p0.x) + b * (p2.x - p1.x) + c * (p3.x - p2.x);
  const y = a * (p1.y - p0.y) + b * (p2.y - p1.y) + c * (p3.y - p2.y);
  return unit({ x, y });
}

//sample points along the curve, used to check that it stays inside the figure
export function cubicSamples(p0: Pt, p1: Pt, p2: Pt, p3: Pt, n = 16): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i <= n; i++) {
    out.push(cubicAt(p0, p1, p2, p3, i / n));
  }
  return out;
}

const f1 = (n: number) => n.toFixed(1);

export function cubicPath(p0: Pt, p1: Pt, p2: Pt, p3: Pt): string {
  return `M${f1(p0.x)} ${f1(p0.y)} C${f1(p1.x)} ${f1(p1.y)} ${f1(p2.x)} ${f1(p2.y)} ${f1(p3.x)} ${f1(p3.y)}`;
}

//a triangle with its tip on the given point, pointing away from from
export function arrowHead(tip: Pt, from: Pt, len: number, half: number): Pt[] {
  const d = unit({ x: tip.x - from.x, y: tip.y - from.y });
  const base = along(tip, d, -len);
  const left = { x: base.x - d.y * half, y: base.y + d.x * half };
  const right = { x: base.x + d.y * half, y: base.y - d.x * half };
  return [tip, left, right];
}

export function pointsAttr(ps: Pt[]): string {
  const parts: string[] = [];
  for (const p of ps) {
    parts.push(`${f1(p.x)},${f1(p.y)}`);
  }
  return parts.join(" ");
}

//the box that holds every point
export function boundsOf(ps: Pt[]): Rect {
  let x0 = Infinity;
  let y0 = Infinity;
  let x1 = -Infinity;
  let y1 = -Infinity;
  for (const p of ps) {
    x0 = Math.min(x0, p.x);
    y0 = Math.min(y0, p.y);
    x1 = Math.max(x1, p.x);
    y1 = Math.max(y1, p.y);
  }
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}
