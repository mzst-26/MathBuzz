// 👍 / 👎 under a tutor answer, reasons on 👎, "Remember this" and Listen (Study Hub attachFeedback).
// Ratings count for the model that wrote the answer (Models view) and repeated reasons adjust that model.
import { useState } from "react";
import { cleanSpeech } from "../lib/speech";
import { say, stop } from "../lib/voice";
import { tutorApi } from "./api";
import { REASONS } from "./quickActions";

export function FeedbackBar({ spaceId, messageId, text, onRated }: { spaceId: string; messageId: string; text: string; onRated?: () => void }) {
  const [rating, setRating] = useState<1 | -1 | 0>(0);
  const [why, setWhy] = useState(false);
  const [picked, setPicked] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const [said, setSaid] = useState("");
  const [sent, setSent] = useState(false);
  const [kept, setKept] = useState(false);
  const [speaking, setSpeaking] = useState(false);

  const rate = async (v: 1 | -1) => {
    setRating(v); setWhy(v === -1); setSent(false);
    try {
      const r = await tutorApi.feedback(spaceId, messageId, v);
      setSaid(v === 1 ? (r.remembered ? "Thanks. Kept as a helpful answer for this step." : "Thanks.") : "Thanks. Tell me why, if you like.");
      if (v === 1 && r.remembered) setKept(true);
      onRated?.();
    } catch { setSaid("Could not save the rating."); }
  };
  const send = async () => {
    setSent(true);
    try {
      const r = await tutorApi.feedback(spaceId, messageId, -1, picked, note.replace(/\s+/g, " ").trim().slice(0, 300));
      setWhy(false);
      setSaid(r.adapted?.length ? `Thanks. ${r.name || "This model"} now adapts: ${r.adapted.join("; ")}.` : "Thanks, noted.");
      onRated?.();
    } catch { setSent(false); setSaid("Could not save the feedback."); }
  };
  const remember = async () => {
    try { await tutorApi.remember(spaceId, messageId); setKept(true); setSaid("Saved to memory."); onRated?.(); }
    catch { setSaid("Could not save that to memory."); }
  };
  const listen = async () => {
    if (speaking) { stop(); setSpeaking(false); return; }
    setSpeaking(true);
    try { await say(cleanSpeech(text.replace(/\[(\d+)\]/g, "").replace(/[*_`#>$]/g, ""))); } catch { /* the voice shows its own install hint */ }
    finally { setSpeaking(false); }
  };

  return (
    <>
      <div className="tt-fbk noread" role="group" aria-label="Rate this answer">
        <button type="button" className="tt-up" aria-pressed={rating === 1} aria-label="Helpful" title="Helpful" onClick={() => rate(1)}>👍</button>
        <button type="button" className="tt-down" aria-pressed={rating === -1} aria-label="Not helpful" title="Not helpful" onClick={() => rate(-1)}>👎</button>
        <button type="button" className="tt-rem" disabled={kept} onClick={remember}>{kept ? "Remembered" : "Remember this"}</button>
        <button type="button" className="tt-say" aria-pressed={speaking} onClick={listen}>{speaking ? "Stop" : "Listen"}</button>
        <span className="tt-fbmsg small mute" role="status">{said}</span>
      </div>
      <div className="tt-why" hidden={!why}>
        <p className="tt-whyq">What was wrong? (optional)</p>
        <div className="tt-chips" role="group" aria-label="Reasons">
          {REASONS.map(([id, label]) => (
            <button key={id} type="button" data-r={id} aria-pressed={picked.includes(id)}
              onClick={() => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))}>{label}</button>
          ))}
        </div>
        <label className="vh" htmlFor={`tt-why-${messageId}`}>Anything else about this answer</label>
        <input id={`tt-why-${messageId}`} type="text" maxLength={300} autoComplete="off" placeholder="Anything else? (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
        <button type="button" className="pri" disabled={sent} onClick={send}>Send feedback</button>
      </div>
    </>
  );
}
