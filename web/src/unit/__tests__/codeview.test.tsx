//code panels: escaped or one line code is shown as real lines, stage highlights follow, wrapping can be switched,
//and the exercise editor keeps its two layers wrapping the same way
import { describe, expect, it } from "vitest";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { VisualView } from "../visuals";
import { CodeEditor } from "../blocks";
import { matlabEscapedRepro, matlabRepro, cycleRepro, flowRepro } from "../../fixtures/layout-repro";
import type { Visual } from "../../lib/module";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

async function mount(node: React.ReactNode) {
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(node);
  });
  return { host, root };
}

describe("staged code panel", () => {
  it("shows the one line MATLAB from the user screenshot as one statement per line", async () => {
    const { host, root } = await mount(<VisualView v={matlabRepro} />);
    const lines = host.querySelectorAll(".code pre .cl");
    expect(lines.length).toBeGreaterThanOrEqual(10);
    expect(lines[0].textContent).toBe("num_states = 5;");
    const marked = [...host.querySelectorAll(".code pre .cl.hl")].map((l) => l.textContent);
    expect(marked).toEqual(["num_states = 5;", "num_actions = 3;", "discount_factor = 0.9;"]);
    root.unmount();
  });

  it("turns escaped newlines into lines and keeps the stage highlight on the right line", async () => {
    const { host, root } = await mount(<VisualView v={matlabEscapedRepro} />);
    const lines = host.querySelectorAll(".code pre .cl");
    expect(lines).toHaveLength(6);
    expect(host.querySelector(".code pre .cl.hl")!.textContent).toBe("    x = x - 0.1 * (2 * (x - 3));");
    root.unmount();
  });

  it("has a wrap lines toggle that switches the panel between wrapping and scrolling", async () => {
    const { host, root } = await mount(<VisualView v={matlabRepro} />);
    const btn = [...host.querySelectorAll("button")].find((b) => b.textContent === "Wrap lines") as HTMLButtonElement;
    expect(btn).toBeTruthy();
    const pre = host.querySelector(".code pre")!;
    const before = pre.classList.contains("wrap");
    expect(btn.getAttribute("aria-pressed")).toBe(String(before));
    await act(async () => {
      btn.click();
    });
    expect(pre.classList.contains("wrap")).toBe(!before);
    expect(btn.getAttribute("aria-pressed")).toBe(String(!before));
    root.unmount();
  });
});

describe("exercise editor", () => {
  it("draws line numbers inside the highlight layer and wraps both layers alike when wrapping", async () => {
    const value = "def choose_action(q_values, epsilon, rng):\n    return max(range(len(q_values)), key=lambda a: q_values[a]) if rng.random() > epsilon else rng.randrange(len(q_values))";
    const { host, root } = await mount(<CodeEditor id="e1" value={value} onChange={() => undefined} lang="python" label="Code editor" />);
    const ed = host.querySelector(".ed")!;
    const ta = host.querySelector("textarea")!;
    if (!ed.classList.contains("wrap")) {
      const btn = [...host.querySelectorAll("button")].find((b) => b.textContent === "Wrap lines") as HTMLButtonElement;
      await act(async () => {
        btn.click();
      });
    }
    expect(ed.classList.contains("wrap")).toBe(true);
    expect(ta.getAttribute("wrap")).toBe("soft");
    const nums = [...host.querySelectorAll(".ed-hl .cl")].map((l) => l.getAttribute("data-n"));
    expect(nums).toEqual(["1", "2"]);
    expect(host.querySelector(".ed-gutter")).toBeNull();
    root.unmount();
  });
});

describe("graph figures", () => {
  it("draws the user cycle as a network with no duplicate edges and every arrowhead as a polygon", async () => {
    const { host, root } = await mount(<VisualView v={cycleRepro} />);
    expect(host.querySelector("[data-graph]")!.getAttribute("data-graph")).toBe("network");
    const pairs = [...host.querySelectorAll(".vedge")].map((g) => `${g.getAttribute("data-from")}>${g.getAttribute("data-to")}`);
    expect(new Set(pairs).size).toBe(pairs.length);
    expect(host.querySelectorAll(".vedge polygon").length).toBe(pairs.length);
    expect(host.querySelector(".sr")!.textContent).toContain("A diagram of");
    root.unmount();
  });

  it("draws edge labels as pills, never one that only repeats a node name", async () => {
    const { host, root } = await mount(<VisualView v={flowRepro} />);
    const pills = [...host.querySelectorAll(".vpill")].map((p) => p.textContent);
    expect(pills).toEqual(["Define", "Taxonomies Guide"]);
    root.unmount();
  });

  it("still draws a ring for a real loop", async () => {
    const ring: Visual = { kind: "cycle", title: "Loop", nodes: [{ id: "a", label: "A" }, { id: "b", label: "B" }, { id: "c", label: "C" }], edges: [{ from: "a", to: "b" }, { from: "b", to: "c" }, { from: "c", to: "a" }] };
    const { host, root } = await mount(<VisualView v={ring} />);
    expect(host.querySelector("[data-graph]")!.getAttribute("data-graph")).toBe("cycle");
    root.unmount();
  });
});
