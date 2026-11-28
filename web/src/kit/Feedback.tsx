// Thumbs up, thumbs down and an optional short note on one AI-made output (section, step, visual, tutor answer,
// exercise, video, answer). Saves at once; the note after a thumbs down is optional and saved when sent.
// The space comes from the `spaceId` prop or from <FeedbackSpace.Provider value={spaceId}> higher up the page.
import { createContext, useContext, useState } from "react";
import { engagementApi, type EngagementApi, type FeedbackTarget } from "../engagement/api";
import "./feedback.css";

export const FeedbackSpace = createContext<string>("");

const Up = () => <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 11v9H4v-9h3zm0 0l4-8c1.7 0 2.5 1.2 2.2 2.8L12.8 9H19a2 2 0 0 1 2 2.4l-1.3 6.5A2 2 0 0 1 17.8 20H7" /></svg>;
const Down = () => <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 13V4H4v9h3zm0 0l4 8c1.7 0 2.5-1.2 2.2-2.8L12.8 15H19a2 2 0 0 0 2-2.4l-1.3-6.5A2 2 0 0 0 17.8 4H7" /></svg>;

export interface FeedbackProps { target: FeedbackTarget; spaceId?: string; api?: Pick<EngagementApi, "feedback">; label?: string; onSaved?: (verdict: "up" | "down") => void }

export function Feedback({ target, spaceId, api = engagementApi, label = "this", onSaved }: FeedbackProps) {
  const fromContext = useContext(FeedbackSpace);
  const space = spaceId ?? fromContext;
  const [verdict, setVerdict] = useState<"up" | "down" | null>(null);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const id = `fb-${target.kind}-${target.id}`.replace(/[^A-Za-z0-9_-]/g, "_");
  if (!space) return null;

  const save = async (v: "up" | "down", text = "") => {
    setBusy(true);
    try {
      await api.feedback(space, target, v, text);
      setVerdict(v);
      setMsg(v === "up" ? "Thanks." : text ? "Thanks, noted." : "Thanks. Tell us why, if you like.");
      onSaved?.(v);
    } catch { setMsg("Could not save."); }
    finally { setBusy(false); }
  };

  return (
    <span className="fb noread" role="group" aria-label={`Feedback on ${label}`} data-done={verdict ? "1" : undefined}>
      {!verdict && <span className="fb-q" aria-hidden="true">Helpful?</span>}
      <button type="button" className="fb-btn" data-v="up" aria-pressed={verdict === "up"} aria-label={`Helpful: ${label}`} title="Helpful" disabled={busy} onClick={() => save("up")}><Up /></button>
      <button type="button" className="fb-btn" data-v="down" aria-pressed={verdict === "down"} aria-label={`Not helpful: ${label}`} title="Not helpful" disabled={busy} onClick={() => save("down", note)}><Down /></button>
      {verdict === "down" && (
        <span className="fb-note">
          <label className="vh" htmlFor={id}>What was wrong? (optional)</label>
          <input id={id} type="text" maxLength={300} autoComplete="off" placeholder="What was wrong? (optional)" value={note}
            onChange={(e) => setNote(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") void save("down", note.trim()); }} />
          <button type="button" className="fb-btn" disabled={busy || !note.trim()} onClick={() => save("down", note.trim())}>Send</button>
        </span>
      )}
      <span className="fb-msg" role="status">{msg}</span>
    </span>
  );
}
