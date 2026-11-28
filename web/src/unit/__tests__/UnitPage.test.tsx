import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import fixture from "../../fixtures/unit-rl.json";
import type { UnitDetail, VisualKind } from "../../lib/module";
import { cleanSpeech, readableBlocks, sayOf } from "../../lib/speech";
import { texToSpeech } from "../md";
import { previewUnit } from "../preview-fixture";
import { UnitPage, unitToc } from "../UnitPage";
import { describeVisual, groupPeriod, layerNodes, niceTicks } from "../visuals";

const noop = () => {};
const render = (unit: UnitDetail) => renderToString(<UnitPage moduleId="m1" unit={unit} onAsk={noop} onChanged={noop} />);
const doc = (html: string) => { const d = document.createElement("div"); d.innerHTML = html; return d; };

describe("UnitPage smoke render", () => {
  it("renders the raw fixture in Study Hub markup", () => {
    const d = doc(render(fixture as unknown as UnitDetail));
    expect(d.querySelector(".page-head h1")?.textContent).toBe("RL learns from rewards, not from correct answers");
    expect(d.querySelectorAll(".page-head .tag").length).toBe(2);
    expect(d.querySelector(".ladder")).toBeNull();   // the level tags on each step explain themselves
    const secs = [...d.querySelectorAll("section.sec")];
    expect(secs.map((s) => s.id)).toEqual(["what-rl-is", "episode", "return", "explore", "code", "cheatsheet", "quiz"]);
    expect(secs[0].getAttribute("data-title")).toBe("What RL is");
    expect(secs[0].querySelector(".wrap.two > .lesson")).not.toBeNull();
    expect(secs[0].querySelector(".wrap.two > .panel.stick.noread")).not.toBeNull();
    expect(d.querySelector("#code > .wrap:not(.two)")).not.toBeNull(); // no panel → full width
    expect(d.querySelectorAll(".step").length).toBe(8);
    expect(d.querySelector("#step-s4 .lvl.m")?.textContent).toBe("Building up");
    expect(d.querySelector("#step-s5 .lvl.h")?.textContent).toBe("Harder");
    expect(d.querySelector('#step-s1 [data-r="got"]')?.getAttribute("aria-pressed")).toBe("true"); // from step_ratings
    expect(d.querySelectorAll(".sec-head .listen").length).toBe(7);
    expect(d.querySelectorAll(".step .slisten.sask").length).toBe(8);
    expect(d.querySelector(".eq[data-say] .katex")).not.toBeNull();
    expect(d.querySelector(".eq.work")).not.toBeNull();
    expect(d.querySelector(".cw")).not.toBeNull();
    expect(d.querySelector(".note")).not.toBeNull();
    expect(d.querySelector(".warn")).not.toBeNull();
    expect(d.querySelector(".check .lm-conf")).not.toBeNull();
    expect(d.querySelectorAll('.check[data-qid="q-fixture-1"] .opts button').length).toBe(4);
    expect(d.querySelector('.check[data-qid="q-fixture-2"] input')).not.toBeNull();
    expect(d.querySelector("#quiz .quiz-score")?.textContent).toBe("0 / 2");
    expect(d.querySelectorAll("#quiz .quiz .check").length).toBe(2);
    expect(d.querySelector("#cheatsheet .tbl table")).not.toBeNull();
    expect(d.querySelectorAll(".code .cl.hl").length).toBeGreaterThanOrEqual(2);
    expect(d.querySelectorAll(".code-notes li").length).toBe(3);
    expect(d.querySelector(".exercise textarea")).not.toBeNull();
    expect(d.querySelector(".la-done button")?.textContent).toContain("Mark this unit as studied");
    // maths gets spoken words for read-aloud
    expect(d.querySelector(".katex[data-say]")).not.toBeNull();
  });

  it("renders every block type and every visual kind (fixture + preview extras)", () => {
    const unit = previewUnit();
    const html = render(unit);
    const d = doc(html);
    const kinds = new Set([...d.querySelectorAll<HTMLElement>("[data-kind]")].map((e) => e.dataset.kind));
    const all: VisualKind[] = ["cycle", "flow", "cards", "table", "sequence", "plot", "bars", "grid", "process", "code"];
    for (const k of all) expect(kinds, `visual kind ${k}`).toContain(k);
    const blocks = new Set(unit.page!.sections.flatMap((s) => s.steps.flatMap((st) => st.blocks.map((b) => b.type))));
    for (const b of ["md", "equation", "worked", "check", "code", "note", "warn", "goal", "table", "visual", "exercise"]) expect(blocks).toContain(b);
    // figures are accessible
    for (const f of d.querySelectorAll(".vfig")) {
      expect(f.getAttribute("role")).toBe("img");
      expect(f.getAttribute("aria-label")).toBeTruthy();
      const desc = d.querySelector(`#${f.getAttribute("aria-describedby")}`);
      expect(desc?.textContent?.length).toBeGreaterThan(5);
    }
    // the cycle: two boxes, two arrows, labelled with maths
    const cyc = d.querySelector('[data-kind="cycle"]')!;
    expect(cyc.querySelectorAll('svg rect[stroke-width="3"]').length).toBe(2);
    expect(cyc.querySelectorAll("svg .vedge polygon").length).toBe(2);
    expect(cyc.textContent).toContain("Environment");
    expect(cyc.querySelectorAll(".vchip").length).toBe(3);
    // the sequence: arrows before each reward (S0 A0 → R1 S1 A1 → R2 S2 …)
    expect(d.querySelectorAll('[data-kind="sequence"] .vseq em').length).toBe(2);
    // plot: slider, readout evaluated at the default value
    expect(d.querySelector('[data-kind="plot"] input[type=range]')).not.toBeNull();
    expect(d.querySelector('[data-kind="plot"] .vreadout')?.textContent).toContain("0.349");
    // staged code: 3 stage dots, stage 1 highlights line 1
    expect(d.querySelectorAll('[data-kind="code"] .vdots button').length).toBe(3);
    expect(d.querySelector('[data-kind="code"] .cl.hl')?.getAttribute("data-n")).toBe("1");
    // sections still to write: writing (with progress), planned (queue position, Write this now), failed (Try again)
    expect(d.querySelector("#later .la-spin")).not.toBeNull();
    expect(d.querySelector('#later [role="progressbar"]')).not.toBeNull();
    expect(d.querySelector("#next .la-sec-card")?.textContent).toContain("#4 in the queue");
    expect(d.querySelector("#next button.linkish")?.textContent).toBe("Write this now");
    expect(d.querySelectorAll("#next .la-sec-steps li").length).toBe(2);
    expect(d.querySelector("#broken button")?.textContent).toBe("Try again");
    expect(d.querySelector("#broken")?.textContent).toContain("didn't pass the checks");
    // the page is safe: no scripts or inline handlers from content
    expect(html).not.toMatch(/<script|onerror=|onclick=/i);
  });

  it("shows a progress placeholder while the page is generating", () => {
    const u = { ...(fixture as unknown as UnitDetail), page: null, status: "generating" as const, progress: 0.4 };
    const d = doc(render(u));
    expect(d.querySelector("h1")?.textContent).toBe(u.title);
    expect(d.querySelector('[role="progressbar"]')?.getAttribute("aria-valuenow")).toBe("40");
    const f = doc(render({ ...u, status: "failed", error: "model offline" }));
    expect(f.querySelector(".warn")?.textContent).toContain("model offline");
  });

  it("builds the table of contents", () => {
    expect(unitToc((fixture as unknown as UnitDetail).page).map((t) => t.label)).toEqual(["What RL is", "State, action, reward", "Return and discounting", "Explore vs exploit", "Lab code walkthrough", "Cheat sheet", "Quiz"]);
    expect(unitToc(null)).toEqual([]);
  });
});

describe("read-aloud text", () => {
  it("reads steps with equations via data-say and skips controls", () => {
    const d = doc(render(fixture as unknown as UnitDetail));
    document.body.appendChild(d);
    const step = d.querySelector<HTMLElement>("#step-s4")!;
    const text = cleanSpeech(sayOf(step));
    expect(text).toContain("G sub t equals R sub t plus 1");
    expect(text).toContain("Quick check");
    expect(text).not.toMatch(/How did this step go|Explain it back|Listen|Building up/);
    const sec = d.querySelector<HTMLElement>("#return")!;
    expect(readableBlocks(sec).map((b) => b.className.split(" ")[0])).toEqual(["lead", "step", "step"]);
    d.remove();
  });

  it("turns TeX into words", () => {
    expect(texToSpeech("S_{t+1}")).toBe("S sub t plus 1 ,");
    expect(texToSpeech("\\frac{R_{\\max}}{1-\\gamma}")).toBe("R sub max over 1 minus gamma");
    expect(texToSpeech("\\gamma^2")).toBe("gamma squared");
    expect(texToSpeech("Q(s,a)")).toBe("Q of s comma a");
    expect(texToSpeech("0 \\le \\gamma \\le 1")).toBe("0 is at most gamma is at most 1");
  });
});

describe("layout helpers", () => {
  it("finds the repeating group period of a sequence", () => {
    expect(groupPeriod(["state", "action", "reward", "state", "action", "reward", "state", ""])).toBe(3);
    expect(groupPeriod(["a", "b", "c"])).toBe(0);
    expect(groupPeriod(["", "", ""])).toBe(0);
  });
  it("layers a flow chart and ignores back edges", () => {
    const L = layerNodes(
      [{ id: "a", label: "" }, { id: "b", label: "" }, { id: "c", label: "" }, { id: "d", label: "" }],
      [{ from: "a", to: "b" }, { from: "b", to: "c" }, { from: "a", to: "c" }, { from: "c", to: "b" }, { from: "c", to: "d" }],
    );
    expect([L.get("a"), L.get("b"), L.get("c"), L.get("d")]).toEqual([0, 1, 2, 3]);
  });
  it("makes nice ticks", () => {
    expect(niceTicks(0, 20, 4)).toEqual([0, 5, 10, 15, 20]);
    expect(niceTicks(0, 1, 5)).toEqual([0, 0.2, 0.4, 0.6, 0.8, 1]);
  });
  it("describes visuals in words", () => {
    const p = (fixture as unknown as UnitDetail).page!;
    expect(describeVisual(p.sections[0].panel!)).toContain("Agent to Environment (action A sub t)");
  });
});
