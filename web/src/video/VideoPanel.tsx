// The explainer-video panel of one section or one step (docs/MODULE_SYSTEM.md "Videos"; the Study Hub's video.js).
// Make a video → live progress (planning → writing scene k of n → ready), with Cancel; a new video's first scene
// plays while the rest are made. Then: the player, the versions menu, 👍/👎, and "Something's unclear" → choose the
// scene and say what was unclear → only that scene is made again (or the whole video is explained differently).
// Everything from the server or the model is rendered as React text; scenes are drawn by the kit (escaped SVG).
import { useEffect, useMemo, useReducer, useRef, useState } from "react";
import { NOTE_MAX, FINAL, refreshVideoIndex, targetOf, videoApi, type VideoApi, type VideoView } from "./api";
import type { SayFn } from "./clock";
import { currentId, initialPanel, livePlayable, panelReducer, stageLine, versionLabel } from "./panelState";
import { Player } from "./Player";
import { playScenes, recipeName } from "./scenes";
import "./video.css";

export interface VideoPanelProps {
  unitId: string;
  sectionId: string;
  stepId?: string | null;
  title: string;          // the section heading or the step title
  kicker?: string;        // e.g. the unit title
  onClose: () => void;
  api?: VideoApi;
  say?: SayFn;
  pollMs?: number;
}

const errText = (e: unknown) => (e instanceof Error && e.message ? e.message : "Something went wrong.");
const eta = (s: number | null | undefined) => (s == null || s <= 0 ? "" : s < 60 ? `about ${Math.max(5, Math.round(s / 5) * 5)} s left` : `about ${Math.round(s / 60)} min left`);
const SCENE_LABEL: Record<string, string> = { planned: "waiting", writing: "writing", ready: "ready", fallback: "from the page", kept: "kept", failed: "skipped" };

export default function VideoPanel({ unitId, sectionId, stepId = null, title, kicker, onClose, api = videoApi, say, pollMs = 700 }: VideoPanelProps) {
  const [s, dispatch] = useReducer(panelReducer, initialPanel);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const scope = stepId ? "step" : "section";
  const target = targetOf(sectionId, stepId);
  const head = useRef<HTMLElement>(null);

  // the list of versions for this section/step
  useEffect(() => {
    let alive = true;
    api.list(unitId).then((r) => { if (alive) dispatch({ type: "LIST", group: (r.videos ?? []).find((g) => g.target === target) ?? null }); })
      .catch((e) => { if (alive) dispatch({ type: "ERROR", message: `Videos could not be loaded: ${errText(e)}` }); });
    head.current?.focus();
    return () => { alive = false; };
  }, [api, unitId, target]);

  // the watched version's scenes
  const watchId = currentId(s);
  useEffect(() => {
    if (s.phase !== "watching" || !watchId || (s.watch && s.watch.id === watchId)) return;
    let alive = true;
    api.get(watchId).then((v) => { if (alive) dispatch({ type: "LOADED", view: v }); })
      .catch((e) => { if (alive) dispatch({ type: "ERROR", message: `This version could not be loaded: ${errText(e)}` }); });
    return () => { alive = false; };
  }, [api, s.phase, watchId, s.watch]);

  // poll the job being made
  useEffect(() => {
    if (!s.jobId) return;
    let alive = true, t: ReturnType<typeof setTimeout> | undefined;
    const id = s.jobId;
    const tick = async () => {
      try {
        const v = await api.get(id);
        if (!alive) return;
        dispatch({ type: "STATUS", view: v });
        if (FINAL.includes(v.status)) { void refreshVideoIndex(unitId, api); return; }
      } catch (e) {
        if (!alive) return;
        if ((e as { status?: number }).status === 404) { dispatch({ type: "ERROR", message: "The server no longer knows this video." }); return; }
      }
      t = setTimeout(tick, pollMs);
    };
    void tick();
    return () => { alive = false; if (t) clearTimeout(t); };
  }, [api, s.jobId, pollMs, unitId]);

  const make = async (body: Partial<Parameters<VideoApi["make"]>[1]> = {}, kind: "new" | "fix" | "replan" = "new", scene: number | null = null) => {
    setBusy(true); setMsg("");
    try {
      const r = await api.make(unitId, { scope, section_id: sectionId, step_id: stepId, ...body });
      dispatch({ type: "START", id: r.id, kind, scene });
      void refreshVideoIndex(unitId, api);
    } catch (e) { setMsg(`Could not start: ${errText(e)}`); }
    finally { setBusy(false); }
  };
  const cancel = async () => {
    if (!s.jobId) return;
    try { await api.cancel(s.jobId); const v = await api.get(s.jobId); dispatch({ type: "STATUS", view: v }); void refreshVideoIndex(unitId, api); }
    catch (e) { setMsg(`Could not cancel: ${errText(e)}`); }
  };
  const rate = async (rating: "up" | "down") => {
    if (!watchId) return;
    try { await api.feedback(watchId, rating); dispatch({ type: "FEEDBACK", rating }); setMsg(rating === "up" ? "Thanks: marked as clear." : "Thanks. Tell it what was unclear to get a better version."); if (rating === "down") dispatch({ type: "UNCLEAR", open: true }); }
    catch (e) { setMsg(`Not saved: ${errText(e)}`); }
  };

  const job = s.job;
  const watch = s.watch;
  const liveScenes = useMemo(() => (job ? playScenes(job) : []), [job]);
  const watchScenes = useMemo(() => (watch ? playScenes(watch) : []), [watch]);
  const cur = s.versions.find((v) => v.version === s.current) ?? null;

  return (
    <div className="vid-panel la-vid" role="region" aria-label={`Video: ${title}`}>
      <div className="vid-head">
        <b tabIndex={-1} ref={head}>Video: {title}</b>
        {s.versions.length > 1 ? (
          <label className="small">
            <span className="sr-only">Version</span>
            <select value={s.current ?? ""} onChange={(e) => dispatch({ type: "SELECT", version: Number(e.target.value) })} aria-label="Version">
              {s.versions.map((v) => <option key={v.version} value={v.version}>{versionLabel(v)}</option>)}
            </select>
          </label>
        ) : null}
        <button type="button" className="vid-close" onClick={onClose}>Close</button>
      </div>
      <div className="sr-only" role="status" aria-live="polite">{s.announce}</div>

      {s.phase === "loading" ? <p className="small mute">Loading…</p> : null}

      {s.phase === "empty" ? (
        <div className="vid-make">
          <p>A short explainer made from {scope === "step" ? "this step" : "this section"}'s own content by your local model: it plans the lesson, fills designed scenes and narrates them. The first scene plays while the rest are made.</p>
          <button type="button" className="pri" onClick={() => make()} disabled={busy} aria-busy={busy}>{busy ? "Starting…" : "Make a video"}</button>
        </div>
      ) : null}

      {s.phase === "making" ? (
        <>
          <Progress view={job} onCancel={cancel} kind={s.jobKind} />
          {livePlayable(s) && job ? (
            <div className="vid-stagehost">
              <Player videoKey={job.id} scenes={liveScenes} hook={job.plan?.hook ?? ""} takeaways={job.plan?.takeaways ?? []}
                      complete={false} title={title} kicker={kicker} say={say} />
            </div>
          ) : null}
        </>
      ) : null}

      {s.phase === "failed" ? (
        <div className="vid-note">
          <p className="vid-err" role="alert">{s.error}</p>
          <div className="row">
            <button type="button" onClick={() => make()} disabled={busy}>Try again</button>
            {s.versions.length ? <button type="button" onClick={() => dispatch({ type: "SELECT", version: s.versions[s.versions.length - 1].version })}>Watch the last version</button> : null}
          </div>
        </div>
      ) : null}

      {s.phase === "watching" ? (
        watch && watch.version === s.current ? (
          <>
            <div className="vid-stagehost">
              <Player videoKey={watch.id} scenes={watchScenes} hook={watch.plan?.hook ?? ""} takeaways={watch.plan?.takeaways ?? []}
                      complete title={title} kicker={kicker} startScene={s.startScene} say={say} hold={s.unclear} />
            </div>
            <p className="vid-info small mute">
              {cur ? versionLabel(cur) : `Version ${watch.version}`} · {watch.scenes.filter((x) => x.status === "ready").length} scenes
              {watch.plan?.by === "page" ? " · planned from the page's structure" : ""}
              {watch.scenes.some((x) => x.source === "fallback") ? " · some scenes use the page's own content" : ""}
              {watch.stale ? " · this part of the page has changed since; make a new version to match it" : ""}
            </p>
            <div className="vid-fbrow">
              <span className="small mute">Was this clear?</span>
              <button type="button" aria-pressed={watch.feedback === "up"} onClick={() => rate("up")}><span aria-hidden="true">👍</span> Clear</button>
              <button type="button" aria-pressed={watch.feedback === "down"} onClick={() => rate("down")}><span aria-hidden="true">👎</span> Not clear</button>
              <button type="button" aria-expanded={s.unclear} onClick={() => dispatch({ type: "UNCLEAR", open: !s.unclear })}>Something's unclear…</button>
            </div>
            {s.unclear ? <UnclearForm view={watch} busy={busy} onSend={(mode, scene, note) =>
              make({ kind: "edit", mode, base_version: watch.version, scene_index: mode === "fix" ? scene : undefined, note }, mode === "fix" ? "fix" : "replan", mode === "fix" ? scene : null)}
              onCancel={() => dispatch({ type: "UNCLEAR", open: false })} /> : null}
          </>
        ) : <p className="small mute">Loading the video…</p>
      ) : null}

      {s.error && s.phase !== "failed" ? <p className="vid-msg vid-err small" role="alert">{s.error}</p> : null}
      <p className="vid-msg small" role="status">{msg}</p>
    </div>
  );
}

function Progress({ view, onCancel, kind }: { view: VideoView | null; onCancel: () => void; kind: "new" | "fix" | "replan" }) {
  const pct = Math.max(3, view?.pct ?? 2);
  const st = view?.status ?? "queued";
  const stages: [string, boolean, boolean][] = [
    ["Plan the lesson", st === "writing" || st === "done", st === "queued" || st === "planning"],
    [view?.scene_total ? `Write ${view.scene_total} scenes` : "Write the scenes", st === "done", st === "writing"],
    ["Ready", st === "done", false],
  ];
  return (
    <div className="vj" aria-busy={!view || !FINAL.includes(view.status)}>
      <div className="vj-top">
        <span className="vj-title">{kind === "fix" ? "Redoing the scene: " : kind === "replan" ? "New explanation: " : ""}{stageLine(view)}</span>
        <span className="vj-eta small mute">{eta(view?.eta_s)}</span>
        <button type="button" className="vj-cancel" onClick={onCancel}>Cancel</button>
      </div>
      {view?.plan?.key_insight ? <p className="vj-plan small mute">Key idea: {view.plan.key_insight}</p> : null}
      <ol className="vj-stages">{stages.map(([label, done, now]) => <li key={label} className={done ? "done" : now ? "now" : ""}>{label}</li>)}</ol>
      <div className="vj-prog" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={view?.pct ?? 0} aria-label="Video progress"><i style={{ width: `${pct}%` }} /></div>
      {view?.scenes.length ? (
        <ul className="vj-scenes">
          {view.scenes.map((sc) => {
            const state = sc.status === "ready" ? (sc.kept ? "kept" : sc.source === "fallback" ? "fallback" : "ready") : sc.status;
            return (
              <li key={sc.index} className="vj-card" data-state={state === "kept" ? "ready" : state}>
                <div className="vj-ch"><span className="vj-tpl">{sc.index + 1}. {recipeName(sc.recipe)}</span><span className="vj-st">{SCENE_LABEL[state] ?? state}</span></div>
                <div className="vj-ct">{sc.title}</div>
                {sc.status === "ready" && sc.narration ? <p className="vj-nar">{sc.narration.replace(/\{[A-Za-z0-9]+\}/g, "…")}</p> : null}
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}

function UnclearForm({ view, busy, onSend, onCancel }: { view: VideoView; busy: boolean; onSend: (mode: "fix" | "new", scene: number, note: string) => void; onCancel: () => void }) {
  const ready = view.scenes.filter((x) => x.status === "ready");
  const [scene, setScene] = useState(ready[0]?.index ?? 0);
  const [mode, setMode] = useState<"fix" | "new">("fix");
  const [note, setNote] = useState("");
  const id = `vu-${view.id}`;
  return (
    <form className="vid-form" onSubmit={(e) => { e.preventDefault(); onSend(mode, scene, note.trim()); }}>
      <fieldset className="vid-modes">
        <legend className="small">What should change?</legend>
        <label><input type="radio" name={`${id}-m`} checked={mode === "fix"} onChange={() => setMode("fix")} /> Redo one scene</label>
        <label><input type="radio" name={`${id}-m`} checked={mode === "new"} onChange={() => setMode("new")} /> Explain it a different way</label>
      </fieldset>
      {mode === "fix" ? (
        <label className="small">Which scene?{" "}
          <select value={scene} onChange={(e) => setScene(Number(e.target.value))}>
            {ready.map((x) => <option key={x.index} value={x.index}>{x.index + 1}. {x.title}</option>)}
          </select>
        </label>
      ) : null}
      <label className="small" htmlFor={`${id}-n`}>What was unclear? (optional)</label>
      <textarea id={`${id}-n`} rows={2} maxLength={NOTE_MAX} value={note} onChange={(e) => setNote(e.target.value.slice(0, NOTE_MAX))} />
      <div className="row">
        <button type="submit" className="pri vid-send" disabled={busy} aria-busy={busy}>{busy ? "Sending…" : mode === "fix" ? "Redo this scene" : "Make a new version"}</button>
        <button type="button" onClick={onCancel}>Cancel</button>
        <span className="small mute">{note.length} / {NOTE_MAX}</span>
      </div>
    </form>
  );
}
