// "Explain it back" for one step. While it is active the step's text is blurred with CSS so it cannot be read
// (it stays in the DOM, and is aria-hidden and inert so a screen reader is not given it either). Cancel or
// Escape leaves it untouched; Submit saves the answer, runs the check by itself (backend: orchestrator/
// explain_check.py + explain_tiny.py, role explainCheck) and then unblurs and shows the short result.
import { useContext, useEffect, useRef, useState } from "react";
import { ApiError, moduleApi } from "../lib/api";
import { stopSpeaking } from "../lib/speech";
import type { StepEventResult } from "../lib/module";
import { ExplainPriorContext, ExplainResult, MIN_WORDS, TOO_SHORT, contentWords } from "./ExplainCheck";
import { unitStore } from "./blocks";
import "./ExplainCheck.css";

/** The saved-but-not-checked answer (the checker was too slow): the server sends check_pending instead of a verdict. */
export type ExplainOutcome = StepEventResult & { check_pending?: boolean };

const BLUR_ATTR = "data-xblur";

/** Blurs every child of `region` except the ones that hold `keep`; returns the function that undoes it.
 *  The nodes stay in the DOM (the app can still read them); aria-hidden and inert keep assistive tech out. */
export function blurRegion(region: HTMLElement, keep: HTMLElement[]): () => void {
  const touched: { el: HTMLElement; ariaHidden: string | null; inert: boolean }[] = [];
  // a wrapper with display: contents draws no box, so a filter on it does nothing: blur its children instead
  const flat = (els: HTMLElement[]): HTMLElement[] => els.flatMap((el) =>
    typeof getComputedStyle === "function" && getComputedStyle(el).display === "contents" ? flat(Array.from(el.children) as HTMLElement[]) : [el]);
  for (const el of flat(Array.from(region.children) as HTMLElement[])) {
    if (keep.some((k) => el === k || el.contains(k))) continue;
    touched.push({ el, ariaHidden: el.getAttribute("aria-hidden"), inert: el.hasAttribute("inert") });
    el.setAttribute(BLUR_ATTR, "");
    el.setAttribute("aria-hidden", "true");
    el.setAttribute("inert", "");
  }
  region.setAttribute("data-explaining", "");
  return () => {
    for (const t of touched) {
      t.el.removeAttribute(BLUR_ATTR);
      if (t.ariaHidden === null) t.el.removeAttribute("aria-hidden"); else t.el.setAttribute("aria-hidden", t.ariaHidden);
      if (!t.inert) t.el.removeAttribute("inert");
    }
    region.removeAttribute("data-explaining");
  };
}

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function ExplainCheckPanel({ unitId, stepId, rev, regionRef, onClose, onChanged }: {
  unitId: string; stepId: string; rev?: number;
  /** The element holding what is explained (the step); the panel must sit inside it. */
  regionRef: React.RefObject<HTMLElement | null>;
  /** Cancel, Escape and "Done": the caller hides the panel. */
  onClose: () => void;
  onChanged?: () => void;
}) {
  const noteKey = `explain:${unitId}:${stepId}`;
  const prior = useContext(ExplainPriorContext)[stepId] ?? null;
  const [note, setNote] = useState(() => unitStore.get(noteKey) ?? "");
  // a check stored earlier is shown first, with Explain again; otherwise the panel opens ready to write
  const [active, setActive] = useState(!prior);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [outcome, setOutcome] = useState<ExplainOutcome | null>(prior);
  // up to three hints from the light model, each one stronger than the last
  const [hints, setHints] = useState<string[]>([]);
  const [hinting, setHinting] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const result = useRef<HTMLDivElement>(null);
  const cancelled = useRef(false);
  const opener = useRef<Element | null>(typeof document === "undefined" ? null : document.activeElement);

  // blur while active; the cleanup unblurs (Cancel, Submit finishing, or the panel closing)
  useEffect(() => {
    const region = regionRef.current;
    if (!active || !region || !panel.current) return;
    // text already queued for read-aloud was taken before the blur, so it is stopped (Explain again included)
    stopSpeaking();
    const undo = blurRegion(region, [panel.current]);
    box.current?.focus();
    return undo;
  }, [active, regionRef]);

  const cancel = () => {
    if (busy) return;
    cancelled.current = true;
    setActive(false);
  };
  // the blur effect has already undone itself when this runs, so the opener (inside the blurred region) can take focus
  useEffect(() => {
    if (active || !cancelled.current) return;
    cancelled.current = false;
    if (opener.current instanceof HTMLElement) opener.current.focus();
    onClose();
  }, [active, onClose]);

  const submit = async () => {
    if (busy) return;
    if (!note.trim()) { setErr("Write your explanation first."); box.current?.focus(); return; }
    if (contentWords(note) < MIN_WORDS) { setErr(TOO_SHORT); box.current?.focus(); return; }   // not an attempt: nothing is sent
    unitStore.set(noteKey, note);
    setBusy(true); setErr("");
    try {
      // the version on screen, so a version held back while an improved one waits is judged as the student sees it
      const out = await moduleApi.explainStep(unitId, stepId, note, rev);
      setOutcome(out); setActive(false); onChanged?.();
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) { setErr(e.message || TOO_SHORT); box.current?.focus(); }
      else { setActive(false); setErr(`Saved on this device, but the check did not work this time (${errText(e)}). Compare your explanation with the step yourself.`); }
    } finally { setBusy(false); }
  };

  // after the result the step is readable again: move focus to the result so it is announced and reached next
  useEffect(() => { if (!active && outcome) result.current?.focus(); }, [active, outcome]);

  const again = () => { setOutcome(null); setErr(""); setHints([]); setActive(true); };

  const askHint = async () => {
    if (hinting || hints.length >= 3) return;
    setHinting(true);
    try {
      const out = await moduleApi.explainHint(unitId, stepId, note, hints.length + 1, rev);
      setHints((h) => [...h, out.hint]);
    } catch (e) {
      setErr(`The hint did not load (${errText(e)}).`);
    } finally { setHinting(false); }
  };
  const correct = outcome?.verdict === "correct";

  return (
    <div className="lm-note xc-panel noread" ref={panel} data-active={active ? "1" : "0"}
      onKeyDown={(e) => { if (e.key === "Escape" && active) { e.stopPropagation(); cancel(); } }}>
      {active ? (
        <>
          <label className="small" htmlFor={`n-${unitId}-${stepId}`}>
            In your own words, without looking: what does this step say, and why is it true? <span className="mute">(The step is hidden until you submit or cancel.)</span>
          </label>
          <textarea id={`n-${unitId}-${stepId}`} ref={box} value={note} onChange={(e) => setNote(e.target.value)} disabled={busy}
            aria-describedby={err ? `e-${unitId}-${stepId}` : undefined} aria-invalid={err ? true : undefined} />
          <div className="row">
            <button type="button" className="pri" onClick={submit} disabled={busy} aria-busy={busy}>{busy ? "Checking…" : "Submit"}</button>
            <button type="button" onClick={cancel} disabled={busy}>Cancel</button>
            <span className="small mute">Press Escape to cancel. Your answer is saved on this device.</span>
          </div>
        </>
      ) : null}
      <div role="status" aria-live="polite" ref={result} tabIndex={-1} className="xc-out">
        {err ? <p id={`e-${unitId}-${stepId}`} className="small">{err}</p> : null}
        {outcome && !active ? (
          outcome.check_pending
            ? <div className="msg la-xc" data-verdict="pending"><p className="la-xc-v"><b>Saved.</b> {outcome.feedback}</p></div>
            : <ExplainResult key={outcome.check_id ?? "c"} check={outcome} />
        ) : null}
        {hints.length ? (
          <ol className="xc-hints small" aria-label="Hints">
            {hints.map((h, i) => <li key={i}><b>Hint {i + 1}:</b> {h}</li>)}
          </ol>
        ) : null}
      </div>
      {!active ? (
        <div className="row">
          {outcome && !outcome.check_pending && !correct && hints.length < 3 ? (
            <button type="button" onClick={askHint} disabled={hinting} aria-busy={hinting}>
              {hinting ? "Thinking…" : `Hint ${hints.length + 1} of 3`}
            </button>
          ) : null}
          <button type="button" onClick={again}>{outcome?.check_pending || err ? "Try again" : "Explain again"}</button>
          <button type="button" onClick={onClose}>Done</button>
        </div>
      ) : null}
    </div>
  );
}
