// The video panel's state machine (pure; tested in video/__tests__/panelState.test.ts).
//
//   loading ──LIST──► empty (no video yet: "Make a video")
//                  ├► making (a job is queued / planning / writing: live progress; scene 1 plays as soon as it is ready)
//                  └► watching (the newest finished version; versions menu, 👍/👎, "Something's unclear")
//   empty/watching/failed ──START──► making ──STATUS(done)──► watching (that version; an edit opens at the fixed scene)
//                                           ├─STATUS(failed)──► failed (older versions stay watchable)
//                                           └─STATUS(cancelled)► watching the previous version, or empty
import type { VideoGroup, VideoState, VideoVersion, VideoView } from "./api";

export type Phase = "loading" | "empty" | "making" | "watching" | "failed";
export interface PanelState {
  phase: Phase;
  versions: VideoVersion[];     // finished versions, oldest first
  current: number | null;       // the version being watched
  watch: VideoView | null;      // its full view (scenes) once loaded
  jobId: string | null;
  job: VideoView | null;        // the job being made (last status)
  jobKind: "new" | "fix" | "replan";
  startScene: number | null;    // where the player starts (an edit: the scene that changed)
  error: string;
  unclear: boolean;             // the "Something's unclear" form is open
  announce: string;             // one line for aria-live: stage changes only
}
export type PanelEvent =
  | { type: "LIST"; group: VideoGroup | null }
  | { type: "START"; id: string; kind?: "new" | "fix" | "replan"; scene?: number | null }
  | { type: "STATUS"; view: VideoView }
  | { type: "LOADED"; view: VideoView }
  | { type: "SELECT"; version: number }
  | { type: "UNCLEAR"; open: boolean }
  | { type: "FEEDBACK"; rating: "up" | "down" }
  | { type: "ERROR"; message: string };

export const initialPanel: PanelState = {
  phase: "loading", versions: [], current: null, watch: null, jobId: null, job: null, jobKind: "new",
  startScene: null, error: "", unclear: false, announce: "",
};

const done = (vs: VideoVersion[]) => vs.filter((v) => v.status === "done").sort((a, b) => a.version - b.version);
const latest = (vs: VideoVersion[]) => (vs.length ? vs[vs.length - 1].version : null);

export function stageLine(v: Pick<VideoView, "status" | "scene_total" | "scenes_ready"> | null): string {
  if (!v) return "Starting…";
  const n = v.scene_total, k = Math.min(n, v.scenes_ready + 1);
  switch (v.status as VideoState) {
    case "queued": return "Waiting for the model…";
    case "planning": return "Planning the lesson";
    case "writing": return n ? `Writing scene ${k} of ${n}` : "Writing the scenes";
    case "done": return "Ready";
    case "failed": return "The video could not be made";
    case "cancelled": return "Cancelled";
  }
  return "";
}
const SAY: Partial<Record<VideoState, string>> = {
  planning: "Planning the lesson.", writing: "Writing the scenes.", done: "The video is ready.",
  failed: "The video could not be made.", cancelled: "Video cancelled.",
};

export function panelReducer(s: PanelState, e: PanelEvent): PanelState {
  switch (e.type) {
    case "LIST": {
      const versions = done(e.group?.versions ?? []);
      if (e.group?.active) return { ...s, versions, phase: "making", jobId: e.group.active.id, job: null,
        jobKind: e.group.active.kind === "edit" ? (e.group.active.mode === "new" ? "replan" : "fix") : "new",
        startScene: e.group.active.mode === "fix" ? e.group.active.scene_index : null, error: "" };
      if (versions.length) return { ...s, versions, phase: "watching", current: latest(versions), watch: null, error: "" };
      return { ...s, versions, phase: "empty", current: null, watch: null };
    }
    case "START":
      return { ...s, phase: "making", jobId: e.id, job: null, jobKind: e.kind ?? "new", startScene: e.scene ?? null,
               error: "", unclear: false, announce: "Video request sent." };
    case "STATUS": {
      if (e.view.id !== s.jobId) return s;
      const changed = !s.job || s.job.status !== e.view.status;
      const announce = changed && SAY[e.view.status] ? SAY[e.view.status]! : s.announce;
      const v = e.view;
      if (v.status === "done") {
        const asVersion: VideoVersion = { ...v, scenes: v.scenes.length };
        const versions = done([...s.versions.filter((x) => x.version !== v.version), asVersion]);
        return { ...s, phase: "watching", versions, current: v.version, watch: v, job: v, jobId: null, announce,
                 startScene: s.jobKind === "fix" ? (v.scene_index ?? null) : null };
      }
      if (v.status === "failed")
        return { ...s, phase: "failed", job: v, jobId: null, error: v.error || "The video could not be made.", announce };
      if (v.status === "cancelled") {
        const has = s.versions.length > 0;
        return { ...s, phase: has ? "watching" : "empty", job: null, jobId: null, current: has ? (s.current ?? latest(s.versions)) : null, announce };
      }
      return { ...s, job: v, announce };
    }
    case "LOADED":
      return e.view.version === s.current ? { ...s, watch: e.view } : s;
    case "SELECT":
      if (!s.versions.some((v) => v.version === e.version)) return s;
      return { ...s, phase: "watching", current: e.version, watch: s.watch?.version === e.version ? s.watch : null, startScene: null, unclear: false };
    case "UNCLEAR":
      return { ...s, unclear: e.open && s.phase === "watching" };
    case "FEEDBACK":
      return { ...s, watch: s.watch ? { ...s.watch, feedback: e.rating } : s.watch,
               versions: s.versions.map((v) => (v.version === s.current ? { ...v, feedback: e.rating } : v)) };
    case "ERROR":
      return { ...s, error: e.message, phase: s.phase === "loading" ? "empty" : s.phase };
  }
  return s;
}

/** The id of the version being watched (to load its scenes, rate it or edit it). */
export const currentId = (s: PanelState) => s.versions.find((v) => v.version === s.current)?.id ?? null;
/** While a NEW video is made its ready scenes can already be played; fix edits show progress only. */
export const livePlayable = (s: PanelState) => s.phase === "making" && s.jobKind !== "fix" && !!s.job && s.job.scenes_ready > 0;
export const versionLabel = (v: VideoVersion) =>
  `Version ${v.version}` + (v.kind === "edit" ? (v.mode === "fix" ? ` (scene ${(v.scene_index ?? 0) + 1} redone)` : " (new explanation)") : "");
