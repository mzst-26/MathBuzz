// Study mode rules without the page: focus rating and the session report sent to the Engagement Centre.
export const IDLE_SEC = 120;     // no mouse, key, scroll or typing for this long: ask "Continue studying?"
export const AWAY_SEC = 60;      // this long in another window or tab: ask on return
export const ASK_SEC = 60;       // no answer to the question in this time: the session ends as low focus

export type EndedBy = "learner" | "idle" | "left";
export interface Report {
  unitId: string; unitTitle: string; plannedMin: number; activeSec: number; wallSec: number; idleSec: number; pauses: number;
  sectionsReached: number; sectionsTotal: number; stepsSeen: number; furthest: string; goal: string; focus: "good" | "ok" | "low" | "short"; endedBy: EndedBy;
}

// "short": under 2 minutes is too little to judge; a session ended before half the planned time is at most "ok"
export function focusOf(activeSec: number, wallSec: number, endedBy: EndedBy, plannedMin = 0): Report["focus"] {
  if (endedBy === "idle") return "low";
  if (activeSec < 120) return "short";
  const r = wallSec > 0 ? activeSec / wallSec : 1;
  if (r < 0.6) return "low";
  if (r < 0.85 || (plannedMin > 0 && activeSec < plannedMin * 30)) return "ok";
  return "good";
}

export const clock = (sec: number) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
