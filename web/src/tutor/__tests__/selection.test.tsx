import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { realTutorApi, type TutorEvent } from "../api";
import { Dock } from "../Dock";
import { SelectionChip } from "../SelectionAsk";
import { SEL_ACTIONS, quoteOf } from "../quickActions";
import { anchorOf, askContextFromAnchor, kindOfBlock, useSelectionAsk, wholeBlockAt, type SelectionAnchor } from "../../unit/selection";

let el: HTMLDivElement;
let root: Root;
const page = `
<section class="sec" id="sec1"><div class="step" id="step-s1"><h3>Step 1: the mean</h3>
  <div class="blk" data-block="0" data-kind="text"><p id="para">A centroid is the mean of its points.</p></div>
  <div class="blk" data-block="1" data-kind="visual" tabindex="0"><figure aria-label="Clusters with centroids"><svg><text>A</text></svg><button id="inner">play</button></figure></div>
  <div class="blk" data-block="2" data-kind="code"><pre id="code">x = mean(p)</pre></div>
  <div class="noread"><p id="chrome">Listen</p></div>
</div></section><p id="outside">not in a step</p>`;

beforeEach(() => {
  Element.prototype.scrollTo = Element.prototype.scrollTo || (() => {});
  el = document.createElement("div"); document.body.appendChild(el); root = createRoot(el);
});
afterEach(async () => { await act(async () => { root.unmount(); }); vi.restoreAllMocks(); vi.useRealTimers(); document.body.innerHTML = ""; });

const area = () => { const d = document.createElement("div"); d.innerHTML = page; document.body.appendChild(d); return d; };

describe("anchors", () => {
  it("builds the anchor of a text selection from the step, section and block", () => {
    const d = area();
    const a = anchorOf(d, "u1", d.querySelector("#para")!.firstChild, "the mean of its points")!;
    expect(a).toMatchObject({ unitId: "u1", sectionId: "sec1", stepId: "s1", blockIndex: 0, kind: "text", text: "the mean of its points", specSummary: "" });
  });
  it("marks code as code and takes a visual block whole with its summary", () => {
    const d = area();
    expect(anchorOf(d, "u1", d.querySelector("#code")!.firstChild, "mean(p)")!.kind).toBe("code");
    const v = anchorOf(d, "u1", d.querySelector("svg"), "", true)!;
    expect(v).toMatchObject({ kind: "visual", blockIndex: 1, specSummary: "Clusters with centroids" });
  });
  it("ignores text outside a step and in the page chrome, and cuts long text", () => {
    const d = area();
    expect(anchorOf(d, "u1", d.querySelector("#outside")!.firstChild, "not in a step")).toBeNull();
    expect(anchorOf(d, "u1", d.querySelector("#chrome")!.firstChild, "Listen")).toBeNull();
    expect(anchorOf(d, "u1", d.querySelector("#para")!.firstChild, "z".repeat(5000))!.text.length).toBe(1500);
  });
  it("guesses a block kind when the wrapper does not say", () => {
    const d = document.createElement("div"); d.innerHTML = '<div id="a"><table><tr><td>1</td></tr></table></div><div id="b"><canvas></canvas></div>';
    expect(kindOfBlock(d.querySelector("#a"))).toBe("table");
    expect(kindOfBlock(d.querySelector("#b"))).toBe("chart");
  });
  it("selects a visual by click and by Enter on the block itself, not by its buttons", () => {
    const d = area();
    const block = d.querySelector<HTMLElement>('[data-kind="visual"]')!;
    expect(wholeBlockAt(d, d.querySelector("svg"))).toBe(block);
    expect(wholeBlockAt(d, d.querySelector("#inner"))).toBeNull();
    expect(wholeBlockAt(d, block, true)).toBe(block);
    expect(wholeBlockAt(d, d.querySelector("svg"), true)).toBeNull();
    expect(wholeBlockAt(d, d.querySelector("#para"))).toBeNull();
  });
});

function Harness({ onAsk }: { onAsk: (c: ReturnType<typeof askContextFromAnchor>) => void }) {
  const ref = (globalThis as { __ref?: { current: HTMLElement | null } }).__ref!;
  const { selection, clear, holdFocus } = useSelectionAsk(ref, "u1");
  return <SelectionChip selection={selection} onAsk={onAsk} onClear={clear} holdFocus={holdFocus} />;
}

describe("the Ask about this chip", () => {
  it("appears after a click on a visual, asks with the anchor and then hides", async () => {
    const d = area();
    (globalThis as { __ref?: unknown }).__ref = { current: d };
    const onAsk = vi.fn();
    await act(async () => { root.render(<Harness onAsk={onAsk} />); });
    expect(el.querySelector(".sel-chip")).toBeNull();
    await act(async () => { d.querySelector("svg")!.dispatchEvent(new MouseEvent("click", { bubbles: true })); });
    const chip = el.querySelector<HTMLButtonElement>(".sel-chip")!;
    expect(chip.getAttribute("aria-label")).toBe("Ask the tutor about this visual");
    await act(async () => { chip.click(); });
    expect(onAsk).toHaveBeenCalledOnce();
    const ctx = onAsk.mock.calls[0][0];
    expect(ctx.selection).toMatchObject({ unitId: "u1", stepId: "s1", kind: "visual", blockIndex: 1 });
    expect(ctx.title).toBe("Step 1: the mean");
    expect(el.querySelector(".sel-chip")).toBeNull();
  });
  it("Enter on the focused visual block shows the chip, Alt+Shift+A asks, Escape hides", async () => {
    const d = area();
    (globalThis as { __ref?: unknown }).__ref = { current: d };
    const onAsk = vi.fn();
    await act(async () => { root.render(<Harness onAsk={onAsk} />); });
    const block = d.querySelector<HTMLElement>('[data-kind="visual"]')!;
    await act(async () => { block.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); });
    expect(el.querySelector(".sel-chip")).not.toBeNull();
    await act(async () => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); });
    expect(el.querySelector(".sel-chip")).toBeNull();
    await act(async () => { block.dispatchEvent(new KeyboardEvent("keydown", { key: " ", bubbles: true })); });
    await act(async () => { document.dispatchEvent(new KeyboardEvent("keydown", { key: "A", code: "KeyA", altKey: true, shiftKey: true })); });
    expect(onAsk).toHaveBeenCalledOnce();
  });
  it("shows for a text selection after the selection settles", async () => {
    vi.useFakeTimers();
    const d = area();
    (globalThis as { __ref?: unknown }).__ref = { current: d };
    await act(async () => { root.render(<Harness onAsk={() => {}} />); });
    const text = d.querySelector("#para")!.firstChild!;
    const range = document.createRange(); range.setStart(text, 2); range.setEnd(text, 12);
    getSelection()!.removeAllRanges(); getSelection()!.addRange(range);
    await act(async () => { document.dispatchEvent(new Event("selectionchange")); vi.advanceTimersByTime(300); });
    expect(el.querySelector(".sel-chip")).not.toBeNull();
    getSelection()!.removeAllRanges();
    await act(async () => { document.dispatchEvent(new Event("selectionchange")); vi.advanceTimersByTime(300); });
    expect(el.querySelector(".sel-chip")).toBeNull();
  });
});

describe("the tutor with a selection", () => {
  const anchor: SelectionAnchor = { unitId: "u1", sectionId: "sec1", stepId: "s1", blockIndex: 0, kind: "text", text: "the mean of its points", specSummary: "" };
  const mount = async () => {
    vi.spyOn(realTutorApi, "models").mockResolvedValue({ models: [], default: null, auto: null, auto_name: "", compare_ok: false });
    vi.spyOn(realTutorApi, "quick").mockResolvedValue({ chips: [] });
    await act(async () => { root.render(<Dock open onClose={() => {}} spaceId="sp1" about={{ title: "Step 1: the mean", text: "A centroid", conceptId: null, selection: anchor } as never} aboutKey={1} />); });
  };
  const btn = (t: string) => [...el.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent === t)!;

  it("quotes the selection, offers the seven actions and sends the selection with the action", async () => {
    const ask = vi.spyOn(realTutorApi, "ask").mockImplementation(async (_s, _t, _c, _x, _e, on: (e: TutorEvent) => void) => { on({ type: "done", message_id: "m1", content: "ok" }); });
    await mount();
    expect(el.querySelector(".tt-selq blockquote")!.textContent).toContain("the mean of its points");
    expect([...el.querySelectorAll(".tt-selact button")].map((b) => b.textContent)).toEqual(SEL_ACTIONS.map((a) => a.label));
    await act(async () => { btn("Go deeper").click(); });
    expect(ask.mock.calls[0][4].selection).toMatchObject({ ...anchor, action: "deeper" });
    await act(async () => { btn("Related concepts").click(); });
    expect(ask.mock.calls[1][4].selection).toMatchObject({ action: "related" });
  });
  it("Draw it draws the selected text and Improve files a request", async () => {
    const draw = vi.spyOn(realTutorApi, "draw").mockResolvedValue({ spec: { type: "bars", title: "t", labels: ["a"], values: [1] }, message_id: "m2", content: "drawn", model: null });
    const improve = vi.spyOn(realTutorApi, "improve").mockResolvedValue({ ok: true, queued: true });
    await mount();
    await act(async () => { btn("Draw it").click(); });
    expect(draw.mock.calls[0][1].focus).toBe("the mean of its points");
    await act(async () => { btn("Improve this material").click(); });
    expect(improve).toHaveBeenCalledWith(expect.objectContaining({ sectionId: "sec1" }));
    expect(el.textContent).toContain("background improver");
  });
  it("Clear stops sending the selection", async () => {
    const ask = vi.spyOn(realTutorApi, "ask").mockImplementation(async (_s, _t, _c, _x, _e, on: (e: TutorEvent) => void) => { on({ type: "done", message_id: "m1", content: "ok" }); });
    await mount();
    await act(async () => { btn("Clear").click(); });
    expect(el.querySelector(".tt-selq")).toBeNull();
    const box = el.querySelector<HTMLTextAreaElement>("#tt-q")!;
    await act(async () => { Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(box, "hi"); box.dispatchEvent(new Event("input", { bubbles: true })); });
    await act(async () => { el.querySelector<HTMLFormElement>(".tt-form")!.requestSubmit(); });
    expect(ask.mock.calls[0][4].selection).toBeNull();
  });
  it("shortens a long quote", () => { expect(quoteOf({ text: "w ".repeat(300), specSummary: "", kind: "text" }).length).toBeLessThanOrEqual(220); });
});
