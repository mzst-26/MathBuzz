import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { trustLabel, type ResearchApi, type ResearchSource } from "../api";
import { NeedsContext } from "../NeedsContext";
import { ResearchSettings } from "../ResearchSettings";
import { SourcesList } from "../SourcesList";
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let root: Root | null = null;
let host: HTMLElement | null = null;
async function mount(el: React.ReactElement) {
  host = document.createElement("div"); document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => { root!.render(el); });
  return host;
}
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = null; host = null; });

const src = (o: Partial<ResearchSource>): ResearchSource => ({ id: "a", kind: "web", title: "Wiki", url: "https://en.wikipedia.org/wiki/X",
  trust: "established", label: "Open encyclopedia", chunkIds: [], documentId: "a", ...o });

describe("trustLabel", () => {
  it("says what each source is", () => {
    expect(trustLabel(src({}))).toBe("Sourced");
    expect(trustLabel(src({ trust: "uncertain" }))).toBe("Source not verified");
    expect(trustLabel(src({ kind: "model", trust: "uncertain" }))).toBe("Not checked against a source");
  });
});

describe("SourcesList", () => {
  it("links only https addresses and labels trust", async () => {
    const el = await mount(<SourcesList sources={[src({}), src({ id: "b", title: "Bad", url: "javascript:alert(1)" }),
      src({ id: "m", kind: "model", title: "Model", url: "", trust: "uncertain" })]} />);
    const links = el.querySelectorAll("a");
    expect(links).toHaveLength(1);
    expect(links[0].getAttribute("href")).toBe("https://en.wikipedia.org/wiki/X");
    expect(el.textContent).toContain("Not checked against a source");
    expect(el.textContent).toContain("Sourced");
  });
  it("renders nothing for no sources", async () => {
    const el = await mount(<SourcesList sources={[]} />);
    expect(el.innerHTML).toBe("");
  });
});

describe("ResearchSettings", () => {
  const api = (): ResearchApi => ({
    settings: async () => ({ webEnabled: false, sites: [{ domain: "openstax.org", name: "OpenStax", label: "Textbooks" }] }),
    setWeb: vi.fn(async (webEnabled: boolean) => ({ webEnabled, sites: [] })),
    last: async () => ({ result: null }), find: async () => { throw new Error("no"); }, answer: async () => { throw new Error("no"); },
  });
  it("is off by default, explains privacy and saves the switch", async () => {
    const a = api();
    const el = await mount(<ResearchSettings api={a} />);
    const box = el.querySelector("input[type=checkbox]") as HTMLInputElement;
    expect(box.checked).toBe(false);
    expect(el.textContent).toContain("never sent");
    expect(el.textContent).toContain("OpenStax");
    await act(async () => { box.click(); });
    expect(a.setWeb).toHaveBeenCalledWith(true);
    expect((el.querySelector("input[type=checkbox]") as HTMLInputElement).checked).toBe(true);
  });
});

describe("NeedsContext", () => {
  it("sends only the answered questions", async () => {
    const send = vi.fn();
    const el = await mount(<NeedsContext questions={["Which book?", "Goal?"]} onSubmit={send} />);
    const button = el.querySelector("button") as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    const areas = el.querySelectorAll("textarea");
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
      set.call(areas[1], "Pass the exam");
      areas[1].dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => { (el.querySelector("form") as HTMLFormElement).requestSubmit(); });
    expect(send).toHaveBeenCalledWith([{ question: "Goal?", answer: "Pass the exam" }]);
  });
});
