//unit tests for the small parts of the graph layout helper
import { describe, expect, it } from "vitest";
import { borderPoint, onBorder, overlaps, arrowHead, type Rect } from "../geom";
import { estimateWidth, fitText, wrapWords } from "../text";
import { mergeEdges } from "../edges";
import { placeLabels } from "../labels";

const measure = estimateWidth;

describe("geometry", () => {
  it("finds the point where a ray from the centre leaves a box", () => {
    const box: Rect = { x: 0, y: 0, w: 100, h: 40 };
    const right = borderPoint(box, { x: 500, y: 20 });
    expect(right.x).toBeCloseTo(100);
    expect(right.y).toBeCloseTo(20);
    const down = borderPoint(box, { x: 50, y: 400 });
    expect(down.y).toBeCloseTo(40);
    expect(onBorder(box, right, 0.5)).toBe(true);
    expect(onBorder(box, { x: 50, y: 20 }, 0.5)).toBe(false);
  });

  it("detects overlap with a gap", () => {
    const a: Rect = { x: 0, y: 0, w: 10, h: 10 };
    const b: Rect = { x: 12, y: 0, w: 10, h: 10 };
    expect(overlaps(a, b)).toBe(false);
    expect(overlaps(a, b, 4)).toBe(true);
  });

  it("puts the arrow tip exactly on the given point", () => {
    const head = arrowHead({ x: 100, y: 50 }, { x: 0, y: 50 }, 10, 5);
    expect(head[0]).toEqual({ x: 100, y: 50 });
    expect(head[1].x).toBeCloseTo(90);
    expect(head[2].x).toBeCloseTo(90);
  });
});

describe("text fitting", () => {
  it("wraps at word boundaries and never exceeds the width", () => {
    const lines = wrapWords("Evaluate the model on the held out test set", 90, 14, false, measure);
    expect(lines.length).toBeGreaterThan(1);
    for (const l of lines) {
      expect(measure(l, 14, false)).toBeLessThanOrEqual(90);
    }
    expect(lines.join(" ")).toBe("Evaluate the model on the held out test set");
  });

  it("breaks a single word that is too long by itself", () => {
    const lines = wrapWords("Supercalifragilisticexpialidocious", 60, 14, true, measure);
    expect(lines.length).toBeGreaterThan(1);
    for (const l of lines) {
      expect(measure(l, 14, true)).toBeLessThanOrEqual(60);
    }
  });

  it("shrinks the font before adding lines past the limit", () => {
    const f = fitText("Reinforcement learning taxonomies overview", { maxWidth: 120, px: 20, minPx: 11, maxLines: 2, bold: true, measure });
    expect(f.px).toBeLessThanOrEqual(20);
    expect(f.px).toBeGreaterThanOrEqual(11);
    expect(f.width).toBeLessThanOrEqual(120);
    expect(f.height).toBeCloseTo(f.lines.length * f.lineHeight);
  });
});

describe("edges", () => {
  const labels = new Map([["a", "Model-Free"], ["b", "Value-Based"], ["c", "Policy-Based"]]);

  it("merges duplicate edges into one with a combined label", () => {
    const m = mergeEdges([
      { from: "a", to: "b", label: "uses values" },
      { from: "a", to: "b", label: "learns Q" },
      { from: "a", to: "b", label: "uses values" },
    ], labels);
    expect(m).toHaveLength(1);
    expect(m[0].label).toBe("uses values / learns Q");
    expect(m[0].count).toBe(3);
  });

  it("drops labels that only repeat a node name but keeps them in the title", () => {
    const m = mergeEdges([{ from: "a", to: "b", label: "Value-Based" }], labels);
    expect(m[0].label).toBe("");
    expect(m[0].title).toContain("Value-Based");
  });

  it("marks opposite edges as twins and drops self loops and unknown nodes", () => {
    const m = mergeEdges([
      { from: "a", to: "c" }, { from: "c", to: "a" }, { from: "a", to: "a" }, { from: "a", to: "zz" },
    ], labels);
    expect(m).toHaveLength(2);
    expect(m.every((e) => e.twin)).toBe(true);
  });
});

describe("label placement", () => {
  it("moves a label off a box along the normal", () => {
    const box: Rect = { x: 40, y: 40, w: 60, h: 30 };
    const [p] = placeLabels([{ anchor: { x: 70, y: 55 }, normal: { x: 0, y: -1 }, tangent: { x: 1, y: 0 }, w: 40, h: 16 }], [box], { x: 0, y: 0, w: 200, h: 200 });
    expect(p.dropped).toBe(false);
    expect(overlaps(p.rect, box)).toBe(false);
  });

  it("keeps two labels at the same spot apart", () => {
    const req = { anchor: { x: 100, y: 100 }, normal: { x: 0, y: 1 }, tangent: { x: 1, y: 0 }, w: 50, h: 16 };
    const out = placeLabels([req, req, req], [], { x: 0, y: 0, w: 200, h: 200 });
    expect(overlaps(out[0].rect, out[1].rect)).toBe(false);
    expect(overlaps(out[1].rect, out[2].rect)).toBe(false);
    expect(overlaps(out[0].rect, out[2].rect)).toBe(false);
  });

  it("keeps labels inside the bounds", () => {
    const [p] = placeLabels([{ anchor: { x: 2, y: 2 }, normal: { x: 0, y: -1 }, tangent: { x: 1, y: 0 }, w: 60, h: 16 }], [], { x: 0, y: 0, w: 300, h: 100 });
    expect(p.rect.x).toBeGreaterThanOrEqual(0);
    expect(p.rect.y).toBeGreaterThanOrEqual(0);
  });

  it("drops a label that cannot fit anywhere near its edge", () => {
    const wall: Rect = { x: 0, y: 0, w: 200, h: 200 };
    const [p] = placeLabels([{ anchor: { x: 100, y: 100 }, normal: { x: 0, y: 1 }, tangent: { x: 1, y: 0 }, w: 50, h: 16 }], [wall], { x: 0, y: 0, w: 200, h: 200 });
    expect(p.dropped).toBe(true);
  });
});
