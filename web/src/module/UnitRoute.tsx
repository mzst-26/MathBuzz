// Unit route: the unit page as soon as its outline exists (ready sections render in place, the others show a compact
// card), polled while anything in it is still being written; a placeholder only before the outline exists.
import { useCallback, useEffect, useRef, useState } from "react";
import type { UnitDetail } from "../lib/module";
import { UnitPage, tocStatus, unitToc } from "../unit/UnitPage";
import { errText, mapi } from "./client";
import { useShell } from "./context";
import { Loading } from "./Dashboard";
import { pct, unitLabel } from "./format";
import { paths } from "./router";
import { SpecialistsPanel } from "./specialists/SpecialistsPanel";
import { RefineContext, useImprovements } from "../refine/Improvements";

export function UnitPlaceholder({ u, onRetry }: { u: UnitDetail; onRetry?: () => void }) {
  const secs = u.page?.sections ?? [];
  return (
    <main id="main">
      <div className="page-head"><div className="wrap">
        <div className="row" style={{ marginTop: 0 }}>
          <span className="tag t2">{unitLabel(u)}</span>
          {u.kind === "lab" && <span className="tag t1">Lab</span>}
        </div>
        <h1>{u.title}</h1>
        <p className="lead">{u.summary}</p>
      </div></div>
      <section className="sec" id="status" data-title={u.status === "failed" ? "What went wrong" : "Being written"}><div className="wrap two even">
        <div>
          {u.status === "failed" ? (
            <div className="warn" role="alert">
              <b>This unit couldn't be written.</b> {u.error || "The model's draft didn't pass the checks."}
              {onRetry && <div className="row" style={{ marginBottom: 0 }}><button type="button" className="pri" onClick={onRetry}>Try again</button></div>}
            </div>
          ) : (
            <div className="panel la-build" role="status" aria-live="polite">
              <h3><span className="la-pulse" aria-hidden="true" /> {u.status === "planned" ? "Planning this unit's sections" : "This unit is being written"}</h3>
              <div className="bar la-gen"><i style={{ width: `${pct(u.status === "planned" ? 0.02 : u.progress)}%` }} /></div>
              <p className="small mute" style={{ margin: 0 }}>
                {u.status === "planned"
                  ? "Moved to the front of the queue. Sections appear here as they're written."
                  : `${pct(u.progress)}% done. Examples and answers are re-checked before you see them.`}
              </p>
            </div>
          )}
          <p className="readable" style={{ marginTop: 18 }}>Meanwhile, try a unit that's ready.</p>
        </div>
        <div className="panel">
          <h3>What's coming</h3>
          {secs.length ? (
            <ol className="la-buildlist">
              {secs.map((s) => (
                <li key={s.id} data-s={s.status ?? "planned"}>
                  <span className={`dot ${tocStatus(s) === "ready" ? "done" : tocStatus(s) === "writing" ? "gen" : tocStatus(s) === "failed" ? "failed" : ""}`} aria-hidden="true" />
                  <span>{s.heading || s.nav}</span>
                  <small>{({ ready: "written", writing: "writing", failed: "failed", planned: "planned" } as const)[tocStatus(s)]}</small>
                </li>
              ))}
            </ol>
          ) : <p className="readable">Plain words, a small worked example, then the full notation. Quick checks throughout; a cheat sheet and quiz at the end.</p>}
        </div>
      </div></section>
    </main>
  );
}

/** How long to wait before the next poll of a unit that is being written: 2 s, or 30 s once nothing has changed for
 *  10 minutes (nothing can progress: the model is offline or a section is waiting out a back-off). */
export const POLL_FAST_MS = 2000;
export const POLL_SLOW_MS = 30000;
export const STALL_MS = 10 * 60 * 1000;
export const pollDelay = (sinceChangeMs: number): number => (sinceChangeMs >= STALL_MS ? POLL_SLOW_MS : POLL_FAST_MS);

/** Anything in this unit still to write? (Then the route polls.) */
export const unitPending = (u: UnitDetail | null): boolean =>
  !!u && (u.status === "planned" || u.status === "outlined" || u.status === "generating"
    || (u.page?.sections ?? []).some((s) => tocStatus(s) === "planned" || tocStatus(s) === "writing"));

export function UnitRoute({ unitId }: { unitId: string }) {
  const { module, moduleId, refresh, openTutor, setToc, rememberUnit } = useShell();
  const [u, setU] = useState<UnitDetail | null>(null);
  const [err, setErr] = useState("");
  const alive = useRef(true);
  const viewing = useRef<string | null>(null);

  const load = useCallback(async () => {
    try {
      const d = await mapi.unit(unitId, viewing.current);
      if (!alive.current) return;
      setU(d); setErr("");
      if (d.page) rememberUnit(d);
    } catch (e) { if (alive.current) setErr(errText(e, "Couldn't load this unit.")); }
  }, [unitId, rememberUnit]);

  useEffect(() => { alive.current = true; viewing.current = null; setU(null); load(); return () => { alive.current = false; }; }, [load]);
  const pending = unitPending(u);
  const viewingId = useCallback(() => viewing.current, []);
  // background improvements: never swap a section the student is reading (and tell the improver which one it is)
  const imp = useImprovements(u, load, { viewingId });
  // poll every 2 s while something here is being written; not while the tab is hidden (refetch when it is shown).
  // Nothing changed for 10 minutes (the model is offline, a section keeps waiting): every 30 s instead.
  const sig = u ? JSON.stringify([u.status, (u.page?.sections ?? []).map((s) => [s.id, tocStatus(s), s.queue_position])]) : "";
  const changedAt = useRef({ sig: "", at: Date.now() });
  useEffect(() => { if (sig !== changedAt.current.sig) changedAt.current = { sig, at: Date.now() }; }, [sig]);
  useEffect(() => {
    if (!pending) return;
    let t: ReturnType<typeof setTimeout> | undefined;
    let alive = true;
    const tick = () => {
      t = setTimeout(async () => {
        if (!alive) return;
        if (!document.hidden) await load();
        if (alive) tick();
      }, pollDelay(Date.now() - changedAt.current.at));
    };
    tick();
    const vis = () => { if (!document.hidden) load(); };
    document.addEventListener("visibilitychange", vis);
    return () => { alive = false; if (t) clearTimeout(t); document.removeEventListener("visibilitychange", vis); };
  }, [pending, load]);
  // a section finished, or the unit changed status, while we watched: refresh the sidebar and dashboard
  const was = useRef<string>("");
  useEffect(() => {
    if (!u) return;
    const sig = `${u.status}:${(u.page?.sections ?? []).map((s) => tocStatus(s)).join(",")}`;
    if (was.current && was.current !== sig) refresh();
    was.current = sig;
  }, [u, refresh]);

  const tocKey = u?.page ? JSON.stringify(unitToc(u.page)) : "";
  useEffect(() => {
    setToc(tocKey ? JSON.parse(tocKey) : null);
    return () => setToc(null);
  }, [tocKey, setToc]);

  const units = [...(module?.units ?? [])].sort((a, b) => a.position - b.position);
  const k = units.findIndex((x) => x.id === unitId);
  const prev = k > 0 ? units[k - 1] : null;
  const next = k >= 0 && k < units.length - 1 ? units[k + 1] : null;

  const retry = async () => { try { await mapi.regenerate(unitId); await load(); refresh(); } catch (e) { setErr(errText(e)); } };

  let body;
  if (err && !u) body = <main id="main"><div className="page-head"><div className="wrap"><h1>This unit couldn't be opened</h1><p className="lead">{err}</p><p><a href={paths.dashboard(moduleId)}>Back to the dashboard</a></p></div></div></main>;
  else if (!u) body = <Loading what="Loading the unit…" />;
  else if (u.page) body = <RefineContext.Provider value={imp.ctx}><UnitPage moduleId={moduleId} unit={imp.unit ?? u} onAsk={(ctx) => openTutor(ctx)} onChanged={() => { refresh(); }}
    onViewing={(id) => { viewing.current = id; }} onReload={() => { load(); }} /></RefineContext.Provider>;
  else body = <UnitPlaceholder u={u} onRetry={retry} />;

  return (
    <>
      {body}
      <div className="wrap"><SpecialistsPanel moduleId={moduleId} unitId={unitId} /></div>
      {(prev || next) && (
        <nav className="hub-pager" aria-label="Previous and next">
          {prev ? <a href={paths.unit(moduleId, prev.id)}><small>Previous</small>{prev.short || prev.title}</a> : <span />}
          {next && <a className="nx" href={paths.unit(moduleId, next.id)}><small>Next</small>{next.short || next.title}</a>}
        </nav>
      )}
    </>
  );
}
