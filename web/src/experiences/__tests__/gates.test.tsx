import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Instrument } from "../MusicWidgets";
import { PlayBack } from "../PlayBack";
import { ShowWork } from "../ShowWork";
import { hasReadableText, requiredBlocks } from "../../unit/activity";
import { studyGate, tocStatus } from "../../unit/UnitPage";
import type { Block, UnitPage } from "../../lib/module";

let host: HTMLDivElement;
function mount(el: React.ReactElement) {
  host = document.createElement("div");
  document.body.appendChild(host);
  act(() => createRoot(host).render(el));
}
afterEach(() => { host?.remove(); });

describe("the chords on the keys follow the ask", () => {
  it("shows one button per chord and lights only the chosen chord", () => {
    mount(<Instrument spec={{ octaves: 2, start: "C4", highlight: [], sequence: [{ label: "C", notes: ["C4", "E4", "G4"] }, { label: "Am", notes: ["A4", "C5", "E5"] }] }} report={vi.fn()} />);
    const labels = [...host.querySelectorAll("[role=radio]")].map((b) => b.textContent);
    expect(labels).toEqual(["C", "Am"]);
    expect(host.querySelectorAll(".xp-w.on, .xp-b.on").length).toBe(3);
    const am = host.querySelectorAll<HTMLElement>("[role=radio]")[1];
    act(() => am.click());
    expect([...host.querySelectorAll(".xp-w.on i")].map((i) => i.textContent).sort()).toEqual(["A", "C", "E"]);
  });
});

describe("practice widgets", () => {
  it("play-back offers listening first and recording", () => {
    mount(<PlayBack spec={{ prompt: "", tempo: 80, expected: [{ label: "C", notes: ["C4", "E4", "G4"] }] }} report={vi.fn()} />);
    expect(host.textContent).toMatch(/Hear it first/);
    expect(host.textContent).toMatch(/Record/);
  });
  it("show-work cannot ask for feedback before there is work", () => {
    mount(<ShowWork spec={{ brief: "Draw a cube", criteria: ["It has three faces"], mode: "both", subject: "art" }} report={vi.fn()} />);
    const send = [...host.querySelectorAll("button")].find((b) => /Get feedback/.test(b.textContent ?? ""))!;
    expect(send.disabled).toBe(true);
  });
});

describe("what must be done before a step counts", () => {
  const blocks: Block[] = [
    { type: "md", text: "Read this" },
    { type: "experience", experience: { kind: "play-back", spec: {} } },
    { type: "experience", experience: { kind: "fretboard", spec: {} } },
    { type: "exercise", exercise: { id: "e1", title: "t", prompt: "p", lang: "python", starter: "", runnable: true } as never },
  ];
  it("lists the activities to try", () => { expect(requiredBlocks(blocks)).toEqual([1, 3]); });
  it("knows when there is nothing to read aloud", () => {
    expect(hasReadableText(blocks)).toBe(true);
    expect(hasReadableText([{ type: "visual" }, { type: "experience", experience: { kind: "x", spec: {} } }])).toBe(false);
    expect(hasReadableText([{ type: "md", text: "  " }])).toBe(false);
  });
  const page = (status: string, steps: string[]) => ({ sections: [{ id: "a", kind: "teach", status, steps: steps.map((id) => ({ id })) }] }) as unknown as UnitPage;
  it("blocks studied while a section is unwritten or too few steps are rated", () => {
    expect(tocStatus({ status: "writing" } as never)).toBe("writing");
    expect(studyGate(page("writing", ["1"]), {})).toMatch(/still being written/);
    expect(studyGate(page("ready", ["1", "2", "3", "4", "5"]), { 1: "got" })).toMatch(/1 of 5/);
    expect(studyGate(page("ready", ["1", "2", "3", "4", "5"]), { 1: "got", 2: "got", 3: "shaky", 4: "lost" })).toBe("");
  });
});
