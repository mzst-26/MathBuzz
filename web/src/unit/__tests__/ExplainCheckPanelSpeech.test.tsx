import { act, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { moduleApi } from "../../lib/api";
import type { StepEventResult } from "../../lib/module";
import { stopSpeaking } from "../../lib/speech";
import { ExplainCheckPanel } from "../ExplainCheckPanel";

// D2 audit: read-aloud queued before the step was hidden must stop, also when "Explain again" hides it once more
vi.mock("../../lib/speech", async (orig) => ({ ...(await orig<typeof import("../../lib/speech")>()), stopSpeaking: vi.fn() }));

const GOOD = "The agent learns from a reward signal and picks actions that maximise the total reward over time";
const done: StepEventResult = { ok: true, verdict: "partly", right: "r", missing: "m", check_id: "c1", key_ideas_found: [], key_ideas_missing: [] };
let root: Root | null = null;
afterEach(async () => { if (root) await act(async () => { root!.unmount(); }); root = null; vi.restoreAllMocks(); localStorage.clear(); document.body.innerHTML = ""; });

function Harness() {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div className="step" ref={ref}>
      <p id="secret">Secret step text.</p>
      <ExplainCheckPanel unitId="u1" stepId="s1" regionRef={ref} onClose={() => {}} />
    </div>
  );
}

describe("Explain it back: read-aloud", () => {
  it("stops read-aloud when the step is hidden, and again on Explain again", async () => {
    vi.spyOn(moduleApi, "explainStep").mockResolvedValue(done);
    const host = document.createElement("div"); document.body.appendChild(host);
    root = createRoot(host);
    await act(async () => { root!.render(<Harness />); });
    expect(stopSpeaking).toHaveBeenCalledTimes(1);
    const ta = host.querySelector("textarea")!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(ta, GOOD);
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const btn = (label: string) => Array.from(host.querySelectorAll("button")).find((b) => b.textContent?.startsWith(label))!;
    await act(async () => { btn("Submit").click(); });
    vi.mocked(stopSpeaking).mockClear();
    await act(async () => { btn("Explain again").click(); });
    expect(host.querySelector("#secret")!.hasAttribute("data-xblur")).toBe(true);
    expect(stopSpeaking).toHaveBeenCalledTimes(1);
  });
});
