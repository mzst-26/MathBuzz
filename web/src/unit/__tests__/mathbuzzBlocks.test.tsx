// the unit renderer shows the MathBuzz components for the two fundamentals block types
import { describe, expect, it, vi } from "vitest";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { BlockView } from "../blocks";
import type { Block } from "../../lib/module";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("../../mathbuzz/UnitBlocks", () => ({
  MathBuzzWidgetBlock: ({ skillId }: { skillId: string }) => <div data-testid="mb-widget">{skillId}</div>,
  MathBuzzQuizBlock: ({ skillId }: { skillId: string }) => <div data-testid="mb-quiz">{skillId}</div>,
}));

async function mount(b: Block) {
  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  await act(async () => { root.render(<BlockView b={b} />); });
  return host;
}

describe("MathBuzz unit blocks", () => {
  it("renders the widget component for mathbuzz-widget", async () => {
    const host = await mount({ type: "mathbuzz-widget", skill: "fractions" });
    expect(host.querySelector('[data-testid="mb-widget"]')?.textContent).toBe("fractions");
  });
  it("renders the quiz component for mathbuzz-quiz", async () => {
    const host = await mount({ type: "mathbuzz-quiz", skill: "quadratics" });
    expect(host.querySelector('[data-testid="mb-quiz"]')?.textContent).toBe("quadratics");
  });
  it("renders nothing without a skill", async () => {
    const host = await mount({ type: "mathbuzz-quiz" });
    expect(host.innerHTML).toBe("");
  });
});
