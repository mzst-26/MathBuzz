import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import { realTutorApi, type TutorEvent } from "../../tutor/api";
import { TutorDock } from "../TutorDock";

afterEach(() => { vi.restoreAllMocks(); document.body.innerHTML = ""; localStorage.clear(); });

it("Ask dock: a quick chip sends its id and teaching strategy, and 👍/👎 with reasons is stored", async () => {
  vi.spyOn(realTutorApi, "models").mockResolvedValue({ models: [], default: null, auto: null, auto_name: "", compare_ok: false });
  vi.spyOn(realTutorApi, "quick").mockRejectedValue(new Error("offline"));
  const ask = vi.spyOn(realTutorApi, "ask").mockImplementation(async (_s, _t, _c, _x, _e, onEvent: (e: TutorEvent) => void) => {
    onEvent({ type: "token", text: "Here is a worked example." });
    onEvent({ type: "done", message_id: "msg-1", content: "Here is a worked example." });
  });
  const fb = vi.spyOn(realTutorApi, "feedback").mockResolvedValue({ ok: true, name: "Qwen3.5 9B", adapted: ["stay on the question"], remembered: true });
  Element.prototype.scrollTo = Element.prototype.scrollTo || (() => {});
  const el = document.createElement("div"); document.body.appendChild(el);
  const root = createRoot(el);
  await act(async () => { root.render(<TutorDock open onClose={() => {}} spaceId="sp1" about={{ title: "Step 1", text: "Returns", conceptId: null }} aboutKey={1} />); });
  const quick = [...el.querySelectorAll<HTMLButtonElement>(".tt-quick button")].find((b) => b.textContent === "Give a small numeric example")!;
  await act(async () => { quick.click(); });
  expect(ask.mock.calls[0][1]).toBe("Give a small numeric example");
  expect(ask.mock.calls[0][4]).toMatchObject({ chip: "general.numeric-example", step: "Step 1", mode: "guide" });
  expect(ask.mock.calls[0][7]).toBe("worked_example");
  const up = el.querySelector<HTMLButtonElement>('.tt-fbk [aria-label="Helpful"]')!;
  await act(async () => { up.click(); });
  expect(fb).toHaveBeenCalledWith("sp1", "msg-1", 1);
  expect(up.getAttribute("aria-pressed")).toBe("true");
  expect(el.querySelector(".tt-fbmsg")!.textContent).toBe("Thanks. Kept as a helpful answer for this step.");
  const down = el.querySelector<HTMLButtonElement>('.tt-fbk [aria-label="Not helpful"]')!;
  await act(async () => { down.click(); });
  expect(el.querySelector<HTMLElement>(".tt-why")!.hidden).toBe(false);
  await act(async () => { el.querySelector<HTMLButtonElement>('.tt-chips [data-r="offtopic"]')!.click(); });
  await act(async () => { el.querySelector<HTMLButtonElement>(".tt-why .pri")!.click(); });
  expect(fb).toHaveBeenLastCalledWith("sp1", "msg-1", -1, ["offtopic"], "");
  expect(el.querySelector(".tt-fbmsg")!.textContent).toBe("Thanks. Qwen3.5 9B now adapts: stay on the question.");
  await act(async () => { root.unmount(); });
});
