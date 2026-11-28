import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Section, UnitDetail } from "../../lib/module";
import type { RefineApi, RefinedSection, RefineStatus, Revision } from "../api";
import { RefineChip, RefineContext, useImprovements } from "../Improvements";
import { RefinePanel } from "../RefinePanel";
import { earlierOf, sectionPieces, statusLine } from "../text";
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const step = (id: string, text: string) => ({ id, level: "simple" as const, title: `Step ${id}`, concept_id: null,
  blocks: [{ type: "md" as const, text }] });
function sec(id: string, lead: string, text: string, rev?: number): RefinedSection {
  return { id, nav: id, kind: "teach", heading: `Heading ${id}`, lead, source: null, panel: null, status: "ready",
    steps: [step(`${id}-1`, text)],
    ...(rev !== undefined ? { revision: { rev, kind: "explain", label: "Clearer explanation", summary: "Plain words first.", at: 1, by: "refine" } } : {}) } as RefinedSection;
}
function unit(sections: Section[]): UnitDetail {
  return { id: "u1", position: 0, title: "U", short: "U", kind: "lesson", summary: "", status: "ready", progress: 1, studied: false,
    mastery: 0, concept_ids: [], goal_ids: [], document_ids: [], error: null,
    page: { title: "U", lead: "", tags: [], sections }, step_ratings: {}, explain_checks: {}, answers: {}, exercise_attempts: {} } as unknown as UnitDetail;
}
const rev = (r: number, s: RefinedSection, current: boolean): Revision => ({ rev: r, kind: r ? "explain" : "original", label: r ? "Clearer explanation" : "First version",
  summary: r ? "Plain words first." : "", models: { writer: "qwen2.5:14b", judge: "qwen2.5:7b" }, scores: {}, created_at: 1, current, section: s });

function fakeApi(o: Partial<RefineApi> = {}): RefineApi {
  return {
    status: async () => statusOf({}), saveSettings: async (s) => ({ enabled: true, mode: "balanced", keep_free_gb: 6, ...s }),
    unitRevisions: async () => ({ unit_id: "u1", sections: {} }),
    revisions: async () => ({ unit_id: "u1", section_id: "a", current_rev: 1, revisions: [] }),
    restore: async () => ({ ok: true, rev: 2, changed: true }), improvements: async () => ({ module_id: "m1", items: [] }),
    allowImprove: async () => ({ ok: true }), ...o,
  };
}
function statusOf(o: Partial<RefineStatus>): RefineStatus {
  return { enabled: true, mode: "balanced", keep_free_gb: 6, state: "working", message: "Improving “Discount factor” with qwen2.5-coder:32b — better code",
    current: null, memory: { total: 64e9, available: 30e9, total_gb: 64, available_gb: 30, source: "vm_stat" },
    models: { code: "qwen2.5-coder:32b", explain: "qwen2.5:14b", design: "qwen2.5:14b", checks: "qwen2.5:14b", judge: "qwen2.5:7b" },
    budget_gb: 24, why: ["30 GB free"], foreground: [], accepted: 1, rejected: 0, installed: [], ...o };
}

let host: HTMLDivElement | null = null;
let root: Root | null = null;
afterEach(() => { act(() => root?.unmount()); host?.remove(); host = null; root = null; });
function mount(el: React.ReactNode) {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(el));
}
const until = async (f: () => boolean, ms = 2000) => { const t = Date.now(); while (!f()) { if (Date.now() - t > ms) throw new Error("timed out: " + host?.innerHTML.slice(0, 1200)); await act(() => new Promise((r) => setTimeout(r, 10))); } };
const btn = (text: string) => [...host!.querySelectorAll("button")].find((b) => b.textContent?.includes(text)) as HTMLButtonElement;

// a page stand-in: lead of every section + the chip, as UnitPage renders them
function Harness({ initial, api, viewing, reload }: { initial: UnitDetail; api: RefineApi; viewing: (id: string) => boolean; reload: () => void }) {
  const [u, setU] = useState(initial);
  (globalThis as { setUnit?: (u: UnitDetail) => void }).setUnit = setU;
  const imp = useImprovements(u, reload, { api, isViewing: viewing, pollMs: 15 });
  return (
    <RefineContext.Provider value={imp.ctx}>
      {imp.unit!.page!.sections.map((s) => <section key={s.id} id={s.id}><p className="lead">{s.lead}</p><RefineChip s={s} /></section>)}
    </RefineContext.Provider>
  );
}

describe("improvement UI", () => {
  it("never swaps a section the student is reading: 'Show it' applies it; sections out of view swap at once", async () => {
    const before = unit([sec("a", "old lead a", "x"), sec("b", "old lead b", "y")]);
    const after = unit([sec("a", "new lead a", "x2", 1), sec("b", "new lead b", "y2", 1)]);
    mount(<Harness initial={before} api={fakeApi()} viewing={(id) => id === "a"} reload={() => {}} />);
    const leads = () => [...host!.querySelectorAll(".lead")].map((p) => p.textContent);
    expect(leads()).toEqual(["old lead a", "old lead b"]);
    act(() => (globalThis as unknown as { setUnit: (u: UnitDetail) => void }).setUnit(after));
    expect(leads()).toEqual(["old lead a", "new lead b"]);           // a: held, b: swapped
    const a = host!.querySelector("#a")!;
    expect(a.querySelector(".rf-ready")?.textContent).toContain("A clearer version of this section is ready");
    expect(host!.querySelector("#b .rf-tag")?.textContent).toBe("Improved · Clearer explanation");
    expect(host!.querySelector("#b .rf-sum")?.textContent).toBe("Plain words first.");
    act(() => btn("Show it").click());
    expect(leads()).toEqual(["new lead a", "new lead b"]);
    expect(host!.querySelector(".rf-ready")).toBeNull();
  });

  it("polls for improvements and reloads the unit when one is newer than the page", async () => {
    const reload = vi.fn();
    let revs = {};
    const api = fakeApi({ unitRevisions: async () => ({ unit_id: "u1", sections: revs }) });
    mount(<Harness initial={unit([sec("a", "lead", "x")])} api={api} viewing={() => false} reload={reload} />);
    await act(() => new Promise((r) => setTimeout(r, 60)));
    expect(reload).not.toHaveBeenCalled();
    revs = { a: { rev: 1, kind: "explain", label: "x", summary: "", at: 1, by: "refine", versions: 2 } };
    await until(() => reload.mock.calls.length > 0);
  });

  it("the poll tells the server which section is on screen (the improver leaves it alone)", async () => {
    const seen: (string | null | undefined)[] = [];
    const api = fakeApi({ unitRevisions: async (_u, viewing) => { seen.push(viewing); return { unit_id: "u1", sections: {} }; } });
    mount(<Harness initial={unit([sec("a", "lead", "x"), sec("b", "lead", "y")])} api={api} viewing={(id) => id === "b"} reload={() => {}} />);
    await until(() => seen.length > 0);
    expect(seen[0]).toBe("b");
  });

  it("after going back, the section stays as the student chose until they let it be improved again", async () => {
    const allowImprove = vi.fn(async () => ({ ok: true }));
    const restored = { ...sec("a", "l", "w"), revision: { rev: 2, kind: "restore", label: "Earlier version restored", summary: "Back to version 0",
      at: 1, by: "student" } } as RefinedSection;
    mount(<RefineContext.Provider value={{ unitId: "u1", waiting: {}, show: () => {}, reload: () => {}, api: fakeApi({ allowImprove }) }}>
      <RefineChip s={restored} /></RefineContext.Provider>);
    expect(btn("Go back to the earlier version")).toBeUndefined();
    await act(async () => btn("Let it be improved again").click());
    expect(allowImprove).toHaveBeenCalledWith("u1", "a");
    await until(() => !btn("Let it be improved again"));
    expect(host!.textContent).toContain("It may be improved again");
  });

  it("Compare shows both versions side by side, marks changed steps, and goes back to the earlier one", async () => {
    const old = sec("a", "old lead", "old words");
    const now = sec("a", "new lead", "new words", 1);
    const restore = vi.fn(async () => ({ ok: true, rev: 2, changed: true }));
    const reload = vi.fn();
    const api = fakeApi({ revisions: async () => ({ unit_id: "u1", section_id: "a", current_rev: 1, revisions: [rev(0, old, false), rev(1, now, true)] }), restore });
    mount(<RefineContext.Provider value={{ unitId: "u1", waiting: {}, show: () => {}, reload, api }}><RefineChip s={now} /></RefineContext.Provider>);
    act(() => btn("Compare").click());
    await until(() => !!host!.querySelector(".rf-col")?.textContent?.includes("old words"));
    const cols = [...host!.querySelectorAll(".rf-col")];
    expect(cols[0].textContent).toContain("old words");
    expect(cols[1].textContent).toContain("new words");
    expect(cols[1].querySelector(".rf-step.changed .rf-badge")?.textContent).toBe("changed");
    expect(host!.querySelector("[role=dialog]")?.getAttribute("aria-modal")).toBe("true");
    expect(host!.querySelector<HTMLSelectElement>(".rf-pick select")?.value).toBe("0");
    await act(async () => host!.querySelector<HTMLButtonElement>(".rf-foot button.pri")!.click());
    expect(restore).toHaveBeenCalledWith("u1", "a", 0);
    await until(() => !host!.querySelector("[role=dialog]"));
    await until(() => reload.mock.calls.length > 0);
  });

  it("the chip's 'Go back' restores the newest earlier version without opening the dialog", async () => {
    const restore = vi.fn(async () => ({ ok: true, rev: 3, changed: true }));
    const reload = vi.fn();
    const s1 = sec("a", "l1", "w1", 1), s2 = sec("a", "l2", "w2", 2);
    const api = fakeApi({ revisions: async () => ({ unit_id: "u1", section_id: "a", current_rev: 2,
      revisions: [rev(0, sec("a", "l0", "w0"), false), rev(1, s1, false), rev(2, s2, true)] }), restore });
    mount(<RefineContext.Provider value={{ unitId: "u1", waiting: {}, show: () => {}, reload, api }}><RefineChip s={s2} /></RefineContext.Provider>);
    await act(async () => btn("Go back to the earlier version").click());
    await until(() => reload.mock.calls.length > 0);
    expect(restore).toHaveBeenCalledWith("u1", "a", 1);
    expect(host!.querySelector("[role=dialog]")).toBeNull();
  });

  it("renders nothing without a provider or without an improvement", () => {
    mount(<div><RefineChip s={sec("a", "l", "w", 1)} /><RefineContext.Provider value={{ unitId: "u1", waiting: {}, show: () => {}, reload: () => {}, api: fakeApi() }}><RefineChip s={sec("b", "l", "w")} /></RefineContext.Provider></div>);
    expect(host!.querySelector(".rf")).toBeNull();
  });

  it("dashboard panel: live status line, settings and the improvements list", async () => {
    const saved: unknown[] = [];
    const api = fakeApi({
      saveSettings: async (s) => { saved.push(s); return { enabled: s.enabled ?? true, mode: s.mode ?? "balanced", keep_free_gb: s.keep_free_gb ?? 6 }; },
      improvements: async () => ({ module_id: "m1", items: [
        { unit_id: "u1", unit_title: "Unit 1", section_id: "a", heading: "Discount factor", kind: "code", label: "Better code", accepted: true,
          reason: "accepted", summary: "Idiomatic loop.", rev: 1, models: {}, scores: {}, created_at: Date.now() / 1000 },
        { unit_id: "u1", unit_title: "Unit 1", section_id: "b", heading: "Returns", kind: "design", label: "Richer visuals", accepted: false,
          reason: "the judge called it a tie", summary: "", rev: null, models: {}, scores: {}, created_at: Date.now() / 1000 - 4000 }] }),
    });
    mount(<RefinePanel moduleId="m1" api={api} pollMs={0} />);
    await until(() => !!host!.querySelector(".rf-list"));
    expect(host!.querySelector(".rf-status")?.textContent).toContain("Improving “Discount factor” with qwen2.5-coder:32b — better code");
    expect(host!.querySelector(".rf-memline")?.textContent).toContain("30 GB free of 64 GB");
    // model names only behind the collapsed Advanced toggle
    expect(host!.querySelector(".rf-memline")?.textContent).not.toContain("qwen2.5-coder:32b");
    act(() => [...host!.querySelectorAll("button")].find((b) => b.textContent === "Advanced: which models")!.click());
    expect(host!.querySelector(".rf-whylist")?.textContent).toContain("code: qwen2.5-coder:32b");
    const items = [...host!.querySelectorAll(".rf-list li")];
    expect(items[0].textContent).toContain("Better code: Idiomatic loop.");
    expect(items[1].textContent).toContain("kept as it was: the judge called it a tie");
    expect(items[0].querySelector("a")?.getAttribute("href")).toBe("/m/m1/u/u1#a");
    const thorough = host!.querySelector<HTMLInputElement>('input[value="thorough"]')!;
    await act(async () => thorough.click());
    expect(saved).toContainEqual({ enabled: undefined, mode: "thorough", keep_free_gb: undefined });
    const sw = host!.querySelector<HTMLInputElement>(".rf-switch input")!;
    await act(async () => sw.click());
    expect(saved).toContainEqual({ enabled: false, mode: undefined, keep_free_gb: undefined });
  });

  it("pure helpers", () => {
    const a = sec("a", "l", "same"), b = sec("a", "l", "different");
    expect(sectionPieces(b, a)[0].changed).toBe(true);
    expect(sectionPieces(a, a)[0].changed).toBe(false);
    expect(earlierOf([rev(0, a, false), rev(1, b, true)])?.rev).toBe(0);
    expect(earlierOf([rev(0, a, true), rev(1, b, false), rev(2, a, true)])?.rev).toBe(1);   // restored: compare with the one it replaced
    expect(statusLine(statusOf({ enabled: false }))).toContain("Off");
    expect(statusLine(null)).toBe("Checking…");
  });
});
