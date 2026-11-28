// A generated unit page, rendered in the Study Hub's lecture-page markup (site/subjects/…/lectures/_template.html):
// page-head (tags, h1, lead), one .sec per section (.wrap.two with .lesson steps + sticky .panel visual),
// steps with level pills, Listen / Ask, "How did this step go?", Explain it back; code, cheat sheet and a scored quiz.
import { Suspense, lazy, useContext, useEffect, useMemo, useRef, useState } from "react";
import { moduleApi, type AnswerResult } from "../lib/api";
import type { Section, Step, UnitDetail, UnitPage as Page } from "../lib/module";
import { dismissNeedsVoice, speakElements, stopSpeaking, useSpeech } from "../lib/speech";
import { InstallVoiceCard } from "../module/VoiceSettings";
import { Check, PriorContext, blocksText } from "./blocks";
import { ExplainPriorContext } from "./ExplainCheck";
import { ExplainCheckPanel } from "./ExplainCheckPanel";
import { useCurrentStep } from "./currentStep";
import { FigSize } from "./FigSize";
import { ReadAloudBar } from "../readaloud";
import { Md, mdHtml } from "./md";
import { MdTable, VisualView } from "./visuals";
import "./unit.css";
import { VideoButton } from "../video/VideoButton";
import { RefineChip } from "../refine/Improvements";
import { Feedback } from "../kit/Feedback";
import { SelectionChip } from "../tutor/SelectionAsk";
import { useSelectionAsk } from "./selection";
import { StepBlocks, StepFeedback, StepTrust } from "./StepExtras";
import { hasReadableText, requiredBlocks } from "./activity";

// The explainer-video panel (and the scene kit it draws with) loads only when a Video button is first pressed.
const VideoPanel = lazy(() => import("../video/VideoPanel"));

export interface AskContext { stepId?: string; title: string; text: string; conceptId?: string | null; selection?: import("./selection").SelectionAnchor }
export interface UnitPageProps {
  moduleId: string;                 // = space id (used for the tutor and question APIs)
  unit: UnitDetail;                 // unit.page may be null while generating
  onAsk: (ctx: AskContext) => void; // open the tutor dock with this step as context
  onChanged: () => void;            // something the dashboard/sidebar shows changed (rating, mastery, studied)
  /** Optional: open a concept (e.g. a prerequisite) on the concept map. Shown in the "Lost" tips when given. */
  onOpenConcept?: (conceptId: string) => void;
  /** Optional: the section the student is looking at changed (the route sends it with its next poll, so the section
   *  queue continues from there). */
  onViewing?: (sectionId: string) => void;
  /** Optional: reload the unit now (after "Write this now" / "Try again"). */
  onReload?: () => void;
}

/** A section still to write (or being written, or failed) has no content yet: it is shown as a compact card. */
export const sectionPending = (s: Section): boolean => {
  const st = s.status ?? "ready";
  if (st === "ready") return false;
  return !(s.steps?.length || s.questions?.length || s.table);   // a rewrite keeps its old content on screen
};
export type TocStatus = "planned" | "writing" | "ready" | "failed";
export const tocStatus = (s: Section): TocStatus =>
  s.status === "planned" || s.status === "generating" ? "planned" : s.status === "writing" ? "writing" : s.status === "failed" ? "failed" : "ready";

/** Entries for the right-hand "On this page" rail and the sidebar, with each section's status (dots). */
export function unitToc(page: Page | null): { id: string; label: string; status: TocStatus }[] {
  return (page?.sections ?? []).map((s) => ({ id: s.id, label: s.nav, status: tocStatus(s) }));
}

type Rating = "got" | "shaky" | "lost";
const LVL: Record<string, [string, string]> = { simple: ["s", "Simple"], building: ["m", "Building up"], harder: ["h", "Harder"] };
const TAG_CLASS: Record<string, string> = { source: "t1", lab: "t5", goal: "cwk", level: "t4" };
const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));
const shortTitle = (t: string) => t.replace(/^(step|tool|stage)\s+[\w.]+\s*[:.–-]\s*/i, "").trim() || t;

// ---------------------------------------------------------------- Install a voice (shown when a read-aloud found none)
function NeedsVoice() {
  const sp = useSpeech();
  if (!sp.needsVoice) return null;
  return (
    <div className="wrap noread la-needs-voice" role="status">
      <InstallVoiceCard prominent />
      <button type="button" className="small" onClick={dismissNeedsVoice}>Hide</button>
    </div>
  );
}

// ---------------------------------------------------------------- Listen buttons
function Listen({ owner, label, targets, small = false, title, ready = true }: { owner: string; label: string; targets: () => HTMLElement[]; small?: boolean; title?: string; ready?: boolean }) {
  const sp = useSpeech();
  const on = sp.speaking && sp.owner === owner;
  const click = () => { if (on) stopSpeaking(); else if (ready) speakElements(targets(), owner, title ?? label); };
  const wait = ready ? undefined : "Nothing to read yet. It becomes available once this part is written.";
  if (small) return <button type="button" className="slisten noread" aria-pressed={on} aria-label={on ? "Stop reading" : `Listen to ${title ?? "this step"}`} disabled={!ready && !on} title={wait} onClick={click}>{on ? "Stop" : "Listen"}</button>;
  return <button type="button" className={`listen noread${on ? " on" : ""}`} aria-pressed={on} disabled={!ready && !on} title={wait} onClick={click}>{on ? "Stop" : label}</button>;
}

// ---------------------------------------------------------------- one step
function StepView({ unitId, sectionId, sectionRev, step, prevStep, hasPanel, rating, onRate, onAsk, onChanged, onOpenConcept, sectionRef }: {
  unitId: string; sectionId: string; sectionRev?: number; step: Step; prevStep: Step | null; hasPanel: boolean; rating: Rating | undefined;
  onRate: (r: Rating) => Promise<string>; onAsk: (ctx: AskContext) => void; onChanged: () => void; onOpenConcept?: (id: string) => void;
  sectionRef: React.RefObject<HTMLElement | null>;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [lvlCls, lvlLabel] = LVL[step.level] ?? LVL.simple;
  const t = shortTitle(step.title);
  const [open, setOpen] = useState(false);
  const [rateErr, setRateErr] = useState("");
  const [video, setVideo] = useState(false);
  // what the learner has really done here: the step was in view for a few seconds, and its activities were tried
  const prior = useContext(PriorContext);
  const need = useMemo(() => requiredBlocks(step.blocks), [step.blocks]);
  const triedBefore = (i: number) => { const b = step.blocks[i]; return b.type === "check" ? !!(b.question && prior.answers[b.question.id]) : b.type === "exercise" ? !!(b.exercise && prior.exercises[b.exercise.id]) : false; };
  const [tried, setTried] = useState<Set<number>>(() => new Set());
  const markTried = (i: number) => setTried((o) => (o.has(i) ? o : new Set(o).add(i)));
  const left = need.filter((i) => !tried.has(i) && !triedBefore(i)).length;
  const [seen, setSeen] = useState(!!rating);
  useEffect(() => {
    if (seen) return;
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") { setSeen(true); return; }
    let t = 0;
    const io = new IntersectionObserver(([en]) => {
      window.clearTimeout(t);
      if (en?.isIntersecting) t = window.setTimeout(() => { setSeen(true); io.disconnect(); }, 3000);
    }, { rootMargin: "-25% 0px -25% 0px" });
    io.observe(el);
    return () => { window.clearTimeout(t); io.disconnect(); };
  }, [seen]);
  const readable = hasReadableText(step.blocks);
  // a step that asks the learner to play or show their work is practised, not explained back
  const practiceStep = step.blocks.some((b) => b.type === "experience" && (b.experience?.kind === "play-back" || b.experience?.kind === "show-work"));
  const hasEq = step.blocks.some((b) => b.type === "equation"), hasWork = step.blocks.some((b) => b.type === "worked");
  const ask = () => onAsk({ stepId: step.id, title: step.title, text: blocksText(step.blocks), conceptId: step.concept_id });
  const fromHere = () => {
    const sec = sectionRef.current;
    const all = sec ? [...sec.querySelectorAll<HTMLElement>(".step")] : [];
    const i = ref.current ? all.indexOf(ref.current) : -1;
    return i >= 0 ? all.slice(i) : ref.current ? [ref.current] : [];
  };
  return (
    <div className="step" id={`step-${step.id}`} data-t={t} ref={ref}>
      <div className="step-bar">
        <span className={`lvl ${lvlCls}`}>{lvlLabel}</span>
        <span className="step-acts noread">
          <Listen owner={`step:${step.id}`} label="Listen" small title={t} targets={fromHere} ready={readable} />
          <button type="button" className="slisten sask noread" onClick={ask} aria-label={`Ask the tutor about ${t}`}>Ask</button>
          <VideoButton unitId={unitId} sectionId={sectionId} stepId={step.id} open={video} onToggle={() => setVideo((v) => !v)} what={t} />
        </span>
      </div>
      <Md as="h3" inline text={step.title} />
      {video ? <div className="vid-step noread"><Suspense fallback={<p className="small mute">Loading the video player…</p>}>
        <VideoPanel unitId={unitId} sectionId={sectionId} stepId={step.id} title={t} onClose={() => setVideo(false)} />
        <Feedback target={{ kind: "video", id: step.id, unitId }} label="this video" />
      </Suspense></div> : null}
      <StepBlocks blocks={step.blocks} unitId={unitId} conceptId={step.concept_id} onChanged={onChanged} onDone={markTried} />
      <StepTrust step={step} />
      <StepFeedback step={step} unitId={unitId} />
      <div className="lm-rate noread" role="group" aria-label="How did this step go?">
        <span className="small mute">How did this step go?</span>
        {(["got", "shaky", "lost"] as Rating[]).map((r) => (
          <button key={r} type="button" data-r={r} aria-pressed={rating === r} disabled={!seen || (r === "got" && left > 0)} onClick={async () => setRateErr(await onRate(r))}>{r === "got" ? "Got it" : r === "shaky" ? "Shaky" : "Lost"}</button>
        ))}
        {practiceStep ? null : <button type="button" className="lm-exp" aria-expanded={open} onClick={() => { if (!open) stopSpeaking(); setOpen((o) => !o); }}>Explain it back</button>}
      </div>
      {!seen ? <p className="small mute noread">Take a moment with this step, then say how it went.</p>
        : left > 0 && rating !== "got" ? <p className="small mute noread">Try the {left === 1 ? "activity" : `${left} activities`} above to unlock “Got it”. “Shaky” and “Lost” are always honest answers.</p> : null}
      {rateErr ? <p className="small noread" role="alert">{rateErr}</p> : null}
      {rating && rating !== "got" ? (
        <div className="lm-tip note noread">
          <b>Try a different way</b>
          <ul>
            <li>Press <b>Listen</b> and look at the equation while you hear it.</li>
            {hasWork ? <li>Cover the worked example, redo it on paper, then compare line by line.</li> : hasEq ? <li>Say the equation out loud in words, one symbol at a time, before reading on.</li> : null}
            {hasPanel ? <li>In the figure, change one thing and predict the result first.</li> : null}
            <li><button type="button" className="linkish" onClick={ask}>Ask the tutor</button> about this step, and say which part lost you.</li>
            {rating === "lost" && prevStep ? <li>Go back to <a href={`#step-${prevStep.id}`}>{shortTitle(prevStep.title)}</a> and rate it again. If that one was shaky too, start from the first step of this section.</li> : null}
            {rating === "lost" && step.concept_id && onOpenConcept ? <li><button type="button" className="linkish" onClick={() => onOpenConcept(step.concept_id!)}>Go to its prerequisite</button> on the concept map and revisit it first.</li> : null}
            <li>Write an <b>Explain it back</b> note. Struggling to write it shows exactly which part is missing.</li>
          </ul>
        </div>
      ) : null}
      {open ? <ExplainCheckPanel unitId={unitId} stepId={step.id} rev={sectionRev} regionRef={ref} onClose={() => setOpen(false)} onChanged={onChanged} /> : null}
    </div>
  );
}

// ---------------------------------------------------------------- sections
function SecHead({ s, video }: { s: Section; video?: React.ReactNode }) {
  const src = s.source;
  const secTarget = () => { const el = document.getElementById(s.id); return el ? [el] : []; };
  return (
    <div className="sec-head">
      <Md as="h2" inline text={s.heading} />
      {src?.label ? (src.document_id
        ? <a className="tag t1" href={`/api/documents/${encodeURIComponent(src.document_id)}/file${src.page ? `#page=${src.page}` : ""}`} target="_blank" rel="noopener noreferrer" title="Open the source">{src.label}</a>
        : <span className="tag t1">{src.label}</span>) : null}
      <Listen owner={`sec:${s.id}`} label="Listen to this section" targets={secTarget} title={s.nav} ready={s.status === undefined || s.status === "ready" ? !!(s.lead?.trim() || (s.steps ?? []).some((x) => hasReadableText(x.blocks))) : false} />
      <ReadAloudBar owner={`sec:${s.id}`} title={s.nav} target={secTarget} />
      {video}
      <RefineChip s={s} />
    </div>
  );
}

/** Elapsed seconds since ``since`` (epoch seconds), ticking once a second while shown. */
function useElapsed(since: number | null | undefined): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!since) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [since]);
  return since ? Math.max(0, Math.round(now / 1000 - since)) : 0;
}

/** A section without content yet: "Planned — #4 in the queue · Write this now", "Writing now…" (with progress) or
 *  "Couldn't write this section · Try again". The rest of the page already works around it. */
function PendingSection({ unitId, s, onChanged, onReload }: { unitId: string; s: Section; onChanged: () => void; onReload?: () => void }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const st = tocStatus(s);
  const secs = useElapsed(st === "writing" ? s.started_at : null);
  const pos = s.queue_position ?? null;
  const ask = async () => {
    setBusy(true); setMsg("");
    try {
      const r = await moduleApi.writeNow(unitId, s.id);
      setMsg(r.status === "writing" ? "It is being written now." : r.queue_position && r.queue_position > 1 ? `Moved up: #${r.queue_position} in the queue.` : "It is next.");
      onReload?.(); onChanged();
    } catch (e) { setMsg(`Could not ask for it: ${errText(e)}`); }
    finally { setBusy(false); }
  };
  const steps = s.planned_steps ?? [];
  return (
    <section className="sec la-pending" id={s.id} data-title={s.nav} data-status={st} aria-busy={st === "writing"}>
      <div className="wrap">
        <div className="sec-head"><Md as="h2" inline text={s.heading || s.nav} /></div>
        <div className={`la-sec-card ${st}`} role="status" aria-live="polite">
          {st === "writing" ? (
            <>
              <p className="la-sec-line"><span className="la-spin" aria-hidden="true" /> <b>Writing now…</b> <span className="mute">{secs ? `${secs} s` : ""}</span></p>
              <div className="bar la-gen la-sec-bar" role="progressbar" aria-label="Writing this section" aria-valuetext={secs ? `${secs} seconds so far` : "started"}><i style={{ width: `${Math.min(92, 12 + secs * 1.5)}%` }} /></div>
              <p className="small mute la-sec-note">Appears here when ready.</p>
            </>
          ) : st === "failed" ? (
            <>
              <p className="la-sec-line"><b>Couldn't write this section</b>{s.error ? <span className="mute"> · {s.error}</span> : null}</p>
              <button type="button" onClick={ask} disabled={busy} aria-busy={busy}>{busy ? "Asking…" : "Try again"}</button>
            </>
          ) : (
            <>
              <p className="la-sec-line"><b>Planned</b>{pos ? <span className="mute"> — #{pos} in the queue</span> : null}
                {" · "}<button type="button" className="linkish" onClick={ask} disabled={busy} aria-busy={busy}>{busy ? "Asking…" : "Write this now"}</button></p>
              {s.lead ? <Md as="p" inline className="small mute la-sec-note" text={s.lead} /> : null}
              {steps.length ? <ol className="la-sec-steps">{steps.map((t, i) => <li key={i}><Md inline text={t} /></li>)}</ol> : null}
            </>
          )}
          {msg ? <p className="small la-sec-note" role="alert">{msg}</p> : null}
        </div>
      </div>
    </section>
  );
}

/** A written section that is being rewritten keeps its content, with a note on top. */
function RewriteNote({ s }: { s: Section }) {
  const st = tocStatus(s);
  if (st !== "planned" && st !== "writing") return null;
  return (
    <div className="wrap noread"><p className="small la-rewrite" role="status">
      {st === "writing" ? <><span className="la-spin" aria-hidden="true" /> A new version of this section is being written. </> : <>A new version of this section is queued{s.queue_position ? ` (#${s.queue_position})` : ""}. </>}
      You can keep using this one until it is replaced.
    </p></div>
  );
}

function QuizSection({ s, onChanged }: { s: Section; onChanged: () => void }) {
  const qs = s.questions ?? [];
  const [score, setScore] = useState({ n: 0, right: 0 });
  const counted = useRef(new Set<string>());
  const onResult = (qid: string, r: AnswerResult) => {
    if (!counted.current.has(qid) && !r.uncertain) { // an uncertain grade counts once the student has graded it
      counted.current.add(qid);
      setScore((o) => ({ n: o.n + 1, right: o.right + (r.level === "correct" ? 1 : 0) }));
    }
    onChanged();
  };
  return (
    <section className="sec" id={s.id} data-title={s.nav}>
      <RewriteNote s={s} />
      <div className="wrap">
        <SecHead s={s} />
        <p className="readable">{s.lead ? <><span dangerouslySetInnerHTML={{ __html: mdHtml(s.lead, true) }} />{" "}</> : null}
          <span className="quiz-score" aria-live="polite" aria-label={`Score ${score.right} out of ${qs.length}`}>{score.right} / {qs.length}</span>{" "}
          <span className="small mute">first answers only</span></p>
        <div className="quiz" id={`quiz-${s.id}`}>
          {qs.map((q, i) => <Check key={q.id} q={q} number={i + 1} onResult={(r) => onResult(q.id, r)} />)}
        </div>
      </div>
    </section>
  );
}

function SectionView({ unitId, s, ratings, rate, onAsk, onChanged, onOpenConcept, allSteps, onReload }: {
  unitId: string; s: Section; ratings: Record<string, Rating>; rate: (stepId: string, r: Rating) => Promise<string>;
  onAsk: (ctx: AskContext) => void; onChanged: () => void; onOpenConcept?: (id: string) => void; allSteps: Step[]; onReload?: () => void;
}) {
  const ref = useRef<HTMLElement>(null);
  const [video, setVideo] = useState(false);
  if (sectionPending(s)) return <PendingSection unitId={unitId} s={s} onChanged={onChanged} onReload={onReload} />;
  if (s.kind === "quiz") return <QuizSection s={s} onChanged={onChanged} />;
  const steps = (s.steps ?? []).map((st) => {
    const k = allSteps.indexOf(st);
    return <StepView key={st.id} unitId={unitId} sectionId={s.id} sectionRev={(s as Section & { revision?: { rev: number } }).revision?.rev ?? -1} step={st} prevStep={k > 0 ? allSteps[k - 1] : null} hasPanel={!!s.panel}
      rating={ratings[st.id]} onRate={(r) => rate(st.id, r)} onAsk={onAsk} onChanged={onChanged} onOpenConcept={onOpenConcept} sectionRef={ref} />;
  });
  const vbtn = <VideoButton unitId={unitId} sectionId={s.id} open={video} onToggle={() => setVideo((v) => !v)} what={s.nav || s.heading} />;
  // the section's video panel spans the full content width, above the two columns (as in the Study Hub)
  const vpanel = video ? (
    <div className="wrap vid-wrap noread"><Suspense fallback={<p className="small mute">Loading the video player…</p>}>
      <VideoPanel unitId={unitId} sectionId={s.id} title={s.nav || s.heading} onClose={() => setVideo(false)} />
    </Suspense></div>
  ) : null;
  if (s.kind === "cheatsheet") {
    return (
      <section className="sec" id={s.id} data-title={s.nav} ref={ref}>
        <RewriteNote s={s} />
        {vpanel}
        <div className="wrap">
          <SecHead s={s} video={vbtn} />
          {s.lead ? <Md as="p" inline className="lead" text={s.lead} /> : null}
          <div className="readable">{s.table ? <MdTable columns={s.table.columns} rows={s.table.rows} /> : null}</div>
          {steps}
        </div>
      </section>
    );
  }
  const body = (
    <>
      <SecHead s={s} video={vbtn} />
      {s.lead ? <Md as="p" inline className="lead" text={s.lead} /> : null}
      {steps}
      <Feedback target={{ kind: "section", id: s.id, unitId }} label="this section" />
    </>
  );
  return (
    <section className="sec" id={s.id} data-title={s.nav} ref={ref}>
      <RewriteNote s={s} />
      {vpanel}
      {s.panel ? (
        <div className="wrap two">
          <div className="lesson"><FigSize title={s.panel.title} inline />{body}</div>
          <div className="panel stick noread"><FigSize /><VisualView v={s.panel} place="panel" /><Feedback target={{ kind: "visual", id: `${s.id}-panel`, unitId }} label="this figure" /></div>
        </div>
      ) : <div className="wrap">{body}</div>}
    </section>
  );
}

// ---------------------------------------------------------------- the page
const introTarget = () => { const el = document.getElementById("intro"); return el ? [el] : []; };

function PageHead({ unit, page, children }: { unit: UnitDetail; page: Page; children?: React.ReactNode }) {
  return (
    <div className="page-head" id="intro">
      <div className="wrap">
        {page.tags.length ? <div className="row" style={{ marginTop: 0 }}>{page.tags.map((t, i) => <span key={i} className={`tag ${TAG_CLASS[t.kind] ?? "t2"}`}>{t.text}</span>)}</div> : null}
        <Md as="h1" inline text={page.title || unit.title} />
        <Md as="p" inline className="lead" text={page.lead} />
        <Listen owner="intro" label="Listen to the introduction" targets={introTarget} title="Introduction" />
        <ReadAloudBar owner="intro" title="Introduction" target={introTarget} />
        
        {children}
      </div>
    </div>
  );
}

function NotReady({ unit, onChanged }: { unit: UnitDetail; onChanged: () => void }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const failed = unit.status === "failed";
  const regen = async () => {
    setBusy(true); setMsg("");
    try { await moduleApi.regenerate(unit.id, ""); setMsg("Started again. This page fills in as each section is written."); onChanged(); }
    catch (e) { setMsg(`Could not start: ${errText(e)}`); }
    finally { setBusy(false); }
  };
  const pct = Math.round(Math.max(0, Math.min(1, unit.progress || 0)) * 100);
  return (
    <main id="main" className="la-unit">
      <div className="page-head"><div className="wrap">
        <h1>{unit.title}</h1>
        {unit.summary ? <Md as="p" inline className="lead" text={unit.summary} /> : null}
        {failed ? (
          <div className="warn" role="alert">
            <p style={{ margin: "0 0 8px" }}>This unit could not be generated{unit.error ? `: ${unit.error}` : "."}</p>
            <button type="button" onClick={regen} disabled={busy} aria-busy={busy}>{busy ? "Asking…" : "Try again"}</button>
            {msg ? <p className="small" style={{ margin: "8px 0 0" }}>{msg}</p> : null}
          </div>
        ) : (
          <div className="sec-gen" role="status">
            <p className="small"><span className="la-spin" aria-hidden="true" /> {unit.status === "planned" ? "Planning this unit's sections; opening it moved it to the front of the queue." : "This unit is being written."} {pct ? `${pct}% done.` : ""}</p>
            <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label="Generation progress"><i style={{ width: `${Math.max(3, pct)}%` }} /></div>
          </div>
        )}
      </div></div>
    </main>
  );
}

/** Reports the section in view (the scroll spy's band: 30 % from the top to 40 % from the bottom). */
function useViewing(ids: string[], onViewing?: (id: string) => void) {
  const key = ids.join("|");
  const cb = useRef(onViewing);
  cb.current = onViewing;
  useEffect(() => {
    if (!cb.current || !key || typeof IntersectionObserver === "undefined") return;
    const els = key.split("|").map((id) => document.getElementById(id)).filter((x): x is HTMLElement => !!x);
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) cb.current?.(e.target.id); }), { rootMargin: "-30% 0px -60% 0px" });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [key]);
}

/** One line under the page head while the unit is still being written: "3 of 6 sections written". */
function BuildNote({ unit, page }: { unit: UnitDetail; page: Page }) {
  const total = page.sections.length;
  const ready = page.sections.filter((s) => tocStatus(s) === "ready").length;
  if (unit.status === "planned") {
    return <div className="noread"><p className="small la-rewrite" role="status"><span className="la-spin" aria-hidden="true" /> A new version is being planned. You're seeing the previous one until it's rewritten.</p></div>;
  }
  if (ready >= total || unit.status === "ready") return null;   // a rewrite of one section has its own note
  const writing = page.sections.find((s) => tocStatus(s) === "writing");
  return (
    <div className="noread la-unit-build" role="status" aria-live="polite">
      <div className="bar la-gen" title={`${ready} of ${total} sections written`}><i style={{ width: `${Math.max(3, Math.round((ready / Math.max(1, total)) * 100))}%` }} /></div>
      <p className="small mute">{ready} of {total} sections written{writing ? <> · writing “{writing.nav}”</> : null}. Each section appears in place as soon as it is ready; you can start on the first ones now.</p>
    </div>
  );
}

/** Why a unit cannot be marked studied yet, empty when its steps were really worked through (the server checks the same). */
export function studyGate(page: Page | null, ratings: Record<string, string>): string {
  if (!page) return "This unit is not written yet.";
  if (page.sections.some((s) => tocStatus(s) !== "ready")) return "Some sections are still being written.";
  const ids = page.sections.filter((s) => s.kind !== "cheatsheet" && s.kind !== "quiz").flatMap((s) => (s.steps ?? []).map((x) => x.id));
  if (!ids.length) return "There is nothing to study here yet.";
  const done = ids.filter((id) => ratings[id]).length;
  return done * 100 >= ids.length * 80 ? "" : `Say how each step went first: ${done} of ${ids.length} so far, 80% are needed.`;
}

export function UnitPage({ unit, onAsk, onChanged, onOpenConcept, onViewing, onReload }: UnitPageProps) {
  const prior = useMemo(() => ({ answers: unit.answers ?? {}, exercises: unit.exercise_attempts ?? {} }),
    [unit.answers, unit.exercise_attempts]);
  const page = unit.page;
  const [ratings, setRatings] = useState<Record<string, Rating>>(() => ({ ...(unit.step_ratings ?? {}) }));
  const [studied, setStudied] = useState(unit.studied);
  const [studyErr, setStudyErr] = useState("");
  useEffect(() => { setRatings({ ...(unit.step_ratings ?? {}) }); setStudied(unit.studied); }, [unit.id, unit.step_ratings, unit.studied]);
  useEffect(() => () => stopSpeaking(), [unit.id]);
  const allSteps = useMemo(() => (page?.sections ?? []).flatMap((s) => s.steps ?? []), [page]);
  useViewing((page?.sections ?? []).map((s) => s.id), onViewing);
  const pageRef = useRef<HTMLElement>(null);
  const { selection, clear, holdFocus } = useSelectionAsk(pageRef, unit.id);
  useCurrentStep(pageRef);
  if (!page) return <NotReady unit={unit} onChanged={onChanged} />;

  const rate = async (stepId: string, r: Rating): Promise<string> => {
    const old = ratings[stepId];
    setRatings((o) => ({ ...o, [stepId]: r }));
    try { await moduleApi.rateStep(unit.id, stepId, r); onChanged(); return ""; }
    catch (e) { setRatings((o) => { const n = { ...o }; if (old) n[stepId] = old; else delete n[stepId]; return n; }); return `Your rating was not saved: ${errText(e)}`; }
  };
  const gate = studyGate(page, ratings);
  const toggleStudied = async () => {
    const v = !studied;
    setStudied(v); setStudyErr("");
    try { await moduleApi.studied(unit.id, v); onChanged(); }
    catch (e) { setStudied(!v); setStudyErr(`Not saved: ${errText(e)}`); }
  };
  return (
    <PriorContext.Provider value={prior}>
    <ExplainPriorContext.Provider value={unit.explain_checks ?? {}}>
    <main id="main" className="la-unit" ref={pageRef}>
      <PageHead unit={unit} page={page}><BuildNote unit={unit} page={page} /></PageHead>
      <NeedsVoice />
      {page.sections.map((s) => (
        <SectionView key={s.id} unitId={unit.id} s={s} ratings={ratings} rate={rate} onAsk={onAsk} onChanged={onChanged} onOpenConcept={onOpenConcept} allSteps={allSteps} onReload={onReload} />
      ))}
      {page.sections.some((s) => s.kind !== "cheatsheet" && s.kind !== "quiz" && tocStatus(s) === "ready" && s.steps?.length) ? <div className="hub-done la-done">
        <div className="row">
          <button type="button" className={studied ? "" : "pri"} aria-pressed={studied} disabled={!studied && !!gate} title={!studied && gate ? gate : undefined} onClick={toggleStudied}>{studied ? "Studied ✓ (click to undo)" : "Mark this unit as studied"}</button>
          <span className="small mute">{!studied && gate ? gate : "Counts towards your progress on the module dashboard."}</span>
          {studyErr ? <span className="small" role="alert">{studyErr}</span> : null}
        </div>
      </div> : null}
      <SelectionChip selection={selection} onAsk={onAsk} onClear={clear} holdFocus={holdFocus} />
    </main>
    </ExplainPriorContext.Provider>
    </PriorContext.Provider>
  );
}
