// The visible "Bigger figure" switch on every figure panel: compact figures by default, a split view on request.
import { useEffect, useState } from "react";

const KEY = "la:fig-size";
const EVT = "la:fig-size";
const read = () => { try { return localStorage.getItem(KEY) === "big"; } catch { return false; } };
if (typeof document !== "undefined") document.body?.classList.toggle("fig-big", read());

export function FigSize({ title, inline }: { title?: string; inline?: boolean } = {}) {
  const [big, setBig] = useState(read);
  useEffect(() => { const on = () => setBig(read()); addEventListener(EVT, on); return () => removeEventListener(EVT, on); }, []);
  const flip = () => {
    const next = !big;
    try { localStorage.setItem(KEY, next ? "big" : "small"); } catch { /* private mode */ }
    document.body.classList.toggle("fig-big", next);
    dispatchEvent(new Event(EVT));
  };
  return (
    <button type="button" className={`la-figbtn${inline ? " la-figbtn-inline" : ""}`} aria-pressed={big} onClick={flip}>
      <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
        {big ? <path d="M6 2v4H2M10 2v4h4M6 14v-4H2M10 14v-4h4" /> : <path d="M2 6V2h4M14 6V2h-4M2 10v4h4M14 10v4h-4" />}
      </svg>
      {inline ? <>Show figure{title ? <span className="la-figname">: {title}</span> : null}</> : big ? "Smaller figure" : "Bigger figure"}
    </button>
  );
}
