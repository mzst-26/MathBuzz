// Study mode around a MathBuzz lesson. Mirrors src/study/StudyLayer.tsx (ready card, floating pill, idle check, summary)
// but without module units. Uses the same rules (session.ts) and classes (study.css).
import { useCallback, useEffect, useRef, useState } from "react";
import { req } from "../lib/api";
import { ASK_SEC, AWAY_SEC, clock, focusOf, IDLE_SEC, type EndedBy, type Report } from "../study/session";
import "../study/study.css";
import { useLang } from "./i18n";
import { ANSWER_EVT } from "./Quiz";

type Phase = "off" | "ready" | "on" | "check" | "done";

export function MathStudy({ title }: { title: string }) {
  const { t } = useLang();
  const [phase, setPhase] = useState<Phase>("ready");
  const [minutes, setMinutes] = useState(25);
  const [dnd, setDnd] = useState(true);
  const [full, setFull] = useState(true);
  const [active, setActive] = useState(0);
  const [ask, setAsk] = useState(ASK_SEC);
  const [paused, setPaused] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [note, setNote] = useState("");
  const s = useRef({ start: 0, last: 0, hiddenAt: 0, idle: 0, pauses: 0, answers: 0 });

  useEffect(() => {
    const b = document.body.classList;
    for (const p of ["ready", "on", "check", "done"]) b.toggle(`study-${p}`, phase === p);
    b.toggle("study-mode", phase === "on" || phase === "check");
    return () => { for (const p of ["ready", "on", "check", "done", "mode"]) b.remove(`study-${p}`); };
  }, [phase]);
  useEffect(() => { const on = () => { s.current.answers += 1; }; addEventListener(ANSWER_EVT, on); return () => removeEventListener(ANSWER_EVT, on); }, []);

  const end = useCallback((by: EndedBy) => {
    const c = s.current;
    const wall = Math.round((Date.now() - c.start) / 1000);
    setReport({ unitId: "", unitTitle: title, plannedMin: minutes, activeSec: active, wallSec: wall, idleSec: Math.round(c.idle), pauses: c.pauses,
      sectionsReached: c.answers, sectionsTotal: 3, stepsSeen: c.answers, furthest: "", goal: "", focus: focusOf(active, wall, by, minutes), endedBy: by });
    setPhase("done");
    if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
    if (dnd) req("POST", "/system/focus", { on: false }).catch(() => undefined);
  }, [title, minutes, active, dnd]);

  const start = async () => {
    s.current = { start: Date.now(), last: Date.now(), hiddenAt: 0, idle: 0, pauses: 0, answers: 0 };
    setActive(0); setPaused(false); setNote(""); setPhase("on");
    if (full) document.documentElement.requestFullscreen?.().catch(() => undefined);
    if (dnd) {
      try { const f = await req<{ ok: boolean; setup: string }>("POST", "/system/focus", { on: true }); if (!f.ok && f.setup) setNote(f.setup); }
      catch { setNote(t("dndFail")); }
    }
  };

  useEffect(() => {
    if (phase !== "on" && phase !== "check") return;
    const c = s.current;
    const act = () => { c.last = Date.now(); };
    const vis = () => {
      if (document.hidden) { c.hiddenAt = Date.now(); return; }
      if (c.hiddenAt && Date.now() - c.hiddenAt > AWAY_SEC * 1000 && phase === "on") { c.idle += (Date.now() - c.hiddenAt) / 1000; setAsk(ASK_SEC); setPhase("check"); }
      c.hiddenAt = 0; c.last = Date.now();
    };
    const evs = ["mousemove", "keydown", "wheel", "scroll", "pointerdown", "touchstart", "input"];
    evs.forEach((e) => addEventListener(e, act, { passive: true, capture: true }));
    document.addEventListener("visibilitychange", vis);
    const tick = setInterval(() => {
      if (phase === "check") { setAsk((a) => { if (a <= 1) { end("idle"); return 0; } return a - 1; }); return; }
      if (paused || document.hidden) return;
      if (Date.now() - c.last > IDLE_SEC * 1000) { c.idle += IDLE_SEC; c.pauses += 1; setAsk(ASK_SEC); setPhase("check"); return; }
      setActive((x) => x + 1);
    }, 1000);
    return () => { evs.forEach((e) => removeEventListener(e, act, { capture: true })); document.removeEventListener("visibilitychange", vis); clearInterval(tick); };
  }, [phase, paused, end]);

  if (phase === "off") return (
    <div className="mb-gate" role="region" aria-label={t("study")}><b>{t("study")}</b>
      <button type="button" className="la-btn pri" onClick={() => setPhase("ready")}>{t("start")}</button></div>
  );
  return (
    <>
      {(phase === "on" || phase === "check") && (
        <div className="st-pill" role="group" aria-label={t("studySession")}>
          <span className={`st-dot${paused ? " off" : ""}`} aria-hidden="true" />
          <b className="st-time">{clock(active)}</b><span className="st-of">/ {minutes}:00</span>
          {active >= minutes * 60 && <span className="st-doneflag">{t("timesUp")}</span>}
          <button type="button" onClick={() => { setPaused((p) => !p); if (!paused) s.current.pauses += 1; }}>{paused ? t("resume") : t("pause")}</button>
          <button type="button" className="st-end" onClick={() => end("learner")}>{t("end")}</button>
        </div>
      )}
      {phase === "ready" && (
        <div className="st-veil" role="dialog" aria-modal="true" aria-labelledby="st-h">
          <div className="st-card">
            <p className="st-k">{t("studySession")}</p>
            <h2 id="st-h">{t("studyReady")}</h2>
            <p className="st-unit"><b>{title}</b></p>
            <div className="st-row" role="radiogroup" aria-label={t("len")}>
              {[15, 25, 45, 60].map((m) => <button key={m} type="button" role="radio" aria-checked={minutes === m} onClick={() => setMinutes(m)}>{m} {t("minutes")}</button>)}
            </div>
            <label className="st-sw"><input type="checkbox" checked={dnd} onChange={(e) => setDnd(e.target.checked)} /> {t("silence")}</label>
            <label className="st-sw"><input type="checkbox" checked={full} onChange={(e) => setFull(e.target.checked)} /> {t("full")}</label>
            <div className="st-acts"><button type="button" onClick={() => setPhase("off")}>{t("notNow")}</button>
              <button type="button" className="pri" autoFocus onClick={start}>{t("start")}</button></div>
          </div>
        </div>
      )}
      {phase === "check" && (
        <div className="st-veil" role="alertdialog" aria-modal="true" aria-labelledby="st-c">
          <div className="st-card st-small">
            <h2 id="st-c">{t("contStudy")}</h2>
            <p>{title}</p>
            <p className="st-count">{t("leftIn")} {ask} {t("seconds")}</p>
            <div className="st-acts"><button type="button" onClick={() => end("learner")}>{t("endSession")}</button>
              <button type="button" className="pri" autoFocus onClick={() => { s.current.last = Date.now(); setPhase("on"); }}>{t("continue")}</button></div>
          </div>
        </div>
      )}
      {phase === "done" && report && (
        <div className="st-veil" role="dialog" aria-modal="true" aria-labelledby="st-d">
          <div className="st-card st-small">
            <h2 id="st-d">{t("saved")}</h2>
            <dl className="st-sum">
              <div><dt>{t("studied")}</dt><dd>{clock(report.activeSec)}</dd></div>
              <div><dt>{t("quizzes")}</dt><dd>{report.sectionsReached}</dd></div>
              <div><dt>{t("focus")}</dt><dd data-f={report.focus}>{t(report.focus === "ok" ? "fair" : report.focus)}</dd></div>
            </dl>
            {note && <p className="small mute">{note}</p>}
            <div className="st-acts"><button type="button" className="pri" autoFocus onClick={() => setPhase("off")}>{t("doneBtn")}</button></div>
          </div>
        </div>
      )}
    </>
  );
}
