// Study mode (docs/STUDY_MODE.md): the "Ready to study?" screen, the distraction-free layout with a floating timer,
// the focus check when the learner goes idle or away, and the session summary saved to the Engagement Centre.
import { useCallback, useEffect, useRef, useState } from "react";
import { req } from "../lib/api";
import type { UnitSummary } from "../lib/module";
import { useShell } from "../module/context";
import { nextAction } from "../module/Dashboard";
import { fmtDate } from "../module/format";
import { navigate, parseRoute, paths } from "../module/router";
import { ASK_SEC, AWAY_SEC, clock, focusOf, IDLE_SEC, type EndedBy, type Report } from "./session";
import "./study.css";

type Phase = "off" | "ready" | "on" | "check" | "done";
const OPEN = "la:study-open";
export const openStudy = () => window.dispatchEvent(new Event(OPEN));
/** A unit can be studied only when every section is written. */
export const studyReady = (u: UnitSummary) => u.status === "ready" && (u.sections_ready ?? u.sections_total ?? 0) >= (u.sections_total ?? 0);

export function StudyLayer() {
  const { module, moduleId, openTutor } = useShell();
  const [phase, setPhase] = useState<Phase>("off");
  const [unit, setUnit] = useState<UnitSummary | null>(null);
  const [minutes, setMinutes] = useState(25);
  const [dnd, setDnd] = useState(true);
  const [full, setFull] = useState(true);
  const [active, setActive] = useState(0);
  const [ask, setAsk] = useState(ASK_SEC);
  const [paused, setPaused] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [note, setNote] = useState("");
  const [page, setPage] = useState(0);
  const [pages, setPages] = useState(0);
  const t = useRef({ start: 0, last: 0, hiddenAt: 0, idle: 0, pauses: 0, seen: new Set<string>(), secs: new Set<string>(), furthest: "" });

  const units = [...(module?.units ?? [])].sort((a, b) => a.position - b.position);
  const goal = unit ? module?.goals.find((g) => g.unit_ids.includes(unit.id) || unit.goal_ids.includes(g.id)) : undefined;
  const total = unit?.sections?.length || unit?.sections_total || 0;

  // the Study button opens the ready screen on the current unit, else the next step of the dashboard
  useEffect(() => {
    const open = () => {
      if (!module) return;
      const r = parseRoute(location.pathname);
      const href = nextAction(module, module.next)?.href ?? "";
      const u = (r.name === "unit" && units.find((x) => x.id === r.unitId)) || units.find((x) => href.includes(`/u/${encodeURIComponent(x.id)}`) && studyReady(x))
        || units.find((x) => studyReady(x) && !x.studied) || units.find(studyReady) || units[0];
      if (!u) return;
      setUnit(u); setMinutes(Number(module.prefs.sessionMinutes) || 25); setPhase("ready");
    };
    addEventListener(OPEN, open);
    return () => removeEventListener(OPEN, open);
  });

  useEffect(() => {
    const b = document.body.classList;
    for (const p of ["ready", "on", "check", "done"]) b.toggle(`study-${p}`, phase === p);
    b.toggle("study-mode", phase === "on" || phase === "check");
    return () => { for (const p of ["ready", "on", "check", "done", "mode"]) b.remove(`study-${p}`); };
  }, [phase]);

  const end = useCallback(async (by: EndedBy) => {
    const s = t.current;
    const wall = Math.round((Date.now() - s.start) / 1000);
    const r: Report = {
      unitId: unit?.id ?? "", unitTitle: unit?.title ?? "", plannedMin: minutes, activeSec: active, wallSec: wall, idleSec: Math.round(s.idle),
      pauses: s.pauses, sectionsReached: s.secs.size, sectionsTotal: total, stepsSeen: s.seen.size, furthest: s.furthest,
      goal: goal?.title ?? "", focus: focusOf(active, wall, by, minutes), endedBy: by,
    };
    setReport(r); setPhase("done");
    if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
    if (dnd) req("POST", "/system/focus", { on: false }).catch(() => undefined);
    try { await req("POST", `/spaces/${encodeURIComponent(moduleId)}/engagement/events`, { kind: "study", payload: r }); }
    catch { setNote("This session could not be saved."); }
  }, [unit, minutes, active, total, goal, dnd, moduleId]);

  const start = async () => {
    if (!unit || !studyReady(units.find((x) => x.id === unit.id) ?? unit)) return;
    t.current = { start: Date.now(), last: Date.now(), hiddenAt: 0, idle: 0, pauses: 0, seen: new Set(), secs: new Set(), furthest: "" };
    setActive(0); setPaused(false); setNote(""); setPage(0); setPhase("on");
    if (!location.pathname.includes(`/u/${encodeURIComponent(unit.id)}`)) navigate(paths.unit(moduleId, unit.id));
    if (full) document.documentElement.requestFullscreen?.().catch(() => undefined);
    if (dnd) {
      try { const f = await req<{ ok: boolean; setup: string }>("POST", "/system/focus", { on: true }); if (!f.ok && f.setup) setNote(f.setup); }
      catch { setNote("Notifications could not be silenced."); }
    }
  };

  // activity, away time and the timer
  useEffect(() => {
    if (phase !== "on" && phase !== "check") return;
    const s = t.current;
    const act = () => { s.last = Date.now(); };
    const vis = () => {
      if (document.hidden) { s.hiddenAt = Date.now(); return; }
      if (s.hiddenAt && Date.now() - s.hiddenAt > AWAY_SEC * 1000 && phase === "on") { s.idle += (Date.now() - s.hiddenAt) / 1000; setAsk(ASK_SEC); setPhase("check"); }
      s.hiddenAt = 0; s.last = Date.now();
    };
    const evs = ["mousemove", "keydown", "wheel", "scroll", "pointerdown", "touchstart", "input"];
    evs.forEach((e) => addEventListener(e, act, { passive: true, capture: true }));
    document.addEventListener("visibilitychange", vis);
    const tick = setInterval(() => {
      if (phase === "check") { setAsk((a) => { if (a <= 1) { void end("idle"); return 0; } return a - 1; }); return; }
      if (paused || document.hidden) return;
      if (Date.now() - s.last > IDLE_SEC * 1000) { s.idle += IDLE_SEC; s.pauses += 1; setAsk(ASK_SEC); setPhase("check"); return; }
      setActive((x) => x + 1);
    }, 1000);
    return () => { evs.forEach((e) => removeEventListener(e, act, { capture: true })); document.removeEventListener("visibilitychange", vis); clearInterval(tick); };
  }, [phase, paused, end]);

  // while studying nothing leads away from the page: links to other pages do nothing
  useEffect(() => {
    if (phase !== "on" && phase !== "check") return;
    const stay = (e: MouseEvent) => {
      const a = (e.target as Element).closest?.("a[href]") as HTMLAnchorElement | null;
      if (!a || a.closest(".tt")) return;   // tutor sources open in a new tab
      const u = new URL(a.href, location.href);
      if (u.origin !== location.origin || u.pathname !== location.pathname) { e.preventDefault(); e.stopPropagation(); }
    };
    document.addEventListener("click", stay, true);
    return () => document.removeEventListener("click", stay, true);
  }, [phase]);

  // one section per page: mark the shown section, count it as reached, start at its top
  useEffect(() => {
    const main = document.querySelector<HTMLElement>("main.la-unit");
    if ((phase !== "on" && phase !== "check") || !main) { main?.removeAttribute("data-page"); return; }
    const secs = [...main.querySelectorAll<HTMLElement>("section.sec")];
    setPages(secs.length);
    secs.forEach((x, i) => x.toggleAttribute("data-on", i === page));
    main.setAttribute("data-page", String(page));
    const cur = secs[page];
    if (cur) { t.current.secs.add(cur.id); t.current.furthest = cur.dataset.title || cur.id; }
    window.scrollTo({ top: 0 });
    return () => { secs.forEach((x) => x.removeAttribute("data-on")); main.removeAttribute("data-page"); };
  }, [phase, page]);
  useEffect(() => {
    if (phase !== "on") return;
    const key = (e: KeyboardEvent) => {
      if ((e.target as Element).closest?.("input,textarea,select,[contenteditable]")) return;
      if (e.key === "ArrowRight") setPage((p) => Math.min(p + 1, Math.max(0, pages - 1)));
      if (e.key === "ArrowLeft") setPage((p) => Math.max(0, p - 1));
    };
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [phase, pages]);

  // the tutor folds to a slim tab when the learner goes back to the lesson, and opens again when touched
  useEffect(() => {
    if (phase !== "on" && phase !== "check") return;
    const down = (e: PointerEvent) => {
      const el = e.target as Element;
      if (el.closest?.(".tt")) { document.body.classList.remove("tt-mini"); return; }
      if (el.closest?.("main") && document.querySelector(".tt:not([hidden])")) document.body.classList.add("tt-mini");
    };
    const ask = () => document.body.classList.remove("tt-mini");
    document.addEventListener("pointerdown", down, true);
    addEventListener("la:tutor-open", ask);
    return () => { document.removeEventListener("pointerdown", down, true); removeEventListener("la:tutor-open", ask); document.body.classList.remove("tt-mini"); };
  }, [phase]);

  // how far: the step being read (unit/currentStep.ts marks it data-current)
  useEffect(() => {
    if (phase !== "on") return;
    const s = t.current;
    const mo = new MutationObserver((ms) => ms.forEach((m) => {
      const el = m.target as HTMLElement;
      if (m.attributeName !== "data-current" || !el.hasAttribute("data-current")) return;
      s.seen.add(el.id);
      const sec = el.closest<HTMLElement>("section.sec");
      if (sec?.id) { s.secs.add(sec.id); s.furthest = sec.dataset.title || sec.id; }
    }));
    mo.observe(document.body, { attributes: true, subtree: true, attributeFilter: ["data-current"] });
    return () => mo.disconnect();
  }, [phase]);

  if (phase === "off") {
    const r = parseRoute(location.pathname);
    if (r.name !== "unit") return null;
    const here = units.find((x) => x.id === r.unitId);
    if (here && !studyReady(here)) return (
      <div className="st-gate" role="status">
        <span className="la-pulse" aria-hidden="true" /><b>Being written</b>
        <span>{here.sections_ready ?? 0}/{here.sections_total ?? 0} sections ready. Study mode opens when it is finished.</span>
      </div>
    );
    return (
      <div className="st-gate" role="region" aria-label="Study mode">
        <b>This unit opens in study mode</b>
        <span>A timed, distraction-free session.</span>
        <button type="button" className="pri" onClick={openStudy}>Start studying</button>
      </div>
    );
  }
  if (!unit) return null;
  const left = Math.max(0, total - t.current.secs.size);
  const goalLine = goal ? <>Goal: <b>{goal.title}</b>{goal.due_at ? `, due ${fmtDate(goal.due_at)}` : ""}</> : null;

  return (
    <>
      {(phase === "on" || phase === "check") && (
        <div className="st-pill" role="group" aria-label="Study session">
          <span className={`st-dot${paused ? " off" : ""}`} aria-hidden="true" />
          <b className="st-time">{clock(active)}</b><span className="st-of">/ {minutes}:00</span>
          <span className="st-bar" title={`${t.current.secs.size} of ${total} sections`}><i style={{ width: `${total ? (t.current.secs.size / total) * 100 : 0}%` }} /></span>
          {active >= minutes * 60 && <span className="st-doneflag">Time's up</span>}
          <button type="button" disabled={page === 0} onClick={() => setPage((p) => Math.max(0, p - 1))} aria-label="Previous section">‹</button>
          <span className="st-page">{Math.min(page + 1, pages || 1)}/{pages || 1}</span>
          {page < pages - 1 ? <button type="button" className="st-next" onClick={() => setPage((p) => p + 1)}>Next ›</button>
            : <button type="button" className="st-next" onClick={() => end("learner")}>Finish</button>}
          <button type="button" onClick={() => openTutor()} aria-label="Ask the tutor">Tutor</button>
          <button type="button" onClick={() => { setPaused((p) => !p); if (!paused) t.current.pauses += 1; }}>{paused ? "Resume" : "Pause"}</button>
          <button type="button" className="st-end" onClick={() => end("learner")}>End</button>
        </div>
      )}
      {phase === "ready" && (
        <div className="st-veil" role="dialog" aria-modal="true" aria-labelledby="st-h">
          <div className="st-card">
            <p className="st-k">Study session</p>
            <h2 id="st-h">Ready to study?</h2>
            <p className="st-unit"><b>{unit.title}</b></p>
            {goalLine && <p className="st-goal">{goalLine}</p>}
            {!!unit.sections?.length && <ol className="st-topics">{unit.sections.map((x) => <li key={x.id}>{x.nav}</li>)}</ol>}
            <div className="st-row" role="radiogroup" aria-label="Session length">
              {[15, 25, 45, 60].map((m) => <button key={m} type="button" role="radio" aria-checked={minutes === m} onClick={() => setMinutes(m)}>{m} min</button>)}
            </div>
            <label className="st-sw"><input type="checkbox" checked={dnd} onChange={(e) => setDnd(e.target.checked)} /> Silence notifications</label>
            <label className="st-sw"><input type="checkbox" checked={full} onChange={(e) => setFull(e.target.checked)} /> Full screen</label>
            {!studyReady(units.find((x) => x.id === unit.id) ?? unit) && (
              <div className="st-wait" role="status">
                <span className="la-pulse" aria-hidden="true" />Still being written ({unit.sections_ready ?? 0}/{unit.sections_total ?? 0} sections). Study mode opens when every section is ready.
                {units.find(studyReady) && <button type="button" onClick={() => setUnit(units.find(studyReady)!)}>Study {units.find(studyReady)!.short || units.find(studyReady)!.title} instead</button>}
              </div>
            )}
            <div className="st-acts"><button type="button" onClick={() => setPhase("off")}>Not now</button>
              <button type="button" className="pri" autoFocus disabled={!studyReady(units.find((x) => x.id === unit.id) ?? unit)} onClick={start}>Start</button></div>
          </div>
        </div>
      )}
      {phase === "check" && (
        <div className="st-veil" role="alertdialog" aria-modal="true" aria-labelledby="st-c">
          <div className="st-card st-small">
            <h2 id="st-c">Continue studying?</h2>
            <p>{left ? `${left} ${left === 1 ? "section" : "sections"} left in ${unit.short || unit.title}.` : `Nearly through ${unit.short || unit.title}.`}</p>
            {goalLine && <p className="st-goal">{goalLine}</p>}
            <p className="st-count">Ending in {ask} s</p>
            <div className="st-acts"><button type="button" onClick={() => end("learner")}>End session</button>
              <button type="button" className="pri" autoFocus onClick={() => { t.current.last = Date.now(); setPhase("on"); }}>Continue</button></div>
          </div>
        </div>
      )}
      {phase === "done" && report && (
        <div className="st-veil" role="dialog" aria-modal="true" aria-labelledby="st-d">
          <div className="st-card st-small">
            <h2 id="st-d">Session saved</h2>
            <dl className="st-sum">
              <div><dt>Studied</dt><dd>{clock(report.activeSec)}</dd></div>
              <div><dt>Sections</dt><dd>{report.sectionsReached}/{report.sectionsTotal}</dd></div>
              <div><dt>Focus</dt><dd data-f={report.focus}>{{ good: "Good", ok: "Fair", low: "Low", short: "Too short" }[report.focus]}</dd></div>
            </dl>
            {note && <p className="small mute">{note}</p>}
            <div className="st-acts"><a className="la-btn" href={paths.engagement(moduleId)} onClick={() => setPhase("off")}>Engagement</a>
              <button type="button" className="pri" autoFocus onClick={() => setPhase("off")}>Done</button></div>
          </div>
        </div>
      )}
    </>
  );
}
