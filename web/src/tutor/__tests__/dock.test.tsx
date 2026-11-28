import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { realTutorApi, type ChartSpec, type TutorEvent } from "../api";
import { Dock } from "../Dock";
import { DrawIt, functionPoints } from "../DrawIt";
import { drawFocus, nextQuizMode } from "../quickActions";

let el: HTMLDivElement;
let root: Root;
const models = { models: [{ id: "qwen3.5:9b", name: "Qwen3.5 9B", parameter_size: "9B", size_bytes: 1 }, { id: "gemma3:4b", name: "Gemma3 4B", parameter_size: "4B", size_bytes: 1 }], default: "qwen3.5:9b", auto: "qwen3.5:9b", auto_name: "Qwen3.5 9B", compare_ok: true };

beforeEach(() => {
  Element.prototype.scrollTo = Element.prototype.scrollTo || (() => {});
  vi.spyOn(realTutorApi, "models").mockResolvedValue(models);
  vi.spyOn(realTutorApi, "quick").mockResolvedValue({ chips: [
    { id: "maths.smaller-example", label: "Give me a smaller numeric example", kind: "ask", strategy: "worked_example" },
    { id: "maths.quiz-me", label: "Quiz me on this", kind: "quiz", strategy: null },
    { id: "maths.draw-it", label: "Draw it", kind: "draw", strategy: null },
  ] });
  el = document.createElement("div"); document.body.appendChild(el);
  root = createRoot(el);
});
afterEach(async () => { await act(async () => { root.unmount(); }); vi.restoreAllMocks(); document.body.innerHTML = ""; localStorage.clear(); });

const mount = async () => { await act(async () => { root.render(<Dock open onClose={() => {}} spaceId="sp1" about={{ title: "Discounting", text: "gamma", conceptId: null }} aboutKey={1} />); }); };
const button = (sel: string, text: string) => [...el.querySelectorAll<HTMLButtonElement>(sel)].find((b) => b.textContent === text)!;

describe("tutor dock", () => {
  it("model picker shows Auto with its model, chips come from the assistant profile, quiz mode sticks", async () => {
    const ask = vi.spyOn(realTutorApi, "ask").mockImplementation(async (_s, _t, _c, _x, _e, on: (e: TutorEvent) => void) => { on({ type: "done", message_id: "m1", content: "ok" }); });
    await mount();
    const select = el.querySelector<HTMLSelectElement>("#tt-model")!;
    expect([...select.options].map((o) => o.textContent)).toEqual(["Auto · Balanced tutor (Q9b)", "Balanced tutor · Q9b · needs 12 GB RAM", "Fast tutor · G4b · needs 6 GB RAM"]);
    expect(el.querySelector<HTMLElement>(".tt-cmp")!.hidden).toBe(false);
    expect([...el.querySelectorAll(".tt-quick button")].map((b) => b.textContent)).toEqual(["Give me a smaller numeric example", "Quiz me on this", "Draw it"]);
    await act(async () => { select.value = "gemma3:4b"; select.dispatchEvent(new Event("change", { bubbles: true })); });
    await act(async () => { button(".tt-quick button", "Quiz me on this").click(); });
    expect(ask.mock.calls[0][4]).toMatchObject({ model: "gemma3:4b", chip: "maths.quiz-me", mode: "quiz" });
    const box = el.querySelector<HTMLTextAreaElement>("#tt-q")!;
    await act(async () => { const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!; set.call(box, "0.75"); box.dispatchEvent(new Event("input", { bubbles: true })); });
    await act(async () => { el.querySelector<HTMLFormElement>(".tt-form")!.requestSubmit(); });
    expect(ask.mock.calls[1][4]).toMatchObject({ chip: null, mode: "quiz" });
    expect(localStorage.getItem("la:tt-model")).toBe("gemma3:4b");
  });

  it("Compare answers are blind until the vote, then the names are revealed", async () => {
    vi.spyOn(realTutorApi, "compare").mockImplementation(async (_s, _b, on: (e: TutorEvent) => void) => {
      on({ type: "compare_side", side: "A" }); on({ type: "token", side: "A", text: "First." });
      on({ type: "compare_side", side: "B" }); on({ type: "token", side: "B", text: "Second." });
      on({ type: "done", message_id: "m2", content: "First.", content_b: "Second.", compare_id: "c1" });
    });
    const vote = vi.spyOn(realTutorApi, "vote").mockResolvedValue({ vote: "B", a_model: "gemma3:4b", b_model: "qwen3.5:9b", a_name: "Gemma3 4B", b_name: "Qwen3.5 9B", winner: "qwen3.5:9b" });
    await mount();
    await act(async () => { el.querySelector<HTMLInputElement>("#tt-cmp")!.click(); });
    expect(el.querySelector(".tt-saved")!.textContent).toMatch(/^Compare is on/);
    await act(async () => { button(".tt-quick button", "Give me a smaller numeric example").click(); });
    expect([...el.querySelectorAll(".tt-ab")].map((p) => p.textContent)).toEqual(["Answer A", "Answer B"]);
    expect(el.textContent).not.toContain("Gemma3 4B was");
    expect(el.querySelector(".tt-fbk")).toBeNull();
    await act(async () => { el.querySelector<HTMLButtonElement>('.tt-vote [data-vote="B"]')!.click(); });
    expect(vote).toHaveBeenCalledWith("c1", "B");
    expect(el.querySelector(".tt-reveal")!.textContent).toBe("A was Gemma3 4B, B was Qwen3.5 9B. Vote saved: see Models for the scores.");
    expect(el.querySelector<HTMLButtonElement>('.tt-vote [data-vote="A"]')!.disabled).toBe(true);
  });

  it("Draw it draws the validated spec and Memory commands show a saved line", async () => {
    const spec: ChartSpec = { type: "flow", title: "RL loop", nodes: ["Agent", "Environment"], edges: [[0, 1, "action"], [1, 0, "reward"]] };
    const draw = vi.spyOn(realTutorApi, "draw").mockResolvedValue({ spec, message_id: "m3", content: "I drew a flow chart: RL loop.", model: "qwen3.5:9b" });
    vi.spyOn(realTutorApi, "ask").mockImplementation(async (_s, _t, _c, _x, _e, on: (e: TutorEvent) => void) => {
      on({ type: "memory_saved", ok: true, text: "I prefer short answers." }); on({ type: "done", message_id: null, content: "", memory_only: true });
    });
    await mount();
    await act(async () => { button(".tt-quick button", "Draw it").click(); });
    expect(draw.mock.calls[0][1]).toMatchObject({ focus: "Discounting", step: "Discounting" });
    expect(el.querySelector(".tt-fig figcaption")!.textContent).toBe("RL loop");
    expect(el.querySelector(".tt-edges")!.textContent).toBe("Arrows: Agent → Environment (action); Environment → Agent (reward)");
    const box = el.querySelector<HTMLTextAreaElement>("#tt-q")!;
    await act(async () => { const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!; set.call(box, "I prefer short answers"); box.dispatchEvent(new Event("input", { bubbles: true })); });
    await act(async () => { el.querySelector<HTMLFormElement>(".tt-form")!.requestSubmit(); });
    expect([...el.querySelectorAll(".tt-saved")].map((p) => p.textContent)).toContain('Saved to memory: "I prefer short answers."');
    expect(el.querySelectorAll(".tt-msg.bot").length).toBe(1);
  });

  it("Models and Memory views use the Study Hub text", async () => {
    vi.spyOn(realTutorApi, "board").mockResolvedValue({ models: [
      { id: "qwen3.5:9b", name: "Qwen3.5 9B", in_use: true, auto_pick: true, up: 3, n: 4, rate: 5 / 8, games: 0, win_rate: null, elo: 1000, speed: 41.6, score: 5 / 8, ratings: 4 },
    ], auto: "qwen3.5:9b", in_use: "qwen3.5:9b", auto_line: "Auto uses Qwen3.5 9B: the default until a model has 10 ratings.", adjustments: [{ model: "qwen3.5:9b", name: "Qwen3.5 9B", rules: [{ reason: "long", label: "Too long", n: 3, action: "shorter answers" }] }] });
    const reset = vi.spyOn(realTutorApi, "resetAdapt").mockResolvedValue({ ok: true });
    vi.spyOn(realTutorApi, "memory").mockResolvedValue({ items: [{ id: "a", kind: "good-answer", label: "Helpful answer", text: "A function chart helped: Gamma Series", source: "feedback", page: "u1", step: "Powers of gamma", used: 7, pinned: false, created: 1, last: null, shared: false }], count: 1, matches: 1, cap: 500, learner: [] });
    await mount();
    await act(async () => { button(".tt-views button", "Models").click(); });
    const card = el.querySelector('.tt-mcard[data-model="qwen3.5:9b"]')!;
    expect(card.querySelector(".tt-mtop")!.textContent).toBe("Balanced tutorQ9bin use12 GB RAM");   // a persona and the memory it needs, no model name
    expect(card.querySelector(".tt-mstat")!.textContent).toBe("👍 3/4 · 42 tok/s");
    expect(card.querySelector(".tt-meter")!.getAttribute("aria-valuenow")).toBe("63");
    expect(el.querySelector(".tt-adapt")!.textContent).toContain("shorter answers (Too long × 3)");
    await act(async () => { el.querySelector<HTMLButtonElement>(".tt-reset")!.click(); });
    expect(reset).toHaveBeenCalledWith("qwen3.5:9b");
    await act(async () => { button(".tt-views button", "Memory").click(); });
    expect(el.querySelector(".tt-memcount")!.textContent).toBe("1 memory");
    expect(el.querySelector(".tt-memmeta")!.textContent).toBe('step "Powers of gamma" · from your ratings · used 7×');
    await act(async () => { button(".tt-memtools button", "Forget everything").click(); });
    expect(el.querySelector<HTMLElement>(".tt-confirm")!.hidden).toBe(false);
  });
});

describe("Draw it and chips", () => {
  it("re-samples a function with lib/expr and falls back to the server points", () => {
    const spec = { type: "function" as const, title: "Line", expr: "2x+1", x: [0, 1] as [number, number], points: [[0, 9], [1, 9]] as [number, number][], xlabel: "x", ylabel: "y" };
    const pts = functionPoints(spec);
    expect(pts.length).toBe(200);
    expect(pts[199][1]).toBeCloseTo(3);
    expect(functionPoints({ ...spec, expr: "nonsense(((" })).toEqual(spec.points);
    const html = renderToString(<DrawIt id="1" spec={{ type: "bars", title: "<b>T</b>", labels: ["<i>a</i>"], values: [2] }} />);
    expect(html).not.toContain("<b>T</b>");
    expect(html).toContain("&lt;b&gt;T&lt;/b&gt;");
  });
  it("quiz mode and the Draw it focus", () => {
    expect(nextQuizMode(false, { id: "q", label: "Quiz me", kind: "quiz", strategy: null })).toBe(true);
    expect(nextQuizMode(true, null)).toBe(true);
    expect(nextQuizMode(true, { id: "s", label: "Simpler", kind: "ask", strategy: null })).toBe(false);
    expect(drawFocus("", "Bellman equation")).toBe("Bellman equation");
  });
});
