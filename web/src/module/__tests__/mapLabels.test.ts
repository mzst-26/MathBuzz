//concept map link labels never sit on a concept box or on another label
import { describe, expect, it } from "vitest";
import { mapLabels } from "../mapLabels";
import { estimateWidth } from "../../lib/graph/text";
import { overlaps } from "../../lib/graph/geom";

describe("concept map labels", () => {
  it("moves labels off boxes and apart from each other", () => {
    const boxes = [{ x: 0, y: 40, w: 160, h: 40, col: 0 }, { x: 240, y: 40, w: 160, h: 40, col: 1 }, { x: 240, y: 100, w: 160, h: 40, col: 1 }];
    const items = [{ key: 0, mid: [200, 60] as [number, number], label: "leads to" }, { key: 1, mid: [200, 80] as [number, number], label: "is related to" }, { key: 2, mid: [200, 62] as [number, number], label: "comes before" }];
    const out = mapLabels(items, boxes, 400, 200, estimateWidth);
    expect(out.length).toBe(3);
    for (const l of out) {
      for (const b of boxes) {
        expect(overlaps(l.rect, b)).toBe(false);
      }
    }
    expect(overlaps(out[0].rect, out[1].rect)).toBe(false);
    expect(overlaps(out[1].rect, out[2].rect)).toBe(false);
    expect(overlaps(out[0].rect, out[2].rect)).toBe(false);
  });
});
