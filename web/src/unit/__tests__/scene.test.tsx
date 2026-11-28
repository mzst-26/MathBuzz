/* A scene visual on a unit page: the kit draws it, the student steps through beats, captions follow. */
import { describe, expect, it } from "vitest";
import { act } from "react";
import { createRoot } from "react-dom/client";
import SceneVisual from "../scene";
import type { Visual } from "../../lib/module";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
type Ex = { id: string; recipe: string; slots: Record<string, unknown> };
const bank: Ex[] = Object.values(import.meta.glob("../../kit/examples/examples/*.json", { eager: true, import: "default" }) as Record<string, { examples: Ex[] }>).flatMap((f) => f.examples);
const ex = (recipe: string): Ex => bank.find((e) => e.recipe === recipe)!;
const flush = () => new Promise((r) => setTimeout(r, 30));

async function mount(v: Visual) {
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  await act(async () => { root.render(<SceneVisual v={v} />); await flush(); });
  // pictures load the art library lazily: wait for the drawing
  for (let i = 0; i < 200 && v.recipe !== "nope" && !host.querySelector(".scene-view svg"); i++) await act(async () => { await flush(); });
  return { host, root };
}

describe("SceneVisual", () => {
  it("draws a filled recipe and steps through its beats with captions", async () => {
    const e = ex("cycle");
    const { host, root } = await mount({ kind: "scene", title: "The loop", recipe: e.recipe, slots: e.slots });
    const svg = host.querySelector(".scene-view svg.dg-svg");
    expect(svg).not.toBeNull();
    expect(svg!.querySelectorAll("[data-i]").length).toBeGreaterThan(5);
    const cap = () => host.querySelector(".vscene-cap")!.textContent ?? "";
    const first = cap();
    expect(first).toMatch(/^1\/\d/);
    const next = host.querySelector('button[aria-label="Next beat"]') as HTMLButtonElement;
    await act(async () => { next.click(); await flush(); });
    expect(cap()).toMatch(/^2\//);
    expect(cap()).not.toBe(first);
    expect(host.querySelector(".scene-view")!.getAttribute("data-beat")).toBe("1");
    // keyboard: End goes to the last beat
    const group = host.querySelector(".vscene") as HTMLElement;
    await act(async () => { group.dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true })); await flush(); });
    expect((host.querySelector('button[aria-label="Next beat"]') as HTMLButtonElement).disabled).toBe(true);
    await act(async () => root.unmount());
  });

  it("puts formulas in KaTeX boxes inside the picture", async () => {
    const e = ex("formula-callouts");
    const { host, root } = await mount({ kind: "scene", title: "A formula", recipe: e.recipe, slots: e.slots });
    const fo = host.querySelector("foreignObject[data-tex]");
    expect(fo).not.toBeNull();
    expect(fo!.querySelector(".katex")).not.toBeNull();
    await act(async () => root.unmount());
  });

  it("shows hostile model text as text", async () => {
    const e = ex("key-point");
    const slots = { ...e.slots, headline: "<img src=x onerror=alert(1)>", say_main: "<script>alert(1)</script> is shown as text." };
    const { host, root } = await mount({ kind: "scene", title: "<b>t</b>", recipe: "key-point", slots });
    expect(host.querySelector(".scene-view svg")).not.toBeNull();
    expect(host.querySelector("script, img, b")).toBeNull();
    expect(host.textContent).toContain("<img src=x");
    expect(host.querySelector("svg image, svg use[href^='http']")).toBeNull();
    await act(async () => root.unmount());
  });

  it("explains when a scene cannot be drawn", async () => {
    const { host, root } = await mount({ kind: "scene", title: "x", recipe: "nope", slots: {} });
    expect(host.textContent).toContain("could not be drawn");
    await act(async () => root.unmount());
  });
});
