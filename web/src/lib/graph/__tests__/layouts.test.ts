//geometry checks for the cycle and flow layouts, on the user repro data and on random graphs
import { describe, expect, it } from "vitest";
import { cycleLayout, graphKind } from "../cycle";
import { flowLayout } from "../flow";
import { estimateWidth } from "../text";
import { boundsOf, cubicSamples, inside, onBorder, overlaps, type Rect } from "../geom";
import type { GraphLayout } from "../types";
import { cycleRepro, flowRepro } from "../../../fixtures/layout-repro";

//figure widths seen at a 1280 px window (wide panel, narrow panel) and at a 400 px window
const widths = [1180, 560, 360];

//a small seeded random generator so failures can be repeated
function rng(seed: number) {
  let s = seed;
  return function next() {
    s = (s * 1103515245 + 12345) % 2147483648;
    return s / 2147483648;
  };
}

const words = ["data", "model", "train", "evaluate", "policy", "value", "reward", "update", "Actor-Critic", "Model-Based", "gradient", "estimate", "loop"];

function phrase(next: () => number, most: number) {
  const n = 1 + Math.floor(next() * most);
  const out: string[] = [];
  for (let i = 0; i < n; i++) {
    out.push(words[Math.floor(next() * words.length)]);
  }
  return out.join(" ");
}

//every check the figures must pass
function checkLayout(g: GraphLayout, name: string) {
  const bounds: Rect = { x: 0, y: 0, w: g.width, h: g.height };
  for (let i = 0; i < g.boxes.length; i++) {
    const b = g.boxes[i];
    expect(inside(b.rect, bounds), `${name}: box ${b.id} inside the figure`).toBe(true);
    expect(b.text.width, `${name}: text of ${b.id} fits its box width`).toBeLessThanOrEqual(b.textRect.w + 0.5);
    expect(inside(b.textRect, b.rect), `${name}: text area of ${b.id} inside its box`).toBe(true);
    expect(b.text.height, `${name}: text of ${b.id} fits its box height`).toBeLessThanOrEqual(b.textRect.h + 0.5);
    for (let j = i + 1; j < g.boxes.length; j++) {
      expect(overlaps(b.rect, g.boxes[j].rect), `${name}: boxes ${b.id} and ${g.boxes[j].id} apart`).toBe(false);
    }
  }
  const labels: Rect[] = [];
  for (const e of g.edges) {
    const target = g.boxes.find((b) => b.id === e.to);
    expect(target, `${name}: edge target exists`).toBeTruthy();
    expect(onBorder(target!.rect, e.tip, 1.5), `${name}: arrow ${e.from} to ${e.to} ends on the box border`).toBe(true);
    if (!e.labelRect) {
      continue;
    }
    expect(inside(e.labelRect, bounds), `${name}: label "${e.label}" inside the figure`).toBe(true);
    for (const b of g.boxes) {
      expect(overlaps(e.labelRect, b.rect), `${name}: label "${e.label}" off box ${b.id}`).toBe(false);
    }
    for (const other of g.edges) {
      expect(overlaps(e.labelRect, boundsOf(other.head)), `${name}: label "${e.label}" off the arrowhead of ${other.from} to ${other.to}`).toBe(false);
    }
    for (const other of labels) {
      expect(overlaps(e.labelRect, other), `${name}: label "${e.label}" off other labels`).toBe(false);
    }
    labels.push(e.labelRect);
  }
  //an edge never runs through a box that is not one of its two ends
  for (const e of g.edges) {
    const pts = [];
    for (const q of e.segs) {
      pts.push(...cubicSamples(q[0], q[1], q[2], q[3], 40));
    }
    for (const b of g.boxes) {
      if (b.id === e.from || b.id === e.to) {
        continue;
      }
      const inner = { x: b.rect.x + 2, y: b.rect.y + 2, w: b.rect.w - 4, h: b.rect.h - 4 };
      const hit = pts.some((q) => q.x > inner.x && q.x < inner.x + inner.w && q.y > inner.y && q.y < inner.y + inner.h);
      expect(hit, `${name}: edge ${e.from} to ${e.to} runs through box ${b.id}`).toBe(false);
    }
  }
  const keys = new Set(g.edges.map((e) => `${e.from}>${e.to}`));
  expect(keys.size, `${name}: no duplicate edges`).toBe(g.edges.length);
}

describe("user repro: the five node cycle", () => {
  it("is drawn as a network, not a ring, because its edges are not a loop", () => {
    expect(graphKind(cycleRepro.nodes!, cycleRepro.edges!)).toBe("network");
  });
  for (const w of widths) {
    it(`has no overlaps at ${w} px as a network`, () => {
      const g = flowLayout({ nodes: cycleRepro.nodes!, edges: cycleRepro.edges!, width: w, measure: estimateWidth });
      checkLayout(g, `network ${w}`);
    });
    it(`has no overlaps at ${w} px even when forced into a circle`, () => {
      const g = cycleLayout({ nodes: cycleRepro.nodes!, edges: cycleRepro.edges!, width: w, measure: estimateWidth });
      checkLayout(g, `circle ${w}`);
      const chords = g.edges.filter((e) => e.chord);
      expect(chords.length).toBeGreaterThan(0);
      const dropped = g.edges.filter((e) => e.dropped).map((e) => e.label);
      expect(dropped, "labels dropped for lack of room").toEqual([]);
    });
  }
});

describe("user repro: flow with edge labels", () => {
  for (const w of widths) {
    it(`keeps the labels off the boxes at ${w} px`, () => {
      const g = flowLayout({ nodes: flowRepro.nodes!, edges: flowRepro.edges!, width: w, measure: estimateWidth });
      checkLayout(g, `flow ${w}`);
      const shown = g.edges.filter((e) => e.labelRect);
      expect(shown.length).toBe(g.edges.filter((e) => e.label).length);
      expect(g.edges.map((e) => e.label)).toEqual(["Define", "Taxonomies Guide", ""]);
    });
  }
});

describe("a real ring stays a ring", () => {
  const nodes = [{ id: "a", label: "Collect data" }, { id: "b", label: "Clean and split" }, { id: "c", label: "Train the model" }, { id: "d", label: "Evaluate on test set" }, { id: "e", label: "Deploy and monitor" }];
  const edges = [{ from: "a", to: "b" }, { from: "b", to: "c" }, { from: "c", to: "d" }, { from: "d", to: "e" }, { from: "e", to: "a", label: "repeat" }];
  it("is a cycle", () => {
    expect(graphKind(nodes, edges)).toBe("cycle");
  });
  for (const w of widths) {
    it(`lays out cleanly at ${w} px`, () => {
      checkLayout(cycleLayout({ nodes, edges, width: w, measure: estimateWidth }), `ring ${w}`);
    });
  }
  it("keeps the two node agent and environment loop as two arcs", () => {
    const g = cycleLayout({ nodes: [{ id: "a", label: "Agent", icon: "agent" }, { id: "e", label: "Environment", icon: "world" }], edges: [{ from: "a", to: "e", label: "action" }, { from: "e", to: "a", label: "state and reward" }], width: 360, measure: estimateWidth });
    checkLayout(g, "two nodes");
    expect(g.edges).toHaveLength(2);
  });
});

describe("random graphs (property style)", () => {
  it("never overlap at any width, as a cycle or a flow", { timeout: 60000 }, () => {
    const next = rng(7);
    for (let round = 0; round < 60; round++) {
      const n = 2 + Math.floor(next() * 5);
      const nodes = [];
      for (let i = 0; i < n; i++) {
        nodes.push({ id: `n${i}`, label: phrase(next, 4) });
      }
      const edges = [];
      const m = 1 + Math.floor(next() * (n + 3));
      for (let i = 0; i < m; i++) {
        const a = Math.floor(next() * n);
        const b = Math.floor(next() * n);
        const label = next() < 0.6 ? phrase(next, 3) : "";
        edges.push({ from: `n${a}`, to: `n${b}`, label });
      }
      for (const w of widths) {
        checkLayout(cycleLayout({ nodes, edges, width: w, measure: estimateWidth }), `round ${round} cycle ${w}`);
        checkLayout(flowLayout({ nodes, edges, width: w, measure: estimateWidth }), `round ${round} flow ${w}`);
      }
    }
  });

  it("still fits with large text", () => {
    const next = rng(11);
    for (let round = 0; round < 15; round++) {
      const nodes = [];
      for (let i = 0; i < 5; i++) {
        nodes.push({ id: `n${i}`, label: phrase(next, 3) });
      }
      const edges = [{ from: "n0", to: "n1", label: phrase(next, 2) }, { from: "n1", to: "n2", label: phrase(next, 2) }, { from: "n2", to: "n3" }, { from: "n3", to: "n4" }, { from: "n0", to: "n3", label: "skip" }];
      for (const w of widths) {
        checkLayout(cycleLayout({ nodes, edges, width: w, measure: estimateWidth, ck: 1.25 }), `large cycle ${w}`);
        checkLayout(flowLayout({ nodes, edges, width: w, measure: estimateWidth, ck: 1.25 }), `large flow ${w}`);
      }
    }
  });
});
