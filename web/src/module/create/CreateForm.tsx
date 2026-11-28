// The create flow of a module: what to learn, then "How do you want to learn?" (replaces the composer form of Home).
import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import type { SystemInfo } from "../../lib/api";
import { errText, mapi } from "../client";
import { navigate, paths } from "../router";
import { LearningPrefs } from "./LearningPrefs";
import "./create.css";
import type { LearningChoices, PrefsApi } from "./prefsApi";
import { InstallSuggest } from "../../install/InstallSuggest";

const LEVELS = [["", "Not sure"], ["beginner", "Beginner"], ["intermediate", "Intermediate"], ["advanced", "Advanced"]] as const;
const EXAMPLES = [
  "Eigenvalues and eigenvectors, from scratch",
  "Differentiation rules for my first-year calculus module",
  "Probability and hypothesis testing from my lecture slides",
];

/** The preferences sent to the server: the old three, plus the learning choices when the learner made some. */
export function buildPrefs(lang: string, level: string, deadline: string, learning: LearningChoices | null): Record<string, string> {
  const prefs: Record<string, string> = { code_language: lang };
  if (level) prefs.level = level;
  if (deadline) prefs.deadline = deadline;
  if (learning) for (const k of Object.keys(learning)) prefs[k] = String(learning[k]);
  return prefs;
}

/** The box's placeholder types out each example, then erases it; a still first example under reduced motion. */
function useTypedPlaceholder(examples: readonly string[], on: boolean): string {
  const [shown, setShown] = useState(examples[0] ?? "");
  useEffect(() => {
    const still = typeof window.matchMedia !== "function" || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!on || still || !examples.length) { setShown(examples[0] ?? ""); return; }
    let i = 0, n = 0, dir = 1, timer = 0;
    const tick = () => {
      const full = examples[i % examples.length];
      n += dir;
      setShown(full.slice(0, n));
      let wait = dir > 0 ? 38 + Math.random() * 40 : 16;
      if (dir > 0 && n >= full.length) { dir = -1; wait = 2200; }
      else if (dir < 0 && n <= 0) { dir = 1; i += 1; wait = 350; }
      timer = window.setTimeout(tick, wait);
    };
    timer = window.setTimeout(tick, 600);
    return () => window.clearTimeout(timer);
  }, [examples, on]);
  return shown;
}

interface Props {
  sys: SystemInfo | null;
  prefsApi?: PrefsApi;
  onCreated?: (id: string) => void;
  /** a subject scope sent with the request (MathBuzz sends "maths"), and the example requests to suggest */
  subject?: string;
  examples?: readonly string[];
}

export function CreateForm({ sys, prefsApi, onCreated = (id) => navigate(paths.dashboard(id)), subject, examples = EXAMPLES }: Props) {
  const [step, setStep] = useState<1 | 2>(1);
  const [text, setText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [level, setLevel] = useState("");
  // MathBuzz teaches maths, not programming: no code language is asked for or used
  const [lang] = useState("none");
  const [deadline, setDeadline] = useState("");
  const [learning, setLearning] = useState<LearningChoices | null>(null);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const pick = useRef<HTMLInputElement>(null);
  const [focused, setFocused] = useState(false);
  const typed = useTypedPlaceholder(examples, !text && !focused);

  const add = (list: FileList | File[] | null) => {
    if (!list) return;
    const max = (sys?.max_upload_mb ?? 200) * 1024 * 1024;
    const next = [...files];
    for (const f of Array.from(list)) {
      if (f.size > max) { setErr(`${f.name} is larger than ${sys?.max_upload_mb ?? 200} MB.`); continue; }
      if (!next.some((x) => x.name === f.name && x.size === f.size)) next.push(f);
    }
    setFiles(next);
  };
  const drop = (e: DragEvent) => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files); };
  const ready = () => {
    if (!text.trim() && !files.length) { setErr("Say what you want to learn, or attach your materials."); return false; }
    setErr("");
    return true;
  };
  const create = async (e?: FormEvent) => {
    e?.preventDefault();
    //the learning style comes first: step 1 only moves on
    if (step === 1) { next(); return; }
    if (!ready()) { setStep(1); return; }
    setBusy(true); setErr("");
    try {
      const { id } = await mapi.create(text.trim() || `Learn from: ${files.map((f) => f.name).join(", ")}`, files, { ...buildPrefs(lang, level, deadline, learning), ...(subject ? { subject } : {}) });
      onCreated(id);
    } catch (e2) {
      setErr(errText(e2, "Couldn't start the module."));
      setBusy(false);
    }
  };
  const next = () => { if (ready()) setStep(2); };
  const accept = sys?.accepts.join(",") ?? "";

  return (
    <form className={`la-composer${drag ? " drag" : ""}`} onSubmit={create} onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={drop}>
      {step === 1 ? (
        <div className="la-step" key="s1">
          <label htmlFor="la-q" className="la-q-label">What do you want to learn?</label>
          <div className="la-qbox">
            <textarea id="la-q" value={text} onChange={(e) => setText(e.target.value)} rows={3}
              placeholder={`e.g. ${typed}`} onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) next(); }} />
            {files.length > 0 && (
              <ul className="la-pills" aria-label="Attached files">
                {files.map((f, i) => (
                  <li key={f.name + i}><span>{f.name}</span><small>{Math.max(1, Math.round(f.size / 1024))} KB</small>
                    <button type="button" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>×</button></li>
                ))}
              </ul>
            )}
            <div className="la-qbar">
              <input ref={pick} type="file" multiple hidden accept={accept} onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
              <button type="button" className="la-attach" onClick={() => pick.current?.click()}
                title={sys?.accepts.length ? `Slides, notes, papers or a brief (${sys.accepts.join(" ").replace(/\./g, "")}). You can also drop files here.` : "Slides, notes, papers or a brief. You can also drop files here."}>
                <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M13 7.5l-5.2 5.2a3.2 3.2 0 0 1-4.5-4.5L8.6 2.9a2.1 2.1 0 0 1 3 3L6.3 11.2a1 1 0 0 1-1.5-1.5L9.6 5" /></svg>
                Attach files
              </button>
              <button type="submit" className="pri la-next-btn">Next: learning style
                <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M6 3.5L10.5 8 6 12.5" /></svg>
              </button>
            </div>
          </div>
          <div className="la-opts">
            <label>Level<select value={level} onChange={(e) => setLevel(e.target.value)}>{LEVELS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>

            <label>Deadline<input type="date" value={deadline} onChange={(e) => setDeadline(e.target.value)} /></label>
          </div>
          <InstallSuggest query={text} />
          {err && <p className="warn" role="alert">{err}</p>}
          {!text && !files.length && (
            <div className="la-examples"><span className="small mute">Try</span>
              {examples.map((x) => <button key={x} type="button" onClick={() => setText(x)}>{x}</button>)}
            </div>
          )}
        </div>
      ) : (
        <div className="la-step" key="s2">
          <LearningPrefs value={learning ?? {}} onChange={setLearning} api={prefsApi} />
          <div className="la-steps-nav">
            <button type="button" onClick={() => setStep(1)}>Back</button>
            <button type="submit" className="pri" disabled={busy}>{busy ? "Starting…" : "Create course"}</button>
          </div>
          {err && <p className="warn" role="alert">{err}</p>}
        </div>
      )}
    </form>
  );
}
