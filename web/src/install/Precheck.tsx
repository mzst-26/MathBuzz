// The small check shown when Install is pressed: speed, time, battery and advice, then Download or Not now.
import { useEffect, useState } from "react";
import { sizeText } from "./api";
import { estimate, runCheck, timeText, type Check } from "./precheckRules";

export function Precheck({ sizeMb, onGo, onCancel }: { sizeMb: number; onGo: () => void; onCancel: () => void }) {
  const [check, setCheck] = useState<Check | null>(null);
  useEffect(() => { let live = true; runCheck().then((c) => live && setCheck(c)); return () => { live = false; }; }, []);
  if (!check) return <div className="la-pre" role="status"><span className="la-inst-spin" aria-hidden="true" style={{ display: "inline-block" }} /> Checking speed and battery…</div>;
  const e = estimate(sizeMb, check);
  return (
    <div className="la-pre" data-level={e.level} role="group" aria-label="Before downloading">
      <div className="la-pre-facts">
        <span title="Download size">⬇ {sizeText(sizeMb)}</span>
        <span title="Measured internet speed">{check.mbps ? `${check.mbps} Mbps` : "speed unknown"}</span>
        <span title="Estimated time"><b>{timeText(e.minutes)}</b></span>
        {check.battery && <span title="Battery">{check.battery.charging ? "🔌" : "🔋"} {check.battery.percent}%{e.drain !== null ? ` · uses ~${e.drain}%` : ""}</span>}
      </div>
      <p className="la-pre-tip">{e.tips.join(" ")}</p>
      <div className="la-pre-acts">
        <button type="button" onClick={onCancel}>Not now</button>
        <button type="button" className="la-inst-btn pri" onClick={onGo}>{e.level === "stop" ? "Download anyway" : "Download"}</button>
      </div>
    </div>
  );
}
