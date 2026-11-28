import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";

// Real-model finding (21 Nov): the first frame of a scene was blank until the lazy picture library had loaded.
// The player now shows "Drawing…" until ensureArt() resolves, then the scene.
let release: () => void = () => {};
const artReady = new Promise<void>((r) => { release = r; });
vi.mock("../../kit", async (orig) => ({
  ...(await orig<typeof import("../../kit")>()),
  ensureArt: () => artReady.then(() => ({ flat: {}, "3d": {} })),
  SceneView: ({ label }: { label?: string }) => <div className="stub-scene">{label}</div>,
}));
const { Player } = await import("../Player");
const { playScenes } = await import("../scenes");
(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLDivElement | null = null;
afterEach(() => { host?.remove(); host = null; });
const tick = () => act(() => new Promise((r) => setTimeout(r, 10)));

describe("Player", () => {
  it("shows 'Drawing…' until the picture library is ready, then the scene", async () => {
    const scenes = playScenes({ status: "done", scenes: [{ index: 0, status: "ready", title: "The idea", move: "picture", recipe: "key-point",
      slots: { pic: "light-bulb", headline: "Later rewards count less", detail: "", say_main: "Later rewards count for less than rewards now.",
        say_detail: "That is what the discount factor does." }, source: "recipe", narration: "", says: [], kept: false, model: "m" }] });
    const say = vi.fn(async () => {});
    host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    await act(async () => root.render(<Player videoKey="v1" scenes={scenes} hook="" takeaways={[]} complete title="Gamma" say={say} />));
    await act(async () => (host!.querySelector(".vp-big") as HTMLButtonElement).click());
    for (let i = 0; i < 5 && !host.querySelector(".vp-drawing"); i++) await tick();
    expect(host.querySelector(".vp-drawing")?.textContent).toBe("Drawing…");
    expect(host.querySelector(".stub-scene")).toBeNull();
    release();
    for (let i = 0; i < 20 && !host.querySelector(".stub-scene"); i++) await tick();
    expect(host.querySelector(".stub-scene")?.textContent).toContain("The idea");
    expect(host.querySelector(".vp-drawing")).toBeNull();
    await act(async () => root.unmount());
  });
});
