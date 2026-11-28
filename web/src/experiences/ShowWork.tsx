// Show your work: a quick sketch or a photo of handwork, looked at by the vision model against a few criteria.
// When no vision model is installed the learner checks the same criteria themselves.
import { useRef, useState } from "react";
import { req } from "../lib/api";
import type { WidgetProps } from "./types";

interface WorkSpec { brief: string; criteria: string[]; mode: "photo" | "sketch" | "both"; subject: string }
interface Mark { criterion: string; verdict: "yes" | "partly" | "no"; why: string }
interface Review { available: boolean; message?: string; marks?: Mark[]; next?: string; text?: string }

const W = 560, H = 360;

/** A photo shrunk to at most 1024 pixels on its long side, as a jpeg data address. */
async function shrink(file: File): Promise<string> {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => bad(new Error("That file is not a picture.")); i.src = url; });
    const k = Math.min(1, 1024 / Math.max(img.width, img.height));
    const c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.85);
  } finally { URL.revokeObjectURL(url); }
}

export function ShowWork({ spec, report }: WidgetProps<WorkSpec>) {
  const modes = spec.mode === "both" ? (["sketch", "photo"] as const) : ([spec.mode] as const);
  const [mode, setMode] = useState<"sketch" | "photo">(modes[0]);
  const [photo, setPhoto] = useState("");
  const [inked, setInked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [review, setReview] = useState<Review | null>(null);
  const [mine, setMine] = useState<Record<number, boolean>>({});
  const cv = useRef<HTMLCanvasElement>(null);
  const down = useRef(false);

  const at = (e: React.PointerEvent) => { const r = cv.current!.getBoundingClientRect(); return { x: ((e.clientX - r.left) / r.width) * W, y: ((e.clientY - r.top) / r.height) * H }; };
  const begin = (e: React.PointerEvent) => { const g = cv.current!.getContext("2d")!; down.current = true; cv.current!.setPointerCapture(e.pointerId); const p = at(e); g.beginPath(); g.moveTo(p.x, p.y); setInked(true); };
  const draw = (e: React.PointerEvent) => { if (!down.current) return; const g = cv.current!.getContext("2d")!; g.lineWidth = 2.5; g.lineCap = "round"; g.strokeStyle = "#2b2b2b"; const p = at(e); g.lineTo(p.x, p.y); g.stroke(); };
  const end = () => { down.current = false; };
  const clear = () => { const g = cv.current!.getContext("2d")!; g.fillStyle = "#fff"; g.fillRect(0, 0, W, H); setInked(false); };
  const ready = mode === "photo" ? !!photo : inked;

  const pick = async (f: File | undefined) => {
    if (!f) return;
    setErr("");
    try { setPhoto(await shrink(f)); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
  };
  const send = async () => {
    let image = photo;
    if (mode === "sketch") {
      const out = document.createElement("canvas"); out.width = W; out.height = H;
      const g = out.getContext("2d")!; g.fillStyle = "#fff"; g.fillRect(0, 0, W, H); g.drawImage(cv.current!, 0, 0);
      image = out.toDataURL("image/jpeg", 0.85);
    }
    setBusy(true); setErr("");
    try {
      const r = await req<Review>("POST", "/api/work/review", { image, brief: spec.brief, criteria: spec.criteria, subject: spec.subject });
      setReview(r);
      if (r.available) {
        const yes = (r.marks ?? []).filter((m) => m.verdict === "yes").length;
        report({ action: "reviewed", score: spec.criteria.length ? yes / spec.criteria.length : 0, correct: !!r.marks?.length && yes === spec.criteria.length });
      }
    } catch (e) { setErr(`Could not get feedback: ${e instanceof Error ? e.message : String(e)}`); }
    finally { setBusy(false); }
  };
  const finishSelf = () => report({ action: "self-checked", correct: spec.criteria.every((_, i) => mine[i]) });

  return (
    <div className="xp-body xp-showwork">
      {spec.brief ? <p className="xp-dim">{spec.brief}</p> : null}
      {modes.length > 1 ? (
        <div className="xp-seg" role="radiogroup" aria-label="How to show it">
          <button type="button" role="radio" aria-checked={mode === "sketch"} onClick={() => setMode("sketch")}>Sketch here</button>
          <button type="button" role="radio" aria-checked={mode === "photo"} onClick={() => setMode("photo")}>Photo of my work</button>
        </div>
      ) : null}
      {mode === "sketch" ? (
        <div>
          <canvas ref={cv} width={W} height={H} className="xp-pad" aria-label="Sketch pad" onPointerDown={begin} onPointerMove={draw} onPointerUp={end} onPointerLeave={end}
          />
          <div className="xp-row"><button type="button" className="xp-btn ghost" onClick={clear}>Clear</button></div>
        </div>
      ) : (
        <div className="xp-row">
          <label className="xp-btn ghost xp-file">Choose or take a photo<input type="file" accept="image/*" capture="environment" onChange={(e) => pick(e.target.files?.[0])} hidden /></label>
          {photo ? <img className="xp-photo" src={photo} alt="Your work" /> : <span className="xp-dim">A clear, well-lit picture works best.</span>}
        </div>
      )}
      <ul className="xp-criteria">{spec.criteria.map((c, i) => <li key={i}>{c}</li>)}</ul>
      <div className="xp-row"><button type="button" className="xp-btn" disabled={!ready || busy} onClick={send}>{busy ? "Looking…" : "Get feedback on my work"}</button></div>
      {err ? <p className="xp-warn" role="alert">{err}</p> : null}
      {review?.available ? (
        <div className="xp-verdict" role="status">
          {review.marks?.length ? <ul>{review.marks.map((m, i) => <li key={i}><b>{m.verdict === "yes" ? "✓" : m.verdict === "partly" ? "~" : "✗"}</b> {m.criterion}{m.why ? <> <span className="xp-dim">{m.why}</span></> : null}</li>)}</ul>
            : <p>{review.text}</p>}
          {review.next ? <p><b>Next:</b> {review.next}</p> : null}
        </div>
      ) : null}
      {review && !review.available ? (
        <div className="xp-verdict" role="status">
          <p>{review.message || "No vision model is installed, so check it yourself against the list."} Install one from the install suggestions to get feedback here.</p>
          {spec.criteria.map((c, i) => <label key={i} className="xp-sel"><input type="checkbox" checked={!!mine[i]} onChange={(e) => setMine((o) => ({ ...o, [i]: e.target.checked }))} /> {c}</label>)}
          <button type="button" className="xp-btn ghost" onClick={finishSelf}>Done</button>
        </div>
      ) : null}
    </div>
  );
}
