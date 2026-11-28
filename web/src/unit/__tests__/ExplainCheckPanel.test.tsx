import { act, useRef, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, moduleApi } from "../../lib/api";
import type { StepEventResult } from "../../lib/module";
import { ExplainCheckPanel, blurRegion } from "../ExplainCheckPanel";

const GOOD = "The agent learns from a reward signal and picks actions that maximise the total reward over time";
let root: Root | null = null;
let host: HTMLElement;
afterEach(async () => { if (root) await act(async () => { root!.unmount(); }); root = null; vi.restoreAllMocks(); localStorage.clear(); document.body.innerHTML = ""; });

function Harness({ onClose = () => {}, startOpen = true }: { onClose?: () => void; startOpen?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(startOpen);
  return (
    <div className="step" ref={ref} id="region">
      <h3>Rewards</h3>
      <p id="secret">Secret step text about rewards.</p>
      <div className="lm-rate"><button type="button" id="opener" onClick={() => setOpen(true)}>Explain it back</button></div>
      {open ? <ExplainCheckPanel unitId="u1" stepId="s1" rev={2} regionRef={ref} onClose={() => { setOpen(false); onClose(); }} /> : null}
    </div>
  );
}
async function mount(props?: { onClose?: () => void; startOpen?: boolean }) {
  host = document.createElement("div"); document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => { root!.render(<Harness {...props} />); });
}
const q = <T extends Element = HTMLElement>(sel: string) => host.querySelector<T>(sel)!;
const btn = (label: string) => Array.from(host.querySelectorAll("button")).find((b) => b.textContent?.startsWith(label)) as HTMLButtonElement | undefined;
const type = async (text: string) => {
  const ta = q<HTMLTextAreaElement>("textarea");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(ta, text);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  });
};
const done: StepEventResult = { ok: true, verdict: "partly", right: "You named the reward.", missing: "Why it is maximised.", check_id: "c1", key_ideas_found: [], key_ideas_missing: [] };

describe("Explain it back: blur", () => {
  it("blurs the step text while active, keeps it in the DOM, hides it from screen readers, leaves the panel readable", async () => {
    await mount();
    const secret = q("#secret");
    expect(secret.isConnected).toBe(true);
    expect(secret.textContent).toContain("Secret step text");
    expect(secret.hasAttribute("data-xblur")).toBe(true);
    expect(secret.getAttribute("aria-hidden")).toBe("true");
    expect(secret.hasAttribute("inert")).toBe(true);
    expect(q("h3").hasAttribute("data-xblur")).toBe(true);
    expect(q(".xc-panel").hasAttribute("data-xblur")).toBe(false);
    expect(q(".xc-panel").closest("[aria-hidden]")).toBeNull();
  });

  it("moves focus to the answer box and has Submit and Cancel, no Save and no Check", async () => {
    await mount();
    expect(document.activeElement).toBe(q("textarea"));
    expect(btn("Submit")).toBeTruthy();
    expect(btn("Cancel")).toBeTruthy();
    expect(host.textContent).not.toMatch(/Save explanation|Check my explanation/);
    expect(btn("Save")).toBeUndefined();
    expect(btn("Check")).toBeUndefined();
  });

  it("blurRegion restores what was there before", () => {
    const region = document.createElement("div");
    region.innerHTML = '<p id="a" aria-hidden="false">x</p><div id="keep"><textarea></textarea></div>';
    const undo = blurRegion(region, [region.querySelector("textarea")!]);
    expect(region.querySelector("#a")!.getAttribute("aria-hidden")).toBe("true");
    expect(region.querySelector("#keep")!.hasAttribute("data-xblur")).toBe(false);
    undo();
    expect(region.querySelector("#a")!.getAttribute("aria-hidden")).toBe("false");
    expect(region.querySelector("#a")!.hasAttribute("inert")).toBe(false);
    expect(region.hasAttribute("data-explaining")).toBe(false);
  });
});

describe("Explain it back: cancel", () => {
  it("Cancel unblurs, closes, saves nothing and returns focus to the opener", async () => {
    const spy = vi.spyOn(moduleApi, "explainStep");
    const closed = vi.fn();
    await mount({ onClose: closed, startOpen: false });
    await act(async () => { q("#opener").focus(); q("#opener").click(); });
    expect(document.activeElement).toBe(q("textarea"));
    await type("something half written");
    await act(async () => { btn("Cancel")!.click(); });
    expect(closed).toHaveBeenCalledTimes(1);
    expect(spy).not.toHaveBeenCalled();
    expect(q("#secret").hasAttribute("data-xblur")).toBe(false);
    expect(q("#secret").hasAttribute("aria-hidden")).toBe(false);
    expect(document.activeElement).toBe(host.querySelector("#opener"));
    expect(host.querySelector(".xc-panel")).toBeNull();
  });

  it("Escape cancels the same way", async () => {
    const closed = vi.fn();
    await mount({ onClose: closed });
    await act(async () => { q("textarea").dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
    expect(closed).toHaveBeenCalledTimes(1);
    expect(q("#secret").hasAttribute("data-xblur")).toBe(false);
  });
});

describe("Explain it back: submit", () => {
  it("saves, checks automatically, unblurs and shows the result", async () => {
    const spy = vi.spyOn(moduleApi, "explainStep").mockResolvedValue(done);
    await mount();
    await type(GOOD);
    await act(async () => { btn("Submit")!.click(); });
    expect(spy).toHaveBeenCalledWith("u1", "s1", GOOD, 2);
    expect(localStorage.getItem("la:explain:u1:s1")).toBe(GOOD);
    expect(q("#secret").hasAttribute("data-xblur")).toBe(false);
    expect(q("#secret").hasAttribute("aria-hidden")).toBe(false);
    expect(host.textContent).toContain("Partly there.");
    expect(host.textContent).toContain("Right: You named the reward.");
    expect(host.textContent).toContain("Not found in your answer: Why it is maximised.");
    expect(host.querySelector("textarea")).toBeNull();
    expect(document.activeElement).toBe(q(".xc-out"));
    expect(btn("Explain again")).toBeTruthy();
  });

  it("stays blurred while the check is running", async () => {
    let finish: (r: StepEventResult) => void = () => {};
    vi.spyOn(moduleApi, "explainStep").mockReturnValue(new Promise<StepEventResult>((r) => { finish = r; }));
    await mount();
    await type(GOOD);
    await act(async () => { btn("Submit")!.click(); });
    expect(q("#secret").hasAttribute("data-xblur")).toBe(true);
    expect(btn("Checking…")!.disabled).toBe(true);
    expect(btn("Cancel")!.disabled).toBe(true);
    await act(async () => { finish(done); });
    expect(q("#secret").hasAttribute("data-xblur")).toBe(false);
  });

  it("does not send an empty or too short answer and stays blurred", async () => {
    const spy = vi.spyOn(moduleApi, "explainStep");
    await mount();
    await act(async () => { btn("Submit")!.click(); });
    expect(host.textContent).toContain("Write your explanation first.");
    await type("yes it is");
    await act(async () => { btn("Submit")!.click(); });
    expect(host.textContent).toContain("Add a sentence or two");
    expect(spy).not.toHaveBeenCalled();
    expect(q("#secret").hasAttribute("data-xblur")).toBe(true);
  });

  it("a saved-but-unchecked answer (slow checker) is said plainly and offers another try", async () => {
    vi.spyOn(moduleApi, "explainStep").mockResolvedValue({ ok: true, verdict: null, check_pending: true, feedback: "Saved. The checker took too long this time. Submit again later to get it checked." } as unknown as StepEventResult);
    await mount();
    await type(GOOD);
    await act(async () => { btn("Submit")!.click(); });
    expect(host.textContent).toContain("Saved.");
    expect(host.textContent).toContain("took too long");
    expect(host.textContent).not.toContain("Not yet");
    expect(q("#secret").hasAttribute("data-xblur")).toBe(false);
    expect(btn("Try again")).toBeTruthy();
  });

  it("a network error unblurs, keeps the answer saved and says so", async () => {
    vi.spyOn(moduleApi, "explainStep").mockRejectedValue(new Error("offline"));
    await mount();
    await type(GOOD);
    await act(async () => { btn("Submit")!.click(); });
    expect(localStorage.getItem("la:explain:u1:s1")).toBe(GOOD);
    expect(host.textContent).toContain("Saved on this device");
    expect(q("#secret").hasAttribute("data-xblur")).toBe(false);
  });

  it("a 422 from the server keeps the box and the blur", async () => {
    vi.spyOn(moduleApi, "explainStep").mockRejectedValue(new ApiError(422, "Write a sentence or two first."));
    await mount();
    await type(GOOD);
    await act(async () => { btn("Submit")!.click(); });
    expect(host.textContent).toContain("Write a sentence or two first.");
    expect(q("#secret").hasAttribute("data-xblur")).toBe(true);
  });

  it("Explain again blurs once more", async () => {
    vi.spyOn(moduleApi, "explainStep").mockResolvedValue(done);
    await mount();
    await type(GOOD);
    await act(async () => { btn("Submit")!.click(); });
    await act(async () => { btn("Explain again")!.click(); });
    expect(q("#secret").hasAttribute("data-xblur")).toBe(true);
    expect(document.activeElement).toBe(q("textarea"));
  });
});

describe("Explain it back: css", () => {
  it("keeps the blur under reduced motion and only drops the fade", async () => {
    // @ts-expect-error node built-in, only the test runner loads it
    const fs = await import("node:fs");
    const css: string = fs.readFileSync("src/unit/ExplainCheck.css", "utf8");
    expect(css).toMatch(/\[data-xblur\]\{filter:blur\(/);
    const reduced = css.slice(css.indexOf("prefers-reduced-motion"));
    expect(reduced).toContain("transition:none");
    expect(reduced).not.toMatch(/filter:\s*none/);
  });
});
