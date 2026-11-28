//kit text fitting (DEF-07 to DEF-13): labels clear of the circles and icons they sit beside, column headers apart,
//and every text measured in the browser is shrunk or moved into the card, badge or circle it belongs to
import { describe, expect, it } from "vitest";
import * as D from "../diagram.js";
import { enrichSpec } from "../art.js";
import { fillRecipe } from "../index";
import { fitSceneText, textArea } from "../fitText";
import flat from "../assets/art-flat.json";
import d3 from "../assets/art-3d.json";
import type { Compiled, CompiledItem, DiagramSpec } from "../types";

const LIB = { flat: (flat as { art: Record<string, unknown> }).art, "3d": (d3 as { art: Record<string, unknown> }).art };
type Ex = { id: string; recipe: string; slots: unknown };
const bank: Ex[] = Object.values(import.meta.glob("../examples/examples/*.json", { eager: true, import: "default" }) as Record<string, { examples: Ex[] }>).flatMap((f) => f.examples);

function compiled(id: string): Compiled {
  const e = bank.find((x) => x.id === id)!;
  const out = fillRecipe(e.recipe, e.slots);
  const sp = JSON.parse(JSON.stringify(out.spec)) as DiagramSpec;
  enrichSpec(sp, LIB);
  return D.compile(sp) as Compiled;
}

type Box = { x: number; y: number; w: number; h: number };
const boxOf = (it: CompiledItem) => it.box as Box;
const textItem = (c: Compiled, line: string) => c.items.findIndex((it) => it.k === "text" && (it.lines as string[]).join(" ").includes(line));

describe("kit layout fixes", () => {
  it("puts the analogy 'is like' label under its circle, not across its edge (DEF-10)", () => {
    const c = compiled("analogy-soup");
    const i = textItem(c, "is like");
    const t = c.items[i];
    const circle = c.items.find((it) => it.k === "circle" && it.elem === t.elem)!;
    expect(boxOf(t).y).toBeGreaterThanOrEqual((circle.cy as number) + (circle.r as number));
  });

  it("keeps the grid goal label off the agent when it reaches the goal (DEF-11)", () => {
    const c = compiled(bank.find((e) => e.recipe === "grid-path")!.id);
    const agent = c.items.find((it) => it.role === "agent")!;
    const last = (agent.tf as number[][])[(agent.tf as number[][]).length - 1];
    const r = agent.r as number;
    const goal = c.items.find((it) => it.k === "text" && it.own === "0-2")!;
    const b = boxOf(goal);
    expect(b.y + b.h).toBeLessThanOrEqual(last[1] - r);
  });

  it("leaves a clear gap between heatmap column headers (DEF-12)", () => {
    const c = compiled("cm-spam");
    const heads = c.items.filter((it) => it.k === "text" && /^c\d$/.test(it.own)).map(boxOf).sort((a, b) => a.x - b.x);
    expect(heads.length).toBe(2);
    expect(heads[1].x - (heads[0].x + heads[0].w)).toBeGreaterThanOrEqual(20);
  });
});

describe("textArea", () => {
  it("gives the check question its card minus the question icon (DEF-08)", () => {
    const c = compiled("check-feedback");
    const i = textItem(c, "?");
    const area = textArea(c, i);
    const card = c.items.find((it) => it.k === "rect" && it.elem === "q")!;
    const icon = c.items.find((it) => it.k === "icon" && it.elem === "q")!;
    expect(area.x).toBeGreaterThanOrEqual(boxOf(icon).x + boxOf(icon).w);
    expect(area.x + area.w).toBeLessThanOrEqual((card.x as number) + (card.w as number));
  });

  it("gives the k-means stop badge text its badge minus the loop icon (DEF-13)", () => {
    const c = compiled("cycle-kmeans");
    const i = textItem(c, "repeat until");
    const area = textArea(c, i);
    const badge = c.items.find((it) => it.k === "rect" && it.elem === "stop")!;
    expect(area.x + area.w).toBeLessThanOrEqual((badge.x as number) + (badge.w as number));
    expect(area.y + area.h).toBeLessThanOrEqual((badge.y as number) + (badge.h as number));
  });

  it("falls back to the whole frame for free text", () => {
    const c = compiled("cm-spam");
    const i = c.items.findIndex((it) => it.k === "text" && it.own === "_axis");
    const area = textArea(c, i);
    expect(area.w).toBeGreaterThan(900);
  });
});

describe("fitSceneText", () => {
  //jsdom has no layout: a fake getBBox from the font size, as if the real font were 25 percent wider than planned
  function fakeBBox(this: SVGTextElement) {
    const size = Number(this.getAttribute("font-size"));
    const lines = [...this.querySelectorAll("tspan")].filter((t) => t.hasAttribute("x"));
    let widest = 0;
    for (const l of lines) {
      widest = Math.max(widest, (l.textContent ?? "").length * size * 0.66);
    }
    const x = Number(this.getAttribute("x"));
    const anchor = this.getAttribute("text-anchor");
    const left = anchor === "middle" ? x - widest / 2 : anchor === "end" ? x - widest : x;
    const top = Number(this.getAttribute("y")) - size * 0.9;
    return { x: left, y: top, width: widest, height: lines.length * size * 1.22 } as DOMRect;
  }

  it("shrinks and moves text into its area", () => {
    const c = compiled("check-feedback");
    const svgText = D.svg(c, { beat: null, palette: "css" });
    const host = document.createElement("div");
    host.innerHTML = svgText;
    document.body.appendChild(host);
    const els: Element[] = [];
    host.querySelectorAll("[data-i]").forEach((e) => {
      els[Number(e.getAttribute("data-i"))] = e;
    });
    const proto = (window as unknown as { SVGElement: { prototype: Record<string, unknown> } }).SVGElement.prototype;
    proto.getBBox = fakeBBox;
    try {
      fitSceneText(c, els);
      const i = textItem(c, "?");
      const el = els[i] as SVGTextElement;
      const b = fakeBBox.call(el);
      const area = textArea(c, i);
      expect(Number(el.getAttribute("font-size"))).toBeLessThan(c.items[i].size as number);
      expect(b.x).toBeGreaterThanOrEqual(area.x - 0.5);
      expect(b.x + b.width).toBeLessThanOrEqual(area.x + area.w + 0.5);
    } finally {
      delete proto.getBBox;
      host.remove();
    }
  });
});

describe("heatmap titles", () => {
  it("keeps the column title above two line column headers", () => {
    const c = compiled("cm-spam");
    const title = c.items.find((it) => it.k === "text" && it.own === "_axis" && (it.lines as string[])[0] === "prediction")!;
    const heads = c.items.filter((it) => it.k === "text" && /^c\d$/.test(it.own)).map(boxOf);
    const t = boxOf(title);
    for (const h of heads) {
      expect(t.y + t.h).toBeLessThanOrEqual(h.y);
    }
  });
});
