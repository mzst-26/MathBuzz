//placing edge labels near their edge but off every box and every other label
import { along, clampInto, overlaps, rectAt, type Pt, type Rect } from "./geom";

export interface LabelReq {
  //the point on the edge the label belongs to (usually the middle of the curve)
  anchor: Pt;
  //unit vector across the edge, the preferred side first
  normal: Pt;
  //unit vector along the edge
  tangent: Pt;
  w: number;
  h: number;
}

export interface PlacedLabel {
  rect: Rect;
  dropped: boolean;
}

export interface PlaceOptions {
  gap?: number;
  step?: number;
  maxShift?: number;
  maxSlide?: number;
}

interface Candidate {
  normal: number;
  slide: number;
  cost: number;
}

//the offsets tried for every label, nearest first: across the edge in growing steps on both sides, and a short
//slide along the edge; the search is bounded so a label never wanders away from its edge
function candidates(step: number, maxShift: number, maxSlide: number): Candidate[] {
  const out: Candidate[] = [];
  for (let n = -maxShift; n <= maxShift + 1e-9; n += step) {
    for (let s = -maxSlide; s <= maxSlide + 1e-9; s += step * 2) {
      //the preferred side (positive normal) is slightly cheaper than the other side
      const side = n < 0 ? 1.15 : 1;
      out.push({ normal: n, slide: s, cost: Math.abs(n) * side + Math.abs(s) * 1.4 });
    }
  }
  out.sort((a, b) => a.cost - b.cost);
  return out;
}

function clear(r: Rect, obstacles: Rect[], placed: Rect[], gap: number): boolean {
  for (const o of obstacles) {
    if (overlaps(r, o, gap)) {
      return false;
    }
  }
  for (const p of placed) {
    if (overlaps(r, p, gap)) {
      return false;
    }
  }
  return true;
}

//place labels one after the other; each is nudged across its edge (and a little along it) until it touches no box
//and no earlier label, and is kept inside the bounds; a label with no free spot near its edge is dropped
export function placeLabels(reqs: LabelReq[], obstacles: Rect[], bounds: Rect, o: PlaceOptions = {}): PlacedLabel[] {
  const gap = o.gap ?? 4;
  const step = o.step ?? 4;
  const maxShift = o.maxShift ?? 64;
  const maxSlide = o.maxSlide ?? 24;
  const tries = candidates(step, maxShift, maxSlide);
  const inner: Rect = { x: bounds.x + 2, y: bounds.y + 2, w: bounds.w - 4, h: bounds.h - 4 };
  const placed: Rect[] = [];
  const out: PlacedLabel[] = [];
  for (const req of reqs) {
    let found: Rect | null = null;
    const fitsAtAll = req.w <= inner.w && req.h <= inner.h;
    for (const c of tries) {
      if (!fitsAtAll) {
        break;
      }
      const moved = along(along(req.anchor, req.normal, c.normal), req.tangent, c.slide);
      const r = clampInto(rectAt(moved, req.w, req.h), inner);
      if (clear(r, obstacles, placed, gap)) {
        found = r;
        break;
      }
    }
    if (found) {
      placed.push(found);
      out.push({ rect: found, dropped: false });
    } else {
      out.push({ rect: rectAt(req.anchor, req.w, req.h), dropped: true });
    }
  }
  return out;
}
