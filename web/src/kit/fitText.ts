//text of a drawn scene measured with the real font and fitted into the card, badge or circle it belongs to
//(DEF-07 to DEF-13). The kit lays text out with a width estimate that can be about ten percent short for bold
//Inter, so after the SVG is in the page every text is measured, shrunk if it is too big for its area, and moved
//sideways or up and down into the area. The compiled layout and its checks are not changed.
import type { Compiled, CompiledItem } from "./types";

export interface Area {
  x: number;
  y: number;
  w: number;
  h: number;
}

function num(v: unknown): number {
  return typeof v === "number" ? v : Number(v) || 0;
}

//two items belong together when they were drawn for the same element (canvas) or the same owner
function sameOwner(a: CompiledItem, b: CompiledItem): boolean {
  if (a.elem !== undefined || b.elem !== undefined) {
    return a.elem === b.elem;
  }
  return a.own === b.own;
}

//the inside of a shape that text may use: a rect minus its border, a circle the square inside it
function shapeArea(s: CompiledItem): Area | null {
  if (s.k === "rect") {
    const w = num(s.w);
    const h = num(s.h);
    if (w < 8 || h < 8) {
      return null;
    }
    const padX = Math.min(8, w * 0.06);
    const padY = Math.min(3, h * 0.05);
    return { x: num(s.x) + padX, y: num(s.y) + padY, w: w - 2 * padX, h: h - 2 * padY };
  }
  if (s.k === "circle") {
    const r = num(s.r);
    if (r < 6 || s.role === "agent" || s.role === "token") {
      return null;
    }
    const half = r * 0.7;
    return { x: num(s.cx) - half, y: num(s.cy) - half, w: 2 * half, h: 2 * half };
  }
  return null;
}

function holds(a: Area, x: number, y: number): boolean {
  return x >= a.x && x <= a.x + a.w && y >= a.y && y <= a.y + a.h;
}

//the area text item i must stay inside: the smallest shape of its own element that holds the middle of the text,
//less any icon of the same element beside the text; free text gets the whole frame
export function textArea(c: Compiled, i: number): Area {
  const it = c.items[i];
  const box = (it.box ?? { x: num(it.x), y: num(it.y), w: 0, h: 0 }) as Area;
  const cx = box.x + box.w / 2;
  const cy = box.y + box.h / 2;
  let best: Area | null = null;
  for (let j = 0; j < c.items.length; j++) {
    const s = c.items[j];
    if (j === i || !sameOwner(s, it)) {
      continue;
    }
    const a = shapeArea(s);
    if (!a || !holds(a, cx, cy)) {
      continue;
    }
    if (!best || a.w * a.h < best.w * best.h) {
      best = a;
    }
  }
  if (!best) {
    return { x: 2, y: 2, w: c.w - 4, h: c.h - 4 };
  }
  const area: Area = { ...best };
  for (const s of c.items) {
    if (s.k !== "icon" || !sameOwner(s, it)) {
      continue;
    }
    const ib = s.box as Area;
    const besideY = ib.y < box.y + box.h && ib.y + ib.h > box.y;
    const insideX = ib.x >= area.x - 2 && ib.x + ib.w <= area.x + area.w + 2;
    if (!besideY || !insideX) {
      continue;
    }
    const icx = ib.x + ib.w / 2;
    if (icx < cx) {
      const left = ib.x + ib.w + 4;
      area.w -= Math.max(0, left - area.x);
      area.x = Math.max(area.x, left);
    } else {
      area.w = Math.min(area.w, ib.x - 4 - area.x);
    }
  }
  return area;
}

function scaleAttr(el: Element, name: string, s: number) {
  const v = el.getAttribute(name);
  if (v === null || v === "") {
    return;
  }
  el.setAttribute(name, (parseFloat(v) * s).toFixed(1));
}

function shiftAttr(el: Element, name: string, d: number) {
  const v = el.getAttribute(name);
  if (v === null || v === "") {
    return;
  }
  el.setAttribute(name, (parseFloat(v) + d).toFixed(1));
}

//smaller font, same middle: line steps and sub or superscript runs shrink with it
function shrink(el: Element, it: CompiledItem, s: number) {
  const size = num(it.size) * s;
  const lines = Array.isArray(it.lines) ? it.lines.length : 1;
  const lh = num(it.lh) * s;
  el.setAttribute("font-size", size.toFixed(1));
  el.setAttribute("y", (num(it.y) - ((lines - 1) * lh) / 2 + size * 0.36).toFixed(1));
  el.querySelectorAll("tspan").forEach((t) => {
    scaleAttr(t, "dy", s);
    scaleAttr(t, "font-size", s);
  });
}

function move(el: Element, dx: number, dy: number) {
  if (dx) {
    shiftAttr(el, "x", dx);
    el.querySelectorAll("tspan[x]").forEach((t) => shiftAttr(t, "x", dx));
  }
  if (dy) {
    shiftAttr(el, "y", dy);
  }
}

type Measured = { x: number; y: number; width: number; height: number };

function bbox(el: Element): Measured | null {
  const g = el as SVGGraphicsElement;
  if (typeof g.getBBox !== "function") {
    return null;
  }
  try {
    const b = g.getBBox();
    if (!b || !(b.width > 0)) {
      return null;
    }
    return b;
  } catch {
    return null;
  }
}

//fit every text of a mounted scene (els[i] is the element drawn for item i); safe to call again
export function fitSceneText(c: Compiled, els: (Element | undefined)[]) {
  c.items.forEach((it, i) => {
    const el = els[i];
    if (it.k !== "text" || !el) {
      return;
    }
    const b = bbox(el);
    if (!b) {
      return;
    }
    const area = textArea(c, i);
    const s = Math.min(1, area.w / b.width, area.h / b.height);
    if (s < 0.995) {
      shrink(el, it, s * 0.99);
    }
    const now = bbox(el) ?? b;
    let dx = 0;
    if (now.x < area.x) {
      dx = area.x - now.x;
    } else if (now.x + now.width > area.x + area.w) {
      dx = area.x + area.w - (now.x + now.width);
    }
    let dy = 0;
    if (now.y < area.y) {
      dy = area.y - now.y;
    } else if (now.y + now.height > area.y + area.h) {
      dy = area.y + area.h - (now.y + now.height);
    }
    move(el, dx, dy);
  });
}
