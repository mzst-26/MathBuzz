import { describe, expect, it } from "vitest";
import { layout, levels } from "../layout";

const nodes = [
  { id: "a", position: 1 }, { id: "b", position: 2 }, { id: "c", position: 3 }, { id: "d", position: 4 },
];
const edges = [{ src: "a", dst: "b" }, { src: "a", dst: "c" }, { src: "b", dst: "d" }, { src: "c", dst: "d" }];

describe("knowledge path layout", () => {
  it("puts every concept below all of its prerequisites", () => {
    const lv = levels(nodes, edges);
    expect(lv.get("a")).toBe(0);
    expect(lv.get("b")).toBe(1);
    expect(lv.get("d")).toBe(2);
    const p = new Map(layout(nodes, edges, 400).map((x) => [x.id, x]));
    for (const e of edges) expect(p.get(e.dst)!.y).toBeGreaterThan(p.get(e.src)!.y);
  });

  it("keeps nodes inside the available width and survives cycles", () => {
    const placed = layout(nodes, [...edges, { src: "d", dst: "a" }], 300);
    expect(placed).toHaveLength(4);
    for (const q of placed) { expect(q.x).toBeGreaterThan(0); expect(q.x).toBeLessThan(300); }
  });

  it("wraps wide levels into extra rows instead of overlapping", () => {
    const many = Array.from({ length: 9 }, (_, i) => ({ id: `n${i}`, position: i }));
    const placed = layout(many, [], 320, 96, 150);
    const rows = new Set(placed.map((q) => q.y));
    expect(rows.size).toBeGreaterThan(1);
  });
});
