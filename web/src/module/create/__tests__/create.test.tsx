import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { moduleApi } from "../../../lib/api";
import { CreateForm, buildPrefs } from "../CreateForm";
import { LearningPrefs } from "../LearningPrefs";
import { mockChoices, mockPreview, type PrefsApi } from "../prefsApi";

(globalThis as unknown as { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let root: Root | null = null;
let host: HTMLElement | null = null;
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = null; host = null; vi.restoreAllMocks(); vi.useRealTimers(); });

const mount = async (node: React.ReactElement) => {
  host = document.createElement("div"); document.body.appendChild(host);
  root = createRoot(host);
  await act(async () => { root!.render(node); });
  return host;
};
const flush = async () => { await act(async () => { await vi.advanceTimersByTimeAsync(400); }); };

const fakeApi = (): PrefsApi & { previews: Record<string, unknown>[] } => {
  const previews: Record<string, unknown>[] = [];
  return {
    previews,
    get: () => Promise.resolve(mockChoices),
    preview: (prefs) => { previews.push(prefs); return Promise.resolve(mockPreview(prefs)); },
  };
};

describe("buildPrefs", () => {
  it("keeps the old keys and adds the learning choices as text", () => {
    expect(buildPrefs("python", "beginner", "2026-12-01", { pace: "quick", sessionMinutes: 20 })).toEqual({
      code_language: "python", level: "beginner", deadline: "2026-12-01", pace: "quick", sessionMinutes: "20",
    });
  });
  it("sends only the old keys when the learner chose nothing", () => {
    expect(buildPrefs("auto", "", "", null)).toEqual({ code_language: "auto" });
  });
});

describe("LearningPrefs", () => {
  it("shows plain-word choices with a live preview and no model names", async () => {
    vi.useFakeTimers();
    const api = fakeApi();
    let value = {};
    const el = await mount(<LearningPrefs value={value} onChange={(v) => { value = v; }} api={api} delay={10} />);
    await flush();
    expect(el.textContent).toContain("How do you want to learn?");
    expect(el.textContent).toContain("How quickly do you want to learn?");
    expect(el.textContent).toContain("About 2 minutes to the first lesson, 6 units.");
    expect(el.textContent?.toLowerCase()).not.toMatch(/qwen|gemma|llama|ollama|model/);
    expect(el.querySelectorAll('input[type="radio"]').length).toBe(17);
    expect(el.querySelector<HTMLInputElement>('input[value="steady"]')!.checked).toBe(true);
  });

  it("asks for a new preview when a choice changes", async () => {
    vi.useFakeTimers();
    const api = fakeApi();
    const Wrap = () => {
      const [v, setV] = useState<Record<string, string | number>>({});
      return <LearningPrefs value={v} onChange={setV} api={api} delay={10} />;
    };
    const el = await mount(<Wrap />);
    await flush();
    await act(async () => { el.querySelector<HTMLInputElement>('input[value="short"]')!.click(); });
    await flush();
    expect(api.previews[api.previews.length - 1]).toMatchObject({ length: "short" });
    expect(el.textContent).toContain("3 units");
    await act(async () => { el.querySelector<HTMLInputElement>('input[value="quick"]')!.click(); });
    await flush();
    expect(el.textContent).toContain("About 1 minute to the first lesson, 3 units.");
  });

  it("falls back quietly when the choices cannot be loaded", async () => {
    const api: PrefsApi = { get: () => Promise.reject(new Error("offline")), preview: () => Promise.reject(new Error("offline")) };
    const el = await mount(<LearningPrefs value={{}} onChange={() => {}} api={api} />);
    await act(async () => { await Promise.resolve(); });
    expect(el.textContent).toContain("usual settings");
  });
});

describe("CreateForm", () => {
  it("creates with the old settings straight from the first step", async () => {
    const create = vi.spyOn(moduleApi, "create").mockResolvedValue({ id: "m1" });
    const done = vi.fn();
    const el = await mount(<CreateForm sys={null} prefsApi={fakeApi()} onCreated={done} />);
    const ta = el.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(ta, "Linear algebra");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => { el.querySelector<HTMLButtonElement>("button.pri")!.click(); });
    expect(create).not.toHaveBeenCalled();   // the learning style comes before creating
    expect(el.textContent).toContain("How do you want to learn?");
    await act(async () => { el.querySelector<HTMLButtonElement>("button.pri")!.click(); });
    expect(create).toHaveBeenCalledWith("Linear algebra", [], { code_language: "auto" });
    expect(done).toHaveBeenCalledWith("m1");
  });

  it("asks what to learn before the learning step and sends the choices from it", async () => {
    vi.useFakeTimers();
    const create = vi.spyOn(moduleApi, "create").mockResolvedValue({ id: "m2" });
    const el = await mount(<CreateForm sys={null} prefsApi={fakeApi()} onCreated={() => {}} />);
    const nextBtn = [...el.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Next:"))!;
    await act(async () => { nextBtn.click(); });
    expect(el.querySelector('[role="alert"]')!.textContent).toContain("Say what you want to learn");
    const ta = el.querySelector<HTMLTextAreaElement>("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(ta, "Bayes");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => { [...el.querySelectorAll("button")].find((b) => b.textContent?.startsWith("Next:"))!.click(); });
    await flush();
    expect(el.textContent).toContain("How do you want to learn?");
    await act(async () => { el.querySelector<HTMLInputElement>('input[value="short"]')!.click(); });
    await act(async () => { el.querySelector<HTMLButtonElement>("button.pri")!.click(); });
    expect(create).toHaveBeenCalledWith("Bayes", [], { code_language: "auto", length: "short" });
  });
});
