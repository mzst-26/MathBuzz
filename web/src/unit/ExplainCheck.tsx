// The result of "Check my explanation" on a step (backend orchestrator/explain_check.py), like the Study Hub
// tutor's check (site/assets/js/tutor/tutor.js): a verdict (Correct / Partly there / Not yet) with what was right,
// what is missing, what was wrong (a misconception) and one tip; the step's key ideas you used and missed; and,
// when the key-idea count and the model disagree strongly, "The tutor isn't sure" with both verdicts instead of a
// confident answer. 👍/👎 says whether the check was fair (stored server-side). Model text is rendered as plain text.
import { createContext, useState } from "react";
import { moduleApi } from "../lib/api";
import type { ExplainVerdict, StepEventResult } from "../lib/module";

/* Same rule as the server (orchestrator/explain_check.py content_word_count, MIN_WORDS): fewer than 4 content words
   is not an attempt, so it is not sent (no check, nothing stored, no learning signal). */
export const MIN_WORDS = 4;
const FUNCTION_WORDS = new Set(("a an the and or but if so of to in on at by for with from into onto as is are was were be been " +
  "being am it its this that these those there here i me my we our you your he she they them their his her him not no do " +
  "does did done have has had can could would should will shall may might must just very really than then too also").split(" "));
export function contentWords(text: string): number {
  const t = text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const words = (t.match(/[a-z]+(?:'[a-z]+)?/g) ?? []).filter((w) => w.length >= 2 && !FUNCTION_WORDS.has(w) && !FUNCTION_WORDS.has(w.replace("'", "")));
  return words.length + (t.match(/\d+(?:\.\d+)?/g) ?? []).length;
}
export const TOO_SHORT = "Add a sentence or two in your own words: what the step says, and why it is true.";

/** The latest stored check per step (UnitDetail.explain_checks), so a reload shows it. */
export const ExplainPriorContext = createContext<Record<string, StepEventResult>>({});

export const VERDICT_LABEL: Record<ExplainVerdict, string> = { correct: "Correct", partly: "Partly there", not_yet: "Not yet" };

export function ExplainResult({ check }: { check: StepEventResult }) {
  const [fb, setFb] = useState<"up" | "down" | null>(check.feedback_value ?? null);
  const [fbErr, setFbErr] = useState("");
  const unsure = !!check.tutor_unsure;
  const v = check.verdict;
  const cls = unsure ? "" : v === "correct" ? "ok" : v === "not_yet" ? "no" : "";
  const nKeys = check.key_ideas_total ?? ((check.key_ideas_found?.length ?? 0) + (check.key_ideas_missing?.length ?? 0));
  const structured = check.right !== undefined || check.tip !== undefined;
  const send = async (value: 1 | -1) => {
    if (!check.check_id) return;
    const next = value > 0 ? "up" : "down";
    const old = fb;
    setFb(next); setFbErr("");
    try { await moduleApi.checkFeedback(check.check_id, value); }
    catch { setFb(old); setFbErr("Not saved. Try again."); }
  };
  return (
    <div className={`msg la-xc ${cls}`} data-verdict={unsure ? "unsure" : v}>
      {unsure ? (
        <>
          <p className="la-xc-v"><b>The tutor isn't sure.</b> Compare your explanation with the step yourself.</p>
          <p className="small la-xc-both">
            The checker says <b>{check.model_verdict ? VERDICT_LABEL[check.model_verdict] : "?"}</b>; the key-idea count
            says <b>{check.key_verdict ? VERDICT_LABEL[check.key_verdict] : "?"}</b> ({check.key_ideas_found?.length ?? 0} of {nKeys}).
            {check.unsure_reason ? ` Why: ${check.unsure_reason}.` : ""} This check is not counted against you.
          </p>
        </>
      ) : (
        <p className="la-xc-v"><b>{v ? VERDICT_LABEL[v] : "Checked"}.</b>{check.offtopic ? " This doesn't seem to be about this step." : ""}
          {!structured && check.feedback ? ` ${check.feedback}` : ""}</p>
      )}
      {structured ? (
        <ul className="small la-xc-parts">
          {check.right ? <li><b>Right:</b> {check.right}</li> : null}
          {check.wrong ? <li><b>Not quite:</b> {check.wrong}</li> : null}
          {check.missing ? <li><b>Not found in your answer:</b> {check.missing}</li> : null}
          {check.tip ? <li><b>Tip:</b> {check.tip}</li> : null}
        </ul>
      ) : null}
      {check.key_ideas_found?.length ? <p className="small la-xc-k"><b>Key ideas you used:</b> {check.key_ideas_found.join("; ")}</p> : null}
      {check.key_ideas_missing?.length ? <p className="small la-xc-k"><b>Key ideas not found in your answer:</b> {check.key_ideas_missing.join("; ")}</p> : null}
      {check.key_ideas_hidden && !check.key_ideas_missing?.length && (check.key_ideas_missing_count ?? 0) > 0 ? (
        <p className="small la-xc-k la-xc-count"><b>Key ideas to bring in:</b> {check.key_ideas_missing_count} more{nKeys ? ` (of ${nKeys})` : ""}.
          Write a fuller explanation, a few sentences on what the step says and why, and the next check names them.</p>
      ) : null}
      {check.misconception_recorded ? <p className="small mute la-xc-k">Saved on My learning as a misconception to revisit.</p> : null}
      {!unsure && check.model_verdict === null && check.uncertain ? <p className="small mute la-xc-k">The AI checker wasn't available, so only the key ideas were compared.</p> : null}
      {!unsure && v === "not_yet" ? <p className="small mute la-xc-k">This step now appears under “What you're struggling with” on My learning.</p> : null}
      {check.check_id ? (
        <div className="la-fb" role="group" aria-label="Was this check fair?">
          <span className="small mute">Was this check fair?</span>
          <button type="button" aria-pressed={fb === "up"} aria-label="Yes, fair" title="Yes, fair" onClick={() => send(1)}>👍</button>
          <button type="button" aria-pressed={fb === "down"} aria-label="No, not fair" title="No, not fair" onClick={() => send(-1)}>👎</button>
          {fbErr ? <span className="small" role="alert">{fbErr}</span> : fb ? <span className="small mute">Thanks, noted.</span> : null}
        </div>
      ) : null}
    </div>
  );
}
