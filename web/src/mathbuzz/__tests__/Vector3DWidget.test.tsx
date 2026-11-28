// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { angleDeg, cross, dot, mag, vectorTaskDone, Vectors3DWidget } from "../Vector3DWidget";
import { WIDGETS } from "../widgetRegistry";

describe("vector maths", () => {
  it("computes magnitude, dot, cross, angle", () => {
    expect(mag([3, 4, 12])).toBe(13);
    expect(dot([1, 2, 3], [4, 5, 6])).toBe(32);
    expect(cross([1, 0, 0], [0, 1, 0])).toEqual([0, 0, 1]);
    expect(angleDeg([1, 0, 0], [0, 2, 0])).toBeCloseTo(90);
  });
  it("checks task targets", () => {
    const vs = { u: [1, 2, 3], v: [3, 0, -1] } as Record<string, [number, number, number]>;
    expect(vectorTaskDone({ text: "", target: { vector: "u", equals: [1, 2, 3] } }, vs)).toBe(true);
    expect(vectorTaskDone({ text: "", target: { dot: 0 } }, vs)).toBe(true);
    expect(vectorTaskDone({ text: "", target: { dot: 5 } }, vs)).toBe(false);
  });
});

describe("Vectors3DWidget", () => {
  it("mounts with a spec, shows readouts and goals", () => {
    const spec = { kind: "vectors3d" as const, vectors: [{ name: "u", x: 1, y: 2, z: 2 }, { name: "v", x: 2, y: 0, z: 0 }], show: ["sum" as const] };
    // Server render: effects (JSXGraph/SVG) do not run, so this is safe under jsdom's partial SVG support.
    const html = renderToStaticMarkup(<Vectors3DWidget spec={spec} tasks={[{ text: "perp", target: { dot: 0 } }]} />);
    expect(html).toContain("|u| = 3");
    expect(html).toContain("u·v = 2");
    expect(html.match(/type="range"/g)?.length).toBe(6);
    expect(WIDGETS.vectors3d).toBe(Vectors3DWidget);
  });
});
