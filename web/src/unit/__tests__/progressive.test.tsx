// Section-by-section building (docs/MODULE_SYSTEM.md §2): the unit page renders every ready section in place and a
// compact card for each section still to write; the sidebar/dashboard show the structure with per-section status.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import fixture from "../../fixtures/unit-rl.json";
import mod from "../../fixtures/module-rl.json";
import { moduleApi } from "../../lib/api";
import type { Module, Section, UnitDetail, UnitSummary } from "../../lib/module";
import { SectionsBar, UnitCard } from "../../module/Dashboard";
import { SectionStrip } from "../../module/ModuleShell";
import { unitPending } from "../../module/UnitRoute";
import { sectionPending, UnitPage, unitToc } from "../UnitPage";

const noop = () => {};
const doc = (html: string) => { const d = document.createElement("div"); d.innerHTML = html; return d; };
const base = fixture as unknown as UnitDetail;

/** The fixture with its sections in the given states: "ready" keeps the content, anything else empties it. */
function building(states: Section["status"][], unitStatus: UnitDetail["status"] = "outlined", keep = false): UnitDetail {
  const page = JSON.parse(JSON.stringify(base.page)) as NonNullable<UnitDetail["page"]>;
  page.sections.forEach((s, i) => {
    const st = states[i] ?? "ready";
    s.status = st;
    if (st !== "ready" && !keep) { s.steps = []; s.panel = null; s.table = null; s.questions = undefined; }
    if (st === "planned") { s.queue_position = i + 2; s.planned_steps = [`First step of ${s.nav}`, `Second step of ${s.nav}`]; }
    if (st === "writing") { s.queue_position = 0; s.started_at = Math.floor(Date.now() / 1000) - 7; }
  });
  return { ...base, status: unitStatus, page };
}
const render = (u: UnitDetail) => doc(renderToString(<UnitPage moduleId="m1" unit={u} onAsk={noop} onChanged={noop} />));

afterEach(() => { vi.restoreAllMocks(); document.body.innerHTML = ""; });

describe("progressive unit page", () => {
  it("renders ready sections in place and a compact card for each section still to write", () => {
    const d = render(building(["ready", "writing", "planned", "planned", "planned", "planned", "planned"]));
    expect(d.querySelector("#what-rl-is .step")).not.toBeNull();                 // written: the real section
    expect(d.querySelector("#episode .la-sec-card.writing")?.textContent).toContain("Writing now…");
    expect(d.querySelector('#episode [role="progressbar"]')).not.toBeNull();
    const planned = d.querySelector("#return .la-sec-card.planned")!;
    expect(planned.textContent).toContain("Planned — #4 in the queue");
    expect(planned.querySelector("button.linkish")?.textContent).toBe("Write this now");
    expect(planned.querySelectorAll(".la-sec-steps li").length).toBe(2);
    expect(d.querySelector("#quiz .la-sec-card")).not.toBeNull();                 // the quiz waits too
    // no whole-unit "being written" placeholder once the outline exists, but a one-line summary of the build
    expect(d.textContent).not.toContain("This unit is being written");
    expect(d.querySelector(".la-unit-build")?.textContent).toContain("1 of 7 sections written");
    expect(d.querySelector(".page-head h1")).not.toBeNull();
  });

  it("a failed section offers Try again; a legacy 'generating' section reads as planned", () => {
    const u = building(["ready", "failed", "generating"]);
    u.page!.sections[1].error = "model offline";
    const d = render(u);
    expect(d.querySelector("#episode .la-sec-card.failed")?.textContent).toContain("Couldn't write this section");
    expect(d.querySelector("#episode .la-sec-card button")?.textContent).toBe("Try again");
    expect(d.querySelector("#episode")?.textContent).toContain("model offline");
    expect(d.querySelector("#return .la-sec-card.planned")).not.toBeNull();
  });

  it("a written section being rewritten keeps its content, with a note", () => {
    const u = building(["planned", "ready", "ready", "ready", "ready", "ready", "ready"], "ready", true);
    u.page!.sections[0].queue_position = 2;
    expect(sectionPending(u.page!.sections[0])).toBe(false);
    const d = render(u);
    expect(d.querySelector("#what-rl-is .step")).not.toBeNull();
    expect(d.querySelector("#what-rl-is .la-rewrite")?.textContent).toContain("queued (#2)");
    expect(d.querySelector(".la-unit-build")).toBeNull();
  });

  it("a whole-unit rewrite shows the previous version with a banner", () => {
    const d = render({ ...base, status: "planned" });
    expect(d.querySelector(".la-rewrite")?.textContent).toContain("being planned");
    expect(d.querySelectorAll(".step").length).toBe(8);
  });

  it("table of contents and polling follow the section statuses", () => {
    const u = building(["ready", "writing", "planned", "failed"]);
    expect(unitToc(u.page).slice(0, 4).map((t) => t.status)).toEqual(["ready", "writing", "planned", "failed"]);
    expect(unitPending(u)).toBe(true);
    expect(unitPending({ ...base, status: "ready" })).toBe(false);
    expect(unitPending(building(["ready", "ready", "failed"], "ready"))).toBe(false);
    expect(unitPending({ ...base, status: "planned", page: null })).toBe(true);
  });

  it("Write this now asks the server and reloads the unit", async () => {
    const call = vi.spyOn(moduleApi, "writeNow").mockResolvedValue({ ok: true, status: "planned", queue_position: 1 });
    const reload = vi.fn();
    const el = document.createElement("div"); document.body.appendChild(el);
    const root = createRoot(el);
    const u = building(["ready", "planned"]);
    await act(async () => { root.render(<UnitPage moduleId="m1" unit={u} onAsk={noop} onChanged={noop} onReload={reload} />); });
    const btn = el.querySelector<HTMLButtonElement>("#episode button.linkish")!;
    await act(async () => { btn.click(); });
    expect(call).toHaveBeenCalledWith(u.id, "episode");
    expect(reload).toHaveBeenCalled();
    expect(el.querySelector("#episode [role=alert]")?.textContent).toBe("It is next.");
    await act(async () => { root.unmount(); });
  });
});

describe("structure in the dashboard and sidebar", () => {
  const m = mod as unknown as Module;
  const q = m.units.find((u) => u.id === "u-q") as UnitSummary;
  it("a unit being written shows n/m sections ready", () => {
    const html = renderToString(<UnitCard m={m} u={q} />);
    expect(html).toContain("2/6 sections ready");
    expect(html).toContain("writing 2/6");
    expect(renderToString(<SectionsBar u={{ ...q, sections_total: 0 }} />)).toBe("");
  });
  it("the sidebar strip has one dot per section, linked to it", () => {
    const d = doc(renderToString(<SectionStrip u={q} href={(sid) => `/m/m-rl/u/u-q#${sid}`} />));
    const dots = [...d.querySelectorAll("a.dot")];
    expect(dots.length).toBe(6);
    expect(dots.map((a) => a.className)).toEqual(["dot done", "dot done", "dot gen", "dot", "dot", "dot"]);
    expect(dots[2].getAttribute("href")).toBe("/m/m-rl/u/u-q#exploration");
    expect(d.textContent).toContain("2/6");
    const done = m.units.find((u) => u.id === "u-rl") as UnitSummary;
    expect(renderToString(<SectionStrip u={done} href={() => "#"} />)).toBe("");
  });
});
