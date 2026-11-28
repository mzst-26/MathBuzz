import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AssistantCardData, AssistantChoice, AssistantsApi, ModuleAssistant } from "../api";
import { AssistantBadge, AssistantPanel } from "../AssistantBadge";
import { AssistantCard } from "../AssistantCard";
import { badgeText, choiceOf, modelLine, pickerStateOf, rolesText, whyLine } from "../text";
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function card(id: string, title: string, kind: AssistantCardData["kind"] = "subject"): AssistantCardData {
  return {
    id, name: title.replace(" tutor", ""), title, summary: `${title} summary`, kind, extends: null,
    differences: [`${title} difference one`, `${title} difference two`],
    workflow: [{ step: "read", label: "Read the section", minutes: 10 }, { step: "explain", label: "Explain it back", minutes: 0 }],
    tools: [{ id: "sympy", name: "SymPy" }], checks: ["numeric"], quick_actions: ["Check my working"], avoid: [],
  };
}
const cards = [card("general", "General tutor", "fallback"), card("maths", "Maths tutor"), card("programming", "Programming tutor"),
  card("algebra", "Algebra tutor"), card("exam", "Exam coach", "overlay")];

function assistant(o: Partial<ModuleAssistant> = {}): ModuleAssistant {
  return {
    module_id: "m1", primary: "maths", secondary: "programming", overlay: null, method: "blend",
    method_text: "Your course mixes two subjects", source: "auto", label: "Maths tutor + Programming",
    why: ["machine learning", "matlab"], exam_why: [], scores: [], override: {}, card: cards[1],
    secondary_card: cards[2], overlay_card: null, quick_actions: [], tools: [], ...o,
  };
}
function fakeApi(o: Partial<AssistantsApi> = {}): AssistantsApi & { sent: AssistantChoice[] } {
  const sent: AssistantChoice[] = [];
  return {
    sent,
    list: async () => ({ assistants: cards }),
    get: async () => assistant(),
    set: async (_m, c) => {
      sent.push(c);
      return assistant({ primary: "physics", secondary: null, overlay: "exam", source: "student", method: "student",
        label: "Physics tutor + Exam coach", card: cards[3], secondary_card: null, overlay_card: cards[4] });
    },
    ...o,
  };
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
const until = async (f: () => boolean, ms = 2000) => {
  const t = Date.now();
  while (!f()) {
    if (Date.now() - t > ms) throw new Error("timed out: " + host?.innerHTML.slice(0, 1200));
    await act(() => new Promise((r) => setTimeout(r, 10)));
  }
};
const btn = (text: string) => [...document.querySelectorAll("button")].find((b) => b.textContent?.includes(text)) as HTMLButtonElement;
const radio = (value: string, name: "p" | "e") =>
  [...document.querySelectorAll<HTMLInputElement>("input[type=radio]")].find((r) => r.value === value && r.name.endsWith(`-${name}`))!;

describe("text helpers", () => {
  it("builds the badge text and the why line", () => {
    expect(badgeText(null)).toBe("loading");
    expect(badgeText(assistant())).toBe("Maths tutor + Programming");
    expect(whyLine(assistant())).toBe("Your course mixes two subjects: “machine learning”, “matlab”.");
    expect(whyLine(assistant({ source: "student" }))).toBe("You chose this assistant.");
  });
  it("maps the override to picker state and back to a POST body", () => {
    const s = pickerStateOf(assistant({ override: { profile: "physics", exam: false } }));
    expect(s).toEqual({ profile: "physics", secondary: "auto", exam: "off" });
    expect(choiceOf(s)).toEqual({ profile: "physics", secondary: null, exam: false });
    expect(choiceOf({ profile: "auto", secondary: "none", exam: "auto" })).toEqual({ profile: "auto", secondary: "none", exam: null });
  });
});

describe("specialist text", () => {
  it("says whether the tiny model is trained and what it handles", () => {
    expect(modelLine({ model: "mathbuzz-tiny-algebra", trained: true })).toBe("Fine-tuned 0.6B model · trained");
    expect(modelLine({ model: "mathbuzz-tiny-algebra", trained: false })).toBe("Fine-tuned 0.6B model · not trained yet (uses qwen3:1.7b)");
    expect(rolesText(["tutor", "summary"])).toBe("tutor & summaries");
  });
  it("shows the model line and chips on a specialist card", () => {
    const c = { ...cards[1], model: "mathbuzz-tiny-algebra", trained: false, modelRoles: ["tutor", "summary"], visuals: ["graph"] };
    mount(<AssistantCard card={c} compact />);
    const text = host!.textContent ?? "";
    expect(text).toContain("not trained yet (uses qwen3:1.7b)");
    expect(text).toContain("tutor & summaries");
    expect(text).toContain("numeric");
    expect(text).toContain("graph");
  });
});

describe("AssistantCard", () => {
  it("shows what the assistant does differently, its workflow and its tools", () => {
    mount(<AssistantCard card={cards[1]} role="Main" />);
    const text = host!.textContent ?? "";
    expect(text).toContain("Maths tutor");
    expect(text).toContain("What it does differently");
    expect(text).toContain("Maths tutor difference one");
    expect(text).toContain("Read the section");
    expect(text).toContain("10 min");
    expect(text).toContain("SymPy");
    expect(text).toContain("Check my working");
  });
  it("compact cards leave out the workflow and tools", () => {
    mount(<AssistantCard card={cards[1]} compact />);
    expect(host!.textContent).not.toContain("Read the section");
    expect(host!.textContent).not.toContain("SymPy");
  });
});

describe("AssistantBadge", () => {
  it("shows the assistant and changes it through the picker", async () => {
    const api = fakeApi();
    const changed = vi.fn();
    mount(<AssistantBadge moduleId="m1" api={api} onChange={changed} />);
    await until(() => (host!.textContent ?? "").includes("Maths tutor + Programming"));
    expect(host!.textContent).toContain("Assistant: Maths tutor + Programming");
    act(() => btn("change").click());
    await until(() => !!document.querySelector("[role=dialog]") && !!radio("algebra", "p"));
    expect(document.querySelector("[role=dialog]")!.textContent).toContain("routes each unit to the best specialist");
    expect(radio("exam", "p")).toBeUndefined();
    act(() => radio("algebra", "p").click());
    expect(document.querySelector(".as-dialog [data-assistant=algebra]")).not.toBeNull();
    act(() => radio("on", "e").click());
    await act(async () => btn("Save").click());
    await until(() => (host!.textContent ?? "").includes("Physics tutor + Exam coach"));
    expect(api.sent).toEqual([{ profile: "algebra", secondary: null, exam: true }]);
    expect(changed).toHaveBeenCalledTimes(1);
    expect(document.querySelector("[role=dialog]")).toBeNull();
  });
  it("closes on Escape without saving", async () => {
    const api = fakeApi();
    mount(<AssistantBadge moduleId="m1" api={api} />);
    await until(() => !!btn("change") && !btn("change").disabled);
    act(() => btn("change").click());
    await until(() => !!document.querySelector("[role=dialog]"));
    const dialog = document.querySelector<HTMLElement>("[role=dialog]")!;
    act(() => { dialog.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); });
    expect(document.querySelector("[role=dialog]")).toBeNull();
    expect(api.sent).toEqual([]);
  });
  it("shows a save error and keeps the dialog open", async () => {
    const api = fakeApi({ set: async () => { throw new Error("Unknown assistant: x"); } });
    mount(<AssistantBadge moduleId="m1" api={api} />);
    await until(() => !!btn("change") && !btn("change").disabled);
    act(() => btn("change").click());
    await until(() => !!btn("Save"));
    await act(async () => btn("Save").click());
    await until(() => !!document.querySelector("[role=alert]"));
    expect(document.querySelector("[role=alert]")!.textContent).toContain("Not saved: Unknown assistant: x");
  });
  it("says when the assistant cannot be loaded", async () => {
    mount(<AssistantBadge moduleId="m1" api={fakeApi({ get: async () => { throw new Error("Module not found"); } })} />);
    await until(() => (host!.textContent ?? "").includes("Assistant unavailable"));
  });
});

describe("AssistantPanel", () => {
  it("shows the main, second and exam coach cards", () => {
    mount(<AssistantPanel assistant={assistant({ overlay: "exam", overlay_card: cards[4] })} />);
    const text = host!.textContent ?? "";
    expect(text).toContain("Main");
    expect(text).toContain("Collaborating specialist");
    expect(text).toContain("Exam coach");
  });
});
