//labels on the concept map links: a pill at the middle of each lit link, moved off the concept boxes and off each
//other by the shared label placer (web/src/lib/graph/labels.ts); a label with no room is left out (the panel under
//the map says every link in words)
import { placeLabels, type LabelReq } from "../lib/graph/labels";
import type { Measure } from "../lib/graph/text";
import type { Rect } from "../lib/graph/geom";
import type { Box } from "./geometry";

export interface MapLabelIn {
  key: number;
  mid: [number, number];
  label: string;
}

export interface MapLabel {
  key: number;
  label: string;
  rect: Rect;
}

const px = 13;

export function mapLabels(items: MapLabelIn[], boxes: Box[], width: number, height: number, measure: Measure): MapLabel[] {
  const reqs: LabelReq[] = [];
  for (const it of items) {
    const w = measure(it.label, px, true) + 12;
    reqs.push({ anchor: { x: it.mid[0], y: it.mid[1] }, normal: { x: 0, y: -1 }, tangent: { x: 1, y: 0 }, w, h: Math.ceil(px * 1.2) + 6 });
  }
  const obstacles: Rect[] = [];
  for (const b of boxes) {
    obstacles.push({ x: b.x, y: b.y, w: b.w, h: b.h });
  }
  const placed = placeLabels(reqs, obstacles, { x: 0, y: 0, w: width, h: height }, { maxShift: 40, maxSlide: 40 });
  const out: MapLabel[] = [];
  placed.forEach((p, i) => {
    if (!p.dropped) {
      out.push({ key: items[i].key, label: items[i].label, rect: p.rect });
    }
  });
  return out;
}
