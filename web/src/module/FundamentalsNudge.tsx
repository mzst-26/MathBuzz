// A calm popup on a module dashboard: "Build the foundations first?" when the module leans on maths fundamentals
// the learner has not shown yet (GET /api/mathbuzz/recommend). Shown once per module, "Not now" is remembered.
import { useEffect, useRef, useState } from "react";
import { req } from "../lib/api";
import { navigate, paths } from "./router";
import "../study/study.css";

interface Needed { skill: string; title: string; reason: string }
interface Recommendation { needed: Needed[]; placementTaken: boolean; moduleId: string }

const key = (moduleId: string) => `mb:nudge:${moduleId}`;
const isDismissed = (moduleId: string): boolean => { try { return localStorage.getItem(key(moduleId)) === "1"; } catch { return false; } };
const remember = (moduleId: string): void => { try { localStorage.setItem(key(moduleId), "1"); } catch { /* private mode */ } };

export function FundamentalsNudge({ moduleId }: { moduleId: string }) {
  const [rec, setRec] = useState<Recommendation | null>(null);
  const first = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!moduleId || moduleId === "fundamentals" || isDismissed(moduleId)) return;
    let live = true;
    req<Recommendation>("GET", `/mathbuzz/recommend?moduleId=${encodeURIComponent(moduleId)}`)
      .then((r) => { if (live && r.needed.length > 0) setRec(r); })
      .catch(() => { /* the popup is a nicety, never an error */ });
    return () => { live = false; };
  }, [moduleId]);

  const open = !!rec;
  const close = () => { remember(moduleId); setRec(null); };
  useEffect(() => {
    if (!open) return;
    first.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { remember(moduleId); setRec(null); } };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, moduleId]);

  if (!rec) return null;
  const go = (to: string) => { remember(moduleId); setRec(null); navigate(to); };
  return (
    <div className="st-veil">
      <div className="st-card" role="dialog" aria-modal="true" aria-labelledby="mb-nudge-t">
        <h2 id="mb-nudge-t">Build the foundations first?</h2>
        <p className="st-goal">This module builds on a few basics. A short refresher will make it easier.</p>
        <ul className="st-topics">
          {rec.needed.map((n) => <li key={n.skill}><strong>{n.title}</strong>. {n.reason}</li>)}
        </ul>
        <div className="st-acts">
          <button type="button" className="la-btn" onClick={close}>Not now</button>
          {!rec.placementTaken && <button type="button" className="la-btn" onClick={() => go("/diagnostic")}>Take the 2-minute placement check</button>}
          <button type="button" ref={first} className="la-btn pri" onClick={() => go(paths.unit("fundamentals", `fundamentals-${rec.needed[0].skill}`))}>Take the fundamentals</button>
        </div>
      </div>
    </div>
  );
}
