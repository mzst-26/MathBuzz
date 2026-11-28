import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import fixture from "../../fixtures/unit-rl.json";
import { moduleApi } from "../../lib/api";
import type { StepEventResult, UnitDetail } from "../../lib/module";
import { ExplainResult, contentWords } from "../ExplainCheck";
import { UnitPage } from "../UnitPage";

const doc = (html: string) => { const d = document.createElement("div"); d.innerHTML = html; return d; };
const base: StepEventResult = { ok: true, key_ideas_found: ["reward signal"], key_ideas_missing: ["maximise reward"], key_ideas_total: 2, check_id: "chk1", feedback_value: null };

afterEach(() => { vi.restoreAllMocks(); document.body.innerHTML = ""; });

describe("Check my explanation result", () => {
  it("shows the verdict with right / not quite / missing / tip and the key ideas", () => {
    const d = doc(renderToString(<ExplainResult check={{ ...base, verdict: "not_yet", model_verdict: "not_yet", key_verdict: "partly", right: "You name the reward.", wrong: "Rewards are always immediate.", missing: "Why the agent maximises reward.", tip: "Say what is maximised.", misconception_recorded: true, tutor_unsure: false }} />));
    expect(d.querySelector(".la-xc")?.getAttribute("data-verdict")).toBe("not_yet");
    expect(d.querySelector(".la-xc")?.classList.contains("no")).toBe(true);
    expect(d.textContent).toContain("Not yet.");
    expect(d.textContent).toContain("Not quite: Rewards are always immediate.");
    expect(d.textContent).toContain("Tip: Say what is maximised.");
    expect(d.textContent).toContain("Key ideas you used: reward signal");
    expect(d.textContent).toContain("Key ideas not found in your answer: maximise reward");
    expect(d.textContent).toContain("misconception to revisit");
    expect(d.textContent).toContain("struggling with");
  });

  it("says the tutor isn't sure and shows both verdicts instead of asserting one", () => {
    const d = doc(renderToString(<ExplainResult check={{ ...base, verdict: "correct", model_verdict: "correct", key_verdict: "not_yet", tutor_unsure: true, unsure_reason: "it says correct, but your explanation uses few of the step's key ideas", right: "All of it." }} />));
    const box = d.querySelector(".la-xc")!;
    expect(box.getAttribute("data-verdict")).toBe("unsure");
    expect(box.classList.contains("ok")).toBe(false);
    expect(d.textContent).toContain("The tutor isn't sure.");
    expect(d.textContent).toMatch(/checker says Correct; the key-idea count says Not yet \(1 of 2\)/);
    expect(d.textContent).toContain("not counted against you");
    expect(d.textContent).not.toContain("struggling with");
  });

  it("renders model text as text, never as HTML", () => {
    const d = doc(renderToString(<ExplainResult check={{ ...base, verdict: "partly", right: "<img src=x onerror=alert(1)>" }} />));
    expect(d.querySelector("img")).toBeNull();
  });

  it("👍/👎 posts feedback for the check and shows the choice", async () => {
    const spy = vi.spyOn(moduleApi, "checkFeedback").mockResolvedValue({ ok: true, value: "down" });
    const el = document.createElement("div"); document.body.appendChild(el);
    const root = createRoot(el);
    await act(async () => { root.render(<ExplainResult check={{ ...base, verdict: "partly" }} />); });
    const down = el.querySelector<HTMLButtonElement>('[aria-label="No, not fair"]')!;
    await act(async () => { down.click(); });
    expect(spy).toHaveBeenCalledWith("chk1", -1);
    expect(down.getAttribute("aria-pressed")).toBe("true");
    expect(el.textContent).toContain("Thanks, noted.");
    await act(async () => { root.unmount(); });
  });

  it("the unit page never carries key ideas, and shows a stored check after a reload", async () => {
    expect(JSON.stringify(fixture)).not.toContain("key_ideas");
    const unit = { ...(fixture as unknown as UnitDetail), explain_checks: { s1: { ...base, verdict: "correct", model_verdict: "correct", key_verdict: "correct", right: "Stored check." } } } as UnitDetail;
    const el = document.createElement("div"); document.body.appendChild(el);
    const root = createRoot(el);
    await act(async () => { root.render(<UnitPage moduleId="m1" unit={unit} onAsk={() => {}} onChanged={() => {}} />); });
    await act(async () => { el.querySelector<HTMLButtonElement>("#step-s1 .lm-exp")!.click(); });
    // a stored check opens as its result, with Explain again (nothing blurred until then)
    expect(el.querySelector("#step-s1[data-explaining]")).toBeNull();
    expect(el.querySelector("#step-s1 .la-xc")?.textContent).toContain("Right: Stored check.");
    expect(el.querySelector("#step-s2 .la-xc")).toBeNull();
    await act(async () => { root.unmount(); });
  });

  it("a short attempt shows how many key ideas are missing, never their names", () => {
    const d = doc(renderToString(<ExplainResult check={{ ...base, verdict: "not_yet", key_ideas_found: [], key_ideas_missing: [], key_ideas_missing_count: 2, key_ideas_hidden: true, right: "" }} />));
    expect(d.querySelector(".la-xc-count")?.textContent).toContain("2 more (of 2)");
    expect(d.textContent).not.toContain("maximise reward");
  });

  it("a near-empty explanation is not sent: no check, a friendly prompt instead", async () => {
    expect(contentWords("x")).toBe(0);
    expect(contentWords("it is the thing")).toBe(1);
    expect(contentWords("the reward makes the agent learn")).toBe(4);
    const spy = vi.spyOn(moduleApi, "explainStep");
    const unit = fixture as unknown as UnitDetail;
    const el = document.createElement("div"); document.body.appendChild(el);
    const root = createRoot(el);
    await act(async () => { root.render(<UnitPage moduleId="m1" unit={unit} onAsk={() => {}} onChanged={() => {}} />); });
    await act(async () => { el.querySelector<HTMLButtonElement>("#step-s1 .lm-exp")!.click(); });
    const ta = el.querySelector<HTMLTextAreaElement>("#step-s1 textarea")!;
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
      set.call(ta, "x"); ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const btn = [...el.querySelectorAll<HTMLButtonElement>("#step-s1 button")].find((b) => b.textContent === "Submit")!;
    await act(async () => { btn.click(); });
    expect(spy).not.toHaveBeenCalled();
    expect(el.querySelector("#step-s1 [role=status]")?.textContent).toContain("Add a sentence or two");
    await act(async () => { root.unmount(); });
    spy.mockRestore();
  });

  it("sends the version of the section on screen, so a version held back is judged as shown", async () => {
    const spy = vi.spyOn(moduleApi, "explainStep").mockResolvedValue({ ...base, verdict: "correct" } as never);
    const u = JSON.parse(JSON.stringify(fixture)) as UnitDetail;
    const sec = u.page!.sections.find((s) => (s.steps ?? []).some((st) => st.id === "s1"))! as { revision?: unknown };
    sec.revision = { rev: 3, kind: "explain", label: "Clearer explanation", summary: "", at: 1, by: "refine" };
    const el = document.createElement("div"); document.body.appendChild(el);
    const root = createRoot(el);
    await act(async () => { root.render(<UnitPage moduleId="m1" unit={u} onAsk={() => {}} onChanged={() => {}} />); });
    await act(async () => { el.querySelector<HTMLButtonElement>("#step-s1 .lm-exp")!.click(); });
    const ta = el.querySelector<HTMLTextAreaElement>("#step-s1 textarea")!;
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
      set.call(ta, "the reward makes the agent learn what to do next"); ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const btn = [...el.querySelectorAll<HTMLButtonElement>("#step-s1 button")].find((b) => b.textContent === "Submit")!;
    await act(async () => { btn.click(); });
    expect(spy).toHaveBeenCalledWith(expect.anything(), "s1", expect.any(String), 3);
    await act(async () => { root.unmount(); });
    spy.mockRestore();
  });
});
