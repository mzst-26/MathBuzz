import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Feedback, FeedbackSpace } from "../../kit/Feedback";
import type { EngagementApi, Insights, LearnerProfile, Recommendation } from "../api";
import { EngagementCentre } from "../EngagementCentre";
import { recommendationLine, retentionLabel, timeText } from "../text";
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let root: Root | null = null;
let host: HTMLElement | null = null;
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = null; host = null; });
async function mount(node: React.ReactNode) {
  host = document.createElement("div"); document.body.appendChild(host); root = createRoot(host);
  await act(async () => { root!.render(node); });
  await act(async () => { await Promise.resolve(); });
}
const click = async (el: Element | null) => { await act(async () => { (el as HTMLElement).click(); }); };

const rec: Recommendation = { pace: "steady", chunk: "medium", difficulty: "same", evidence: "assumed", basis: ["too few answers so far"] };
const item = (id: string, name: string, evidence: "demonstrated" | "assumed" = "demonstrated") => ({ conceptId: id, name, evidence, corrected: false, why: "2 of 5 answers correct" });
const profile: LearnerProfile = { understood: [item("a", "Mean")], struggling: [item("b", "Variance")], gaps: [item("c", "Bayes", "assumed")], misconceptions: [], revisionDue: [], curious: [], recommendation: { ...rec }, corrections: {} };
const insights: Insights = { reviseNext: [{ conceptId: "b", name: "Variance", reason: "2 of 5 answers correct", evidence: "demonstrated", action: "revise" }], teachNext: [], repeatedDifficulties: [], recommendation: { ...rec }, empty: false };

function fakeApi(o: Partial<EngagementApi> = {}): EngagementApi {
  return {
    profile: async () => profile, insights: async () => insights, timeline: async () => ({ items: [{ t: 1, kind: "question", text: "question: why" }] }),
    event: async () => ({ ok: true }), feedback: async () => ({ ok: true }), correct: async () => ({ ok: true }),
    exportData: async () => ({}), deleteData: async () => ({ ok: true, deleted: 3 }),
    settings: async () => ({ retentionDays: 0, choices: [0, 30, 90], groups: [] }), setRetention: async (d: number) => ({ retentionDays: d, removed: 0 }),
    ...o,
  } as EngagementApi;
}

describe("text helpers", () => {
  it("words the recommendation, retention and time", () => {
    expect(recommendationLine({ ...rec, pace: "thorough", chunk: "small", difficulty: "easier" })).toBe("A slower, thorough pace, small pieces, easier questions first.");
    expect(retentionLabel(0)).toBe("Keep until I delete");
    expect(retentionLabel(90)).toBe("Keep 90 days");
    expect(timeText(100, 100_000 + 7_200_000)).toBe("2 h ago");
  });
});

describe("Feedback", () => {
  it("renders nothing without a space and a labelled group with one", () => {
    expect(renderToString(<Feedback target={{ kind: "step", id: "s1" }} />)).toBe("");
    const html = renderToString(<FeedbackSpace.Provider value="sp1"><Feedback target={{ kind: "step", id: "s1" }} label="this step" /></FeedbackSpace.Provider>);
    expect(html).toContain('aria-label="Feedback on this step"');
    expect(html).toContain('aria-pressed="false"');
  });

  it("saves a thumbs up at once", async () => {
    const feedback = vi.fn().mockResolvedValue({ ok: true });
    await mount(<Feedback spaceId="sp1" target={{ kind: "section", id: "x", unitId: "u1" }} api={{ feedback }} />);
    await click(document.querySelector("[data-v=up]"));
    expect(feedback).toHaveBeenCalledWith("sp1", { kind: "section", id: "x", unitId: "u1" }, "up", "");
    expect(document.querySelector("[data-v=up]")?.getAttribute("aria-pressed")).toBe("true");
  });

  it("thumbs down opens an optional note that is sent separately", async () => {
    const feedback = vi.fn().mockResolvedValue({ ok: true });
    await mount(<Feedback spaceId="sp1" target={{ kind: "tutor", id: "m1" }} api={{ feedback }} />);
    await click(document.querySelector("[data-v=down]"));
    expect(feedback).toHaveBeenCalledWith("sp1", { kind: "tutor", id: "m1" }, "down", "");
    const input = document.querySelector("input") as HTMLInputElement;
    expect(input).toBeTruthy();
    expect(document.querySelector(`label[for="${input.id}"]`)).toBeTruthy();
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
      set.call(input, "too fast"); input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await click(document.querySelector(".fb-note button"));
    expect(feedback).toHaveBeenLastCalledWith("sp1", { kind: "tutor", id: "m1" }, "down", "too fast");
  });

  it("says so when saving fails", async () => {
    await mount(<Feedback spaceId="sp1" target={{ kind: "video", id: "v" }} api={{ feedback: vi.fn().mockRejectedValue(new Error("x")) }} />);
    await click(document.querySelector("[data-v=up]"));
    expect(document.querySelector("[role=status]")?.textContent).toBe("Could not save.");
  });
});

describe("EngagementCentre", () => {
  it("shows insights before the profile, with evidence marks", async () => {
    await mount(<EngagementCentre spaceId="sp1" api={fakeApi()} />);
    const text = document.body.textContent ?? "";
    expect(text.indexOf("Revise next")).toBeGreaterThan(-1);
    expect(text.indexOf("Revise next")).toBeLessThan(text.indexOf("Your learner profile"));
    expect(text).toContain("Shown by your work");
    expect(text).toContain("Assumed");
  });

  it("sends a correction from This is wrong", async () => {
    const correct = vi.fn().mockResolvedValue({ ok: true });
    await mount(<EngagementCentre spaceId="sp1" api={fakeApi({ correct })} />);
    const wrong = Array.from(document.querySelectorAll("button")).filter((b) => b.textContent === "This is wrong");
    await click(wrong[1]);
    const fix = Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "I understand it");
    await click(fix!);
    expect(correct).toHaveBeenCalledWith("sp1", "b", "understood");
  });

  it("asks before deleting, and cancel deletes nothing", async () => {
    const deleteData = vi.fn().mockResolvedValue({ ok: true, deleted: 3 });
    await mount(<EngagementCentre spaceId="sp1" api={fakeApi({ deleteData })} />);
    await click(Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Delete all my learner data")!);
    expect(document.querySelector("[role=alertdialog]")?.textContent).toContain("This cannot be undone");
    await click(Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Cancel")!);
    expect(deleteData).not.toHaveBeenCalled();
    await click(Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Delete all my learner data")!);
    await click(Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Yes, delete")!);
    expect(deleteData).toHaveBeenCalledWith("sp1", undefined);
    expect(document.body.textContent).toContain("Deleted 3 records.");
  });

  it("deletes one kind and changes the retention", async () => {
    const deleteData = vi.fn().mockResolvedValue({ ok: true, deleted: 1 });
    const setRetention = vi.fn().mockResolvedValue({ retentionDays: 30, removed: 0 });
    await mount(<EngagementCentre spaceId="sp1" api={fakeApi({ deleteData, setRetention })} />);
    await click(Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Delete these")!);
    await click(Array.from(document.querySelectorAll("button")).find((b) => b.textContent === "Yes, delete")!);
    expect(deleteData).toHaveBeenCalledWith("sp1", "events");
    const select = document.querySelector("#eg-retention") as HTMLSelectElement;
    await act(async () => { select.value = "30"; select.dispatchEvent(new Event("change", { bubbles: true })); });
    expect(setRetention).toHaveBeenCalledWith(30);
  });

  it("shows an error when the data cannot load", async () => {
    await mount(<EngagementCentre spaceId="sp1" api={fakeApi({ profile: async () => { throw new Error("x"); } })} />);
    expect(document.querySelector("[role=alert]")?.textContent).toContain("Could not load");
  });
});

import { streak, week } from "../Coach";
describe("coach", () => {
  const s = (t: number, min: number, focus: "good" | "low" = "good") => ({ t, unitId: "u", unitTitle: "U", plannedMin: 25, activeSec: min * 60, wallSec: min * 60, pauses: 0, sectionsReached: 1, sectionsTotal: 3, focus, endedBy: "learner" });
  it("sums the week and counts the streak", () => {
    const now = 20 * 86400 + 3600;
    const list = [s(now - 60, 20), s(now - 86400, 10, "low"), s(now - 2 * 86400, 30)];
    const w = week(list, now);
    expect(w.length).toBe(7);
    expect(Math.round(w[6].min)).toBe(20);
    expect(w[5].focus).toBe("low");
    expect(streak(list, now)).toBe(3);
  });
});
