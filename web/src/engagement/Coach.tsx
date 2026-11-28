// The top of the Engagement Centre: one thing to do now with a Start studying button, then the week of study
// sessions (minutes per day coloured by focus), the streak and the focus trend. Everything else sits below, folded.
import type { Insights, StudySession } from "./api";
import { openStudy } from "../study/StudyLayer";

const DAY = 86400;
const FOCUS: Record<StudySession["focus"], string> = { good: "Good", ok: "Fair", low: "Low", short: "Too short" };

/** The last 7 days, oldest first: minutes studied and the weakest focus of the day. */
export function week(sessions: StudySession[], now = Date.now() / 1000) {
  const today = Math.floor(now / DAY);
  const days = Array.from({ length: 7 }, (_, i) => ({ day: today - 6 + i, min: 0, focus: "" as "" | StudySession["focus"] }));
  const rank = { low: 0, ok: 1, short: 2, good: 3 } as const;
  for (const s of sessions) {
    const d = days.find((x) => x.day === Math.floor(s.t / DAY));
    if (!d) continue;
    d.min += s.activeSec / 60;
    if (s.focus !== "short" && (!d.focus || rank[s.focus] < rank[d.focus as keyof typeof rank])) d.focus = s.focus;
  }
  return days;
}

/** Days in a row with any study, counting back from today (or yesterday). */
export function streak(sessions: StudySession[], now = Date.now() / 1000): number {
  const days = new Set(sessions.filter((s) => s.activeSec >= 120).map((s) => Math.floor(s.t / DAY)));
  let d = Math.floor(now / DAY);
  if (!days.has(d)) d -= 1;
  let n = 0;
  while (days.has(d)) { n++; d--; }
  return n;
}

export function Coach({ insights, sessions }: { insights: Insights; sessions: StudySession[] }) {
  const next = insights.reviseNext[0] ?? insights.teachNext[0] ?? insights.repeatedDifficulties[0];
  const verb = next ? (insights.reviseNext[0] === next ? "Revise" : insights.teachNext[0] === next ? "Learn" : "Fix") : "";
  const days = week(sessions);
  const max = Math.max(25, ...days.map((d) => d.min));
  const total = Math.round(days.reduce((n, d) => n + d.min, 0));
  const lowRun = sessions.slice(0, 3).length === 3 && sessions.slice(0, 3).every((s) => s.focus === "low");
  const names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  return (
    <div className="eg-coach">
      <div className="eg-now">
        <p className="eg-k">Do this now</p>
        {next ? <><h3>{verb} {next.name}</h3><p>{next.reason}</p></> : <><h3>Start your first session</h3><p>Study a unit and this fills in.</p></>}
        <button type="button" className="pri" onClick={openStudy}>Start studying</button>
      </div>
      <div className="eg-week" aria-label={`Study this week: ${total} minutes`}>
        <div className="eg-stats">
          <div><b>{total}</b><span>min this week</span></div>
          <div><b>{streak(sessions)}</b><span>day streak</span></div>
          <div><b>{sessions[0] ? FOCUS[sessions[0].focus] : "–"}</b><span>last focus</span></div>
        </div>
        <div className="eg-bars">
          {days.map((d) => (
            <div key={d.day} className="eg-bar" title={`${Math.round(d.min)} min`}>
              <i data-f={d.focus || "none"} style={{ height: `${Math.max(d.min ? 6 : 2, (d.min / max) * 100)}%` }} />
              <small>{names[new Date(d.day * DAY * 1000).getUTCDay()]}</small>
            </div>
          ))}
        </div>
        {lowRun && <p className="eg-warn">Three low-focus sessions in a row. Try 15 minutes with notifications silenced.</p>}
      </div>
    </div>
  );
}
