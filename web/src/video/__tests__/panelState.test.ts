import { describe, expect, it } from "vitest";
import type { VideoGroup, VideoVersion, VideoView } from "../api";
import { currentId, initialPanel, livePlayable, panelReducer, stageLine, versionLabel, type PanelEvent, type PanelState } from "../panelState";

const ver = (version: number, o: Partial<VideoVersion> = {}): VideoVersion => ({
  id: `v${version}`, unit_id: "u", section_id: "sec", step_id: null, scope: "section", version, kind: "new", mode: null,
  base_version: null, scene_index: null, status: "done", pct: 100, message: "", error: null, feedback: null,
  created_at: 0, updated_at: 0, scenes: 3, ...o });
const view = (id: string, status: VideoView["status"], o: Partial<VideoView> = {}): VideoView => ({
  ...ver(1, { id, status }), plan: null, title: "T", stale: false, state: status, eta_s: 10, scene_total: 3,
  scenes_ready: 0, scenes: [], ...o } as VideoView);
const group = (versions: VideoVersion[], active: VideoVersion | null = null): VideoGroup =>
  ({ target: "sec", section_id: "sec", step_id: null, scope: "section", versions, active });
const run = (events: PanelEvent[], s: PanelState = initialPanel) => events.reduce(panelReducer, s);

describe("video panel state machine", () => {
  it("no video yet → empty; versions → watching the newest finished one; a job → making", () => {
    expect(run([{ type: "LIST", group: null }]).phase).toBe("empty");
    const w = run([{ type: "LIST", group: group([ver(1), ver(2, { status: "failed" }), ver(3)]) }]);
    expect(w).toMatchObject({ phase: "watching", current: 3 });
    expect(w.versions.map((v) => v.version)).toEqual([1, 3]);
    expect(currentId(w)).toBe("v3");
    const m = run([{ type: "LIST", group: group([ver(1)], ver(2, { id: "j", status: "writing", kind: "edit", mode: "fix", scene_index: 1 })) }]);
    expect(m).toMatchObject({ phase: "making", jobId: "j", jobKind: "fix", startScene: 1 });
  });

  it("make → planning → writing (live playable from the first ready scene) → done → watching it", () => {
    let s = run([{ type: "LIST", group: null }, { type: "START", id: "j1" }]);
    expect(s).toMatchObject({ phase: "making", jobId: "j1", announce: "Video request sent." });
    s = panelReducer(s, { type: "STATUS", view: view("j1", "planning") });
    expect(s.announce).toBe("Planning the lesson.");
    expect(stageLine(s.job)).toBe("Planning the lesson");
    s = panelReducer(s, { type: "STATUS", view: view("j1", "writing", { scenes_ready: 0 }) });
    expect(livePlayable(s)).toBe(false);
    expect(stageLine(s.job)).toBe("Writing scene 1 of 3");
    s = panelReducer(s, { type: "STATUS", view: view("j1", "writing", { scenes_ready: 1 }) });
    expect(livePlayable(s)).toBe(true);
    expect(stageLine(s.job)).toBe("Writing scene 2 of 3");
    const announce = s.announce;
    s = panelReducer(s, { type: "STATUS", view: view("j1", "writing", { scenes_ready: 2 }) });
    expect(s.announce).toBe(announce);           // aria-live: stage changes only
    s = panelReducer(s, { type: "STATUS", view: view("j1", "done", { version: 1, scenes_ready: 3 }) });
    expect(s).toMatchObject({ phase: "watching", current: 1, jobId: null, announce: "The video is ready." });
    expect(s.watch?.id).toBe("j1");
    expect(s.versions[0].scenes).toBe(0);
  });

  it("a fix edit shows progress only and opens the new version at the scene that changed", () => {
    let s = run([{ type: "LIST", group: group([ver(1)]) }, { type: "UNCLEAR", open: true }]);
    expect(s.unclear).toBe(true);
    s = panelReducer(s, { type: "START", id: "e", kind: "fix", scene: 2 });
    expect(s.unclear).toBe(false);
    s = panelReducer(s, { type: "STATUS", view: view("e", "writing", { scenes_ready: 2 }) });
    expect(livePlayable(s)).toBe(false);
    s = panelReducer(s, { type: "STATUS", view: view("e", "done", { version: 2, kind: "edit", mode: "fix", scene_index: 2 }) });
    expect(s).toMatchObject({ phase: "watching", current: 2, startScene: 2 });
    expect(s.versions.map((v) => v.version)).toEqual([1, 2]);
    expect(versionLabel(s.versions[1])).toBe("Version 2 (scene 3 redone)");
  });

  it("failed and cancelled jobs; switching versions; feedback; stray statuses are ignored", () => {
    let s = run([{ type: "LIST", group: group([ver(1)]) }, { type: "START", id: "j" }]);
    expect(panelReducer(s, { type: "STATUS", view: view("other", "done") })).toBe(s);
    const f = panelReducer(s, { type: "STATUS", view: view("j", "failed", { error: "No model." }) });
    expect(f).toMatchObject({ phase: "failed", error: "No model.", jobId: null });
    const c = panelReducer(s, { type: "STATUS", view: view("j", "cancelled") });
    expect(c).toMatchObject({ phase: "watching", current: 1 });
    expect(run([{ type: "LIST", group: null }, { type: "START", id: "j" }, { type: "STATUS", view: view("j", "cancelled") }]).phase).toBe("empty");
    s = run([{ type: "LIST", group: group([ver(1), ver(2)]) }, { type: "SELECT", version: 1 }]);
    expect(s).toMatchObject({ current: 1, watch: null });
    expect(panelReducer(s, { type: "SELECT", version: 9 })).toBe(s);
    s = panelReducer(s, { type: "LOADED", view: view("v1", "done", { version: 1 }) });
    expect(s.watch?.id).toBe("v1");
    expect(panelReducer(s, { type: "LOADED", view: view("v2", "done", { version: 2 }) }).watch?.id).toBe("v1");
    s = panelReducer(s, { type: "FEEDBACK", rating: "up" });
    expect(s.watch?.feedback).toBe("up");
    expect(s.versions[0].feedback).toBe("up");
    expect(panelReducer(initialPanel, { type: "ERROR", message: "x" })).toMatchObject({ phase: "empty", error: "x" });
  });
});
