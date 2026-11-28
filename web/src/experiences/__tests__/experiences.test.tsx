import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { compile } from "../expr";
import { chordNotes, midiOf, nameOf } from "../music";
import { OrderItems, PredictReveal, SortItems, MatchPairs } from "../PracticeWidgets";
import { ExperienceView } from "../Experience";
import { blocksText } from "../../unit/blocks";

let host: HTMLDivElement;
function mount(el: React.ReactElement) {
  host = document.createElement("div");
  document.body.appendChild(host);
  const root = createRoot(host);
  act(() => root.render(el));
  return root;
}
const btn = (text: string) => [...host.querySelectorAll("button")].find((b) => b.textContent === text)!;
afterEach(() => { host?.remove(); });

describe("expr", () => {
  it("computes with sliders, powers and implicit multiplication", () => {
    expect(compile("a*x^2 + 1")({ a: 2, x: 3 })).toBe(19);
    expect(compile("2x")({ x: 4 })).toBe(8);
    expect(compile("sin(pi/2)")({})).toBeCloseTo(1);
  });
  it("refuses unknown code", () => {
    expect(() => compile("alert(1)")).toThrow();
    expect(() => compile("x;y")).toThrow();
  });
});

describe("music", () => {
  it("maps names and chords", () => {
    expect(midiOf("C4")).toBe(60);
    expect(nameOf(69)).toBe("A4");
    expect(chordNotes("C", "minor")).toEqual([60, 63, 67]);
  });
});

describe("practice widgets", () => {
  it("predict reveals the explanation and reports the guess", () => {
    const report = vi.fn();
    mount(<PredictReveal spec={{ question: "Which falls faster?", options: ["Heavy", "Same"], correct: 1, reveal: "In a vacuum, the same." }} report={report} />);
    expect(host.textContent).not.toContain("In a vacuum");
    act(() => btn("Same").click());
    expect(host.textContent).toContain("In a vacuum");
    expect(report).toHaveBeenCalledWith({ action: "predict", correct: true });
  });
  it("order never starts solved and checks the order", () => {
    const report = vi.fn();
    mount(<OrderItems spec={{ items: ["a", "b", "c"] }} report={report} />);
    const shown = [...host.querySelectorAll("li span")].map((s) => s.textContent);
    expect(shown).not.toEqual(["a", "b", "c"]);
    act(() => btn("Check").click());
    expect(report).toHaveBeenCalledWith({ action: "check", correct: false });
  });
  it("sort puts a held item in a group", () => {
    mount(<SortItems spec={{ buckets: ["Fruit", "Veg"], items: [{ text: "Apple", bucket: "Fruit" }, { text: "Leek", bucket: "Veg" }, { text: "Pear", bucket: "Fruit" }] }} report={() => undefined} />);
    act(() => btn("Apple").click());
    act(() => (host.querySelector(".xp-bucket") as HTMLElement).click());
    expect(host.querySelector(".xp-bucket")!.textContent).toContain("Apple");
  });
  it("match finishes when all pairs are found", () => {
    const report = vi.fn();
    const pairs = [{ left: "H", right: "hydrogen" }, { left: "O", right: "oxygen" }, { left: "C", right: "carbon" }];
    mount(<MatchPairs spec={{ pairs }} report={report} />);
    for (const p of pairs) { act(() => btn(p.left).click()); act(() => btn(p.right).click()); }
    expect(host.textContent).toContain("All matched");
    expect(report).toHaveBeenCalledWith(expect.objectContaining({ action: "finished", correct: true }));
  });
});

describe("host", () => {
  it("shows nothing for an unknown kind", () => {
    mount(<ExperienceView e={{ kind: "rocket", spec: {} }} />);
    expect(host.innerHTML).toBe("");
  });
  it("reads as text for the tutor", () => {
    expect(blocksText([{ type: "experience", experience: { kind: "sort", spec: {}, ask: "Sort the cells" } }])).toContain("Sort the cells");
  });
});
