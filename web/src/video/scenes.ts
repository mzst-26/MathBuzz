// Stored scenes → what the player draws. The server stores each scene as a recipe id + its validated slots; the kit's
// fillRecipe turns them into a diagram spec (layout, pictures, computed numbers) and the spoken line of every beat.
import { fillRecipe, type DiagramSpec } from "../kit";
import type { VideoSceneView, VideoView } from "./api";
import type { ClockScene } from "./clock";

export interface PlayScene extends ClockScene { spec: DiagramSpec | null; source: VideoSceneView["source"]; kept: boolean; recipe: string }

const cache = new Map<string, { spec: DiagramSpec | null; beats: string[] }>();

export function fillScene(recipe: string, slots: Record<string, unknown> | null): { spec: DiagramSpec | null; beats: string[] } {
  if (!slots) return { spec: null, beats: [] };
  const key = recipe + "\u0000" + JSON.stringify(slots);
  const hit = cache.get(key);
  if (hit) return hit;
  let out: { spec: DiagramSpec | null; beats: string[] } = { spec: null, beats: [] };
  try {
    const f = fillRecipe(recipe, slots);
    if (f.spec) {
      const beats = (f.spec.beats ?? []).map((b) => String(b?.say ?? "").trim());
      out = { spec: f.spec, beats: beats.length ? beats : f.says.map((s) => s.text) };
    }
  } catch { /* a scene the kit can't draw is skipped */ }
  if (cache.size > 200) cache.clear();
  cache.set(key, out);
  return out;
}

export function playScenes(view: Pick<VideoView, "scenes" | "status">): PlayScene[] {
  return (view.scenes ?? []).map((s) => {
    if (s.status !== "ready") {
      const failed = s.status === "failed" || view.status === "done" || view.status === "failed" || view.status === "cancelled";
      return { index: s.index, title: s.title, status: failed ? "failed" : "pending", beats: [], spec: null, source: s.source, kept: s.kept, recipe: s.recipe };
    }
    const f = fillScene(s.recipe, s.slots);
    return { index: s.index, title: s.title, status: f.spec && f.beats.length ? "ready" : "failed", beats: f.beats, spec: f.spec,
             source: s.source, kept: s.kept, recipe: s.recipe };
  });
}

/** "worked-calc" → "Worked calc" (shown on progress cards). */
export const recipeName = (id: string) => (id ? id.charAt(0).toUpperCase() + id.slice(1).replace(/-/g, " ") : "");
