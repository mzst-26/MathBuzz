// Explainer videos: the typed client for the backend (backend/learnanything/api/videos.py, docs/MODULE_SYSTEM.md
// "Videos"), and a small per-unit index so every section's and step's "Video" button knows whether a video exists.
import { useSyncExternalStore } from "react";
import { req } from "../lib/api";

export type VideoState = "queued" | "planning" | "writing" | "done" | "failed" | "cancelled";
export type SceneState = "planned" | "writing" | "ready" | "failed";
export type Scope = "section" | "step";

export interface VideoSceneView {
  index: number; status: SceneState; title: string; move: string; recipe: string;
  slots: Record<string, unknown> | null; source: "recipe" | "fallback" | null; narration: string; says: string[];
  kept: boolean; model: string | null;
}
export interface VideoPlanView {
  learner_question: string; key_insight: string; misconception: string; example: string; hook: string;
  takeaways: string[]; scenes: { title: string; move: string; recipe: string; idea: string }[]; by: "model" | "page";
}
export interface VideoVersion {
  id: string; unit_id: string; section_id: string; step_id: string | null; scope: Scope; version: number;
  kind: "new" | "edit"; mode: "fix" | "new" | null; base_version: number | null; scene_index: number | null;
  status: VideoState; pct: number; message: string; error: string | null; feedback: "up" | "down" | null;
  created_at: number; updated_at: number; scenes?: number;
}
/** GET /api/videos/{id}: the status the panel polls while a video is made, and everything the player needs. */
export interface VideoView extends Omit<VideoVersion, "scenes"> {
  plan: VideoPlanView | null; title: string; stale: boolean; state: VideoState; eta_s: number | null;
  scene_total: number; scenes_ready: number; scenes: VideoSceneView[];
}
export interface VideoGroup {
  target: string; section_id: string; step_id: string | null; scope: Scope; versions: VideoVersion[]; active: VideoVersion | null;
}
export interface VideoRequest {
  scope: Scope; section_id: string; step_id?: string | null; kind?: "new" | "edit"; mode?: "fix" | "new";
  base_version?: number; scene_index?: number; note?: string;
}
export interface MakeResult { id: string; version: number; status: VideoState; existing: boolean }

export const NOTE_MAX = 500;
export const FINAL: VideoState[] = ["done", "failed", "cancelled"];
export const targetOf = (sectionId: string, stepId?: string | null) => sectionId + (stepId ? `/${stepId}` : "");

export interface VideoApi {
  make: (unitId: string, body: VideoRequest) => Promise<MakeResult>;
  get: (id: string) => Promise<VideoView>;
  list: (unitId: string) => Promise<{ unit_id: string; videos: VideoGroup[] }>;
  cancel: (id: string) => Promise<{ ok: boolean; status: VideoState }>;
  feedback: (id: string, rating: "up" | "down", note?: string) => Promise<{ ok: boolean; feedback: "up" | "down" }>;
}

export const videoApi: VideoApi = {
  make: (unitId, body) => req<MakeResult>("POST", `/units/${encodeURIComponent(unitId)}/videos`, body),
  get: (id) => req<VideoView>("GET", `/videos/${encodeURIComponent(id)}`),
  list: (unitId) => req<{ unit_id: string; videos: VideoGroup[] }>("GET", `/units/${encodeURIComponent(unitId)}/videos`),
  cancel: (id) => req<{ ok: boolean; status: VideoState }>("POST", `/videos/${encodeURIComponent(id)}/cancel`),
  feedback: (id, rating, note = "") => req<{ ok: boolean; feedback: "up" | "down" }>("POST", `/videos/${encodeURIComponent(id)}/feedback`, { rating, note }),
};

// ---------------------------------------------------------------- per-unit index (for the buttons)
type Index = { unitId: string; groups: Record<string, VideoGroup>; loaded: boolean };
let index: Index = { unitId: "", groups: {}, loaded: false };
const subs = new Set<() => void>();
let inflight: Promise<void> | null = null;
const emit = () => subs.forEach((f) => f());

/** Fetch (or re-fetch) the video list of a unit; buttons re-render from it. Errors leave the index empty. */
export function refreshVideoIndex(unitId: string, api: VideoApi = videoApi): Promise<void> {
  if (!unitId) return Promise.resolve();
  const p = api.list(unitId).then((r) => {
    const groups: Record<string, VideoGroup> = {};
    for (const g of r.videos ?? []) groups[g.target] = g;
    index = { unitId, groups, loaded: true };
  }).catch(() => { if (index.unitId !== unitId) index = { unitId, groups: {}, loaded: true }; })
    .finally(() => { inflight = null; emit(); });
  inflight = p;
  return p;
}
export function useVideoGroup(unitId: string, target: string): VideoGroup | null {
  const snap = useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => index, () => index);
  if (snap.unitId !== unitId) {
    if (typeof window !== "undefined" && !inflight && unitId) queueMicrotask(() => { if (index.unitId !== unitId && !inflight) void refreshVideoIndex(unitId); });
    return null;
  }
  return snap.groups[target] ?? null;
}
/** Test helper. */
export function _resetVideoIndex() { index = { unitId: "", groups: {}, loaded: false }; inflight = null; emit(); }
