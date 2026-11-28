import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { VideoApi, VideoView } from "../api";

// the kit's SceneView draws SVG with layout measurements jsdom doesn't have; the panel flow is what is tested here
vi.mock("../../kit", async (orig) => ({ ...(await orig<typeof import("../../kit")>()), SceneView: ({ label }: { label?: string }) => <div className="stub-scene">{label}</div> }));
const { default: VideoPanel } = await import("../VideoPanel");
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const keyPoint = (h: string) => ({ pic: "light-bulb", headline: h, detail: "", say_main: `${h} is the first idea here.`, say_detail: "Here is one more sentence about it." });
function viewOf(status: VideoView["status"], ready: number, o: Partial<VideoView> = {}): VideoView {
  const scenes = [0, 1, 2].map((i) => ({ index: i, status: (i < ready ? "ready" : i === ready && status === "writing" ? "writing" : "planned") as "ready",
    title: `Scene ${i + 1}`, move: "picture", recipe: "key-point", slots: i < ready ? keyPoint(`Idea ${i + 1}`) : null,
    source: (i === 2 ? "fallback" : "recipe") as "recipe", narration: i < ready ? `Idea ${i + 1} is the first idea here.` : "", says: [], kept: false, model: "m" }));
  return { id: "j1", unit_id: "u1", section_id: "sec", step_id: null, scope: "section", version: 1, kind: "new", mode: null, base_version: null,
    scene_index: null, status, pct: Math.round((ready / 3) * 100), message: "", error: null, feedback: null, created_at: 0, updated_at: 0,
    plan: { learner_question: "", key_insight: "Start simple.", misconception: "", example: "", hook: "Why does this matter?", takeaways: ["One.", "Two."],
      scenes: [], by: "model" }, title: "Means", stale: false, state: status, eta_s: 20, scene_total: 3, scenes_ready: ready, scenes, ...o };
}

let host: HTMLDivElement | null = null;
afterEach(() => { host?.remove(); host = null; });
const until = async (f: () => boolean, ms = 3000) => { const t = Date.now(); while (!f()) { if (Date.now() - t > ms) throw new Error("timed out: " + host?.innerHTML.slice(0, 1500)); await act(() => new Promise((r) => setTimeout(r, 10))); } };
const btn = (text: string) => [...host!.querySelectorAll("button")].find((b) => b.textContent?.includes(text)) as HTMLButtonElement;

describe("VideoPanel", () => {
  it("make → live progress → first scene playable → done → feedback and 'something's unclear' edit", async () => {
    const seq = [viewOf("planning", 0), viewOf("writing", 1), viewOf("writing", 2), viewOf("done", 3)];
    let stage = 0;
    const made: unknown[] = [];
    const fb: string[] = [];
    const api: VideoApi = {
      list: async () => ({ unit_id: "u1", videos: [] }),
      make: async (_u, body) => { made.push(body); return { id: made.length === 1 ? "j1" : "j2", version: made.length, status: "queued", existing: false }; },
      get: async (id) => (id === "j1" ? seq[stage] : viewOf("writing", 1, { id: "j2", version: 2, kind: "edit", mode: "fix", scene_index: 1 })),
      cancel: async () => ({ ok: true, status: "cancelled" }),
      feedback: async (_id, r) => { fb.push(r); return { ok: true, feedback: r }; },
    };
    const say = vi.fn(async (_text: string, _o?: unknown) => {});
    host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    await act(async () => root.render(<VideoPanel unitId="u1" sectionId="sec" title="Means" onClose={() => {}} api={api} say={say} pollMs={5} />));
    await until(() => !!btn("Make a video"));
    await act(async () => btn("Make a video").click());
    expect(made[0]).toMatchObject({ scope: "section", section_id: "sec", step_id: null });
    await until(() => host!.querySelector(".vj-title")?.textContent === "Planning the lesson");
    expect(host!.querySelector(".vp")).toBeNull();
    stage = 1;
    // live progress shows the stages and scene cards; scene 1 can be watched before the rest exist
    await until(() => !!host!.querySelector(".vp"));
    expect(host!.querySelector(".vj-title")?.textContent).toBe("Writing scene 2 of 3");
    expect(host!.querySelectorAll(".vj-card").length).toBe(3);
    expect(host!.querySelector('.vj-card[data-state="ready"] .vj-nar')?.textContent).toBe("Idea 1 is the first idea here.");
    expect(host!.querySelector(".vp-chb.pending")).not.toBeNull();
    stage = 3;
    await until(() => !!btn("Clear"));
    expect(host!.querySelector(".vj")).toBeNull();
    expect(host!.querySelector(".vid-info")?.textContent).toContain("some scenes use the page's own content");
    expect(host!.querySelectorAll(".vp-chb").length).toBe(3);
    // play: the hook, then the scene's spoken lines (from the kit's fillRecipe), through the injected voice
    await act(async () => (host!.querySelector(".vp-play") as HTMLButtonElement).click());
    await until(() => say.mock.calls.length >= 3);
    expect(say.mock.calls[0][0]).toBe("Why does this matter?");
    expect(say.mock.calls[1][0]).toBe("Idea 1 is the first idea here.");
    await act(async () => btn("Clear").click());
    expect(fb).toEqual(["up"]);
    // "Something's unclear": choose scene 2 and say why → a fix edit of that scene only
    await act(async () => btn("Something's unclear").click());
    expect(host!.querySelector(".vp-play")?.getAttribute("aria-pressed")).toBe("false"); // the video pauses
    const sel = host!.querySelector(".vid-form select") as HTMLSelectElement;
    await act(async () => { sel.value = "1"; sel.dispatchEvent(new Event("change", { bubbles: true })); });
    const ta = host!.querySelector(".vid-form textarea") as HTMLTextAreaElement;
    expect(ta.maxLength).toBe(500);
    await act(async () => btn("Redo this scene").click());
    expect(made[1]).toMatchObject({ kind: "edit", mode: "fix", base_version: 1, scene_index: 1 });
    await until(() => (host!.querySelector(".vj-title")?.textContent ?? "").startsWith("Redoing the scene"));
    expect(host!.querySelector(".vp")).toBeNull(); // a fix shows progress only
    await act(async () => root.unmount());
  });
});
