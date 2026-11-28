import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";

const rec = { moduleId: "m-eig", placementTaken: false, needed: [
  { skill: "straight-lines", title: "Straight lines", reason: "Eigenvectors are found by solving simultaneous equations." },
  { skill: "simultaneous-equations", title: "Simultaneous equations", reason: "Matrices stand for linked equations." }] };
const req = vi.fn(async () => rec);
vi.mock("../../lib/api", () => ({ req: (...a: unknown[]) => (req as (...x: unknown[]) => Promise<unknown>)(...a) }));
const { FundamentalsNudge } = await import("../FundamentalsNudge");
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement | null = null;
afterEach(() => { host?.remove(); host = null; localStorage.clear(); req.mockClear(); });
const mount = async (id = "m-eig") => {
  host = document.createElement("div");
  document.body.appendChild(host);
  await act(async () => createRoot(host!).render(<FundamentalsNudge moduleId={id} />));
  await act(async () => { await new Promise((r) => setTimeout(r, 5)); });
};

describe("FundamentalsNudge", () => {
  it("lists the skills with reasons and remembers Not now", async () => {
    await mount();
    const d = host!.querySelector('[role="dialog"]')!;
    expect(d.textContent).toContain("Build the foundations first?");
    expect(d.textContent).toContain("Straight lines");
    expect(d.textContent).toContain("solving simultaneous equations");
    expect(d.textContent).toContain("Take the 2-minute placement check");
    expect(document.activeElement?.textContent).toBe("Take the fundamentals");
    const notNow = [...d.querySelectorAll("button")].find((b) => b.textContent === "Not now")!;
    await act(async () => notNow.click());
    expect(host!.querySelector('[role="dialog"]')).toBeNull();
    expect(localStorage.getItem("mb:nudge:m-eig")).toBe("1");
    host!.remove();
    await mount();
    expect(host!.querySelector('[role="dialog"]')).toBeNull();
    expect(req).toHaveBeenCalledTimes(1);
  });
  it("closes on Escape and stays quiet on the fundamentals module", async () => {
    await mount();
    await act(async () => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); });
    expect(host!.querySelector('[role="dialog"]')).toBeNull();
    expect(localStorage.getItem("mb:nudge:m-eig")).toBe("1");
    host!.remove(); localStorage.clear(); req.mockClear();
    await mount("fundamentals");
    expect(req).not.toHaveBeenCalled();
  });
});
