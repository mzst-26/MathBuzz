// Background improvement on the unit page (docs/MODULE_SYSTEM.md §9).
// * useImprovements (UnitRoute): polls which sections were improved; reloads the unit when one was; but a section the
//   student is reading right now is NOT swapped under them: the version on screen stays, and the section head says
//   "A clearer version of this section is ready · Show it". (The backend applied the change already; only the visual
//   swap is deferred.)
// * RefineChip (in each section head): "Improved · what changed", Compare (side by side), Go back to the earlier version.
//   After going back, the section is the student's: it is not improved again until they press "Let it be improved again".
// * The revisions poll says which section is on screen (`viewing`): the improver leaves that one alone meanwhile.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { Section, UnitDetail } from "../lib/module";
import { Md, Tex } from "../unit/md";
import { refineApi, type RefineApi, type RefinedSection, type Revision, type SectionRevisions } from "./api";
import { currentOf, earlierOf, panelLine, sectionPieces, type StepPieces } from "./text";
import "./refine.css";

export interface RefineCtx {
  unitId: string;
  /** Sections whose newer, improved version is waiting because the student was reading them. */
  waiting: Record<string, RefinedSection>;
  show: (sectionId: string) => void;
  reload: () => unknown;
  api: RefineApi;
}
export const RefineContext = createContext<RefineCtx | null>(null);

/** True when the section is on screen now (the student may be reading it). */
export function inView(id: string): boolean {
  if (typeof document === "undefined") return false;
  const el = document.getElementById(id);
  if (!el) return false;
  const r = el.getBoundingClientRect();
  return r.height > 0 && r.bottom > 0 && r.top < (window.innerHeight || 0);
}

export interface ImprovementOpts {
  api?: RefineApi; pollMs?: number; isViewing?: (sectionId: string) => boolean;
  /** The section the student is reading (sent with the poll); default: the first section on screen. */
  viewingId?: () => string | null;
}

export function useImprovements(unit: UnitDetail | null, reload: () => unknown, opts: ImprovementOpts = {}) {
  const api = opts.api ?? refineApi;
  const pollMs = opts.pollMs ?? 20000;
  const viewing = opts.isViewing ?? inView;
  const where = useRef({ viewing, viewingId: opts.viewingId });
  where.current = { viewing, viewingId: opts.viewingId };
  const shown = useRef<{ unitId: string; secs: Record<string, RefinedSection> }>({ unitId: "", secs: {} });
  const [tick, setTick] = useState(0);

  const { view, waiting } = useMemo(() => {
    const waiting: Record<string, RefinedSection> = {};
    if (!unit?.page) return { view: unit, waiting };
    if (shown.current.unitId !== unit.id) shown.current = { unitId: unit.id, secs: {} };
    const incoming = unit.page.sections as RefinedSection[];
    const sections = incoming.map((s) => {
      const prev = shown.current.secs[s.id];
      const newer = !!prev && s.revision?.by === "refine" && s.revision.rev !== prev.revision?.rev
        && (prev.status ?? "ready") === "ready" && (s.status ?? "ready") === "ready";
      if (newer && viewing(s.id)) { waiting[s.id] = s; return prev; }
      shown.current.secs[s.id] = s;
      return s;
    });
    const same = sections.every((s, i) => s === incoming[i]);
    return { view: same ? unit : { ...unit, page: { ...unit.page, sections: sections as Section[] } }, waiting };
    // tick: "Show it" releases a held section
  }, [unit, tick]);

  // which sections have a newer version than the page we have? (cheap: read from the stored page)
  const unitRef = useRef(unit);
  unitRef.current = unit;
  const ready = unit?.status === "ready";
  const uid = unit?.id;
  useEffect(() => {
    if (!ready || !uid || pollMs <= 0) return;
    let alive = true;
    const t = setInterval(async () => {
      try {
        const secs = unitRef.current?.page?.sections ?? [];
        const w = where.current;
        const here = w.viewingId ? w.viewingId() : (secs.find((s) => w.viewing(s.id))?.id ?? null);
        const r = await api.unitRevisions(uid, here);
        const cur = (unitRef.current?.page?.sections ?? []) as RefinedSection[];
        const behind = Object.entries(r.sections).some(([sid, m]) => cur.find((s) => s.id === sid)?.revision?.rev !== m.rev);
        if (alive && behind) reload();
      } catch { /* offline for a moment: try again next time */ }
    }, pollMs);
    return () => { alive = false; clearInterval(t); };
  }, [ready, uid, api, pollMs, reload]);

  const show = useCallback((sid: string) => {
    const s = (unitRef.current?.page?.sections ?? []).find((x) => x.id === sid) as RefinedSection | undefined;
    if (s) shown.current.secs[sid] = s;
    setTick((n) => n + 1);
  }, []);
  const ctx = useMemo<RefineCtx | null>(() => (uid ? { unitId: uid, waiting, show, reload, api } : null),
    [uid, waiting, show, reload, api]);
  return { unit: view, ctx };
}

// ---------------------------------------------------------------- the chip in a section head
const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function RefineChip({ s }: { s: Section }) {
  const ctx = useContext(RefineContext);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [allowed, setAllowed] = useState(false);
  if (!ctx) return null;
  const waiting = ctx.waiting[s.id];
  const meta = (s as RefinedSection).revision;
  if (!waiting && !meta) return null;
  const goBack = async () => {
    setBusy(true); setMsg("");
    try {
      const r = await ctx.api.revisions(ctx.unitId, s.id);
      const before = earlierOf(r.revisions);
      if (!before) { setMsg("There is no earlier version."); return; }
      await ctx.api.restore(ctx.unitId, s.id, before.rev);
      await ctx.reload();
    } catch (e) { setMsg(`Couldn't go back: ${errText(e)}`); }
    finally { setBusy(false); }
  };
  const allow = async () => {
    setBusy(true); setMsg("");
    try { await ctx.api.allowImprove(ctx.unitId, s.id); setAllowed(true); setMsg("It may be improved again in the background."); }
    catch (e) { setMsg(`Not saved: ${errText(e)}`); }
    finally { setBusy(false); }
  };
  return (
    <div className="rf noread">
      {waiting ? (
        <p className="rf-ready" role="status">
          <span className="rf-dot" aria-hidden="true" />A clearer version of this section is ready
          <span aria-hidden="true"> · </span>
          <button type="button" className="rf-link" onClick={() => ctx.show(s.id)}>Show it</button>
        </p>
      ) : null}
      {meta ? (
        <p className="rf-chip" data-by={meta.by}>
          <span className="rf-tag">{meta.by === "refine" ? "Improved" : "Earlier version"}<span aria-hidden="true"> · </span>{meta.label}</span>
          {meta.summary ? <span className="rf-sum">{meta.summary}</span> : null}
          <span className="rf-acts">
            <button type="button" className="rf-link" onClick={() => setOpen(true)} aria-haspopup="dialog">Compare</button>
            {meta.by === "refine" ? <button type="button" className="rf-link" onClick={goBack} disabled={busy} aria-busy={busy}>
              {busy ? "Going back…" : "Go back to the earlier version"}</button> : null}
            {meta.by === "student" && !allowed ? <button type="button" className="rf-link" onClick={allow} disabled={busy}
              title="You chose this version, so it is not improved in the background until you allow it">
              Let it be improved again</button> : null}
          </span>
        </p>
      ) : null}
      {msg ? <p className="small" role="alert">{msg}</p> : null}
      {open ? <Compare unitId={ctx.unitId} section={s} api={ctx.api} onClose={() => setOpen(false)}
        onRestored={async () => { setOpen(false); await ctx.reload(); }} /> : null}
    </div>
  );
}

// ---------------------------------------------------------------- compare, side by side
const PIECE_LABEL: Record<string, string> = { figure: "Figure", check: "Check", exercise: "Exercise" };

function Column({ title, sec, pieces, note, side, loading }: {
  title: string; sec: RefinedSection | null; pieces: StepPieces[]; note?: string; side: "old" | "new"; loading?: boolean;
}) {
  return (
    <div className="rf-col" data-side={side}>
      <h4>{title}</h4>
      {note ? <p className="rf-note"><b>What changed:</b> {note}</p> : null}
      {sec ? <>
        <Md as="p" inline className="rf-lead" text={sec.lead} />
        {panelLine(sec) ? <p className="rf-fig"><b>Figure beside the steps:</b> {panelLine(sec)}</p> : null}
        {pieces.map((st) => (
          <div key={st.id} className={`rf-step${st.changed ? " changed" : ""}`}>
            <Md as="b" inline className="rf-st" text={st.title} />
            {st.added ? <span className="rf-badge">new step</span> : st.changed ? <span className="rf-badge">changed</span> : null}
            {st.pieces.map((p, i) => (
              <div key={i} className={`rf-piece${p.fresh ? " fresh" : ""}`} title={p.fresh ? (side === "new" ? "New in this version" : "Not in the newer version") : undefined}>
                {p.kind === "md" ? <Md text={p.text} />
                  : p.kind === "equation" ? <div className="rf-eq"><Tex tex={p.text} /></div>
                  : p.kind === "code" ? <pre className="rf-code">{p.text}</pre>
                  : <p className={`rf-${p.kind}`}><b>{PIECE_LABEL[p.kind]}:</b> <Md inline text={p.text} /></p>}
              </div>
            ))}
          </div>
        ))}
      </> : <p className="mute">{loading ? "Loading…" : "There is no earlier version."}</p>}
    </div>
  );
}

export function Compare({ unitId, section, api, onClose, onRestored }: {
  unitId: string; section: Section; api: RefineApi; onClose: () => void; onRestored: () => unknown;
}) {
  const [data, setData] = useState<SectionRevisions | null>(null);
  const [err, setErr] = useState("");
  const [pick, setPick] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let alive = true;
    api.revisions(unitId, section.id).then((r) => { if (alive) { setData(r); setPick(earlierOf(r.revisions)?.rev ?? null); } })
      .catch((e) => alive && setErr(errText(e)));
    return () => { alive = false; };
  }, [api, unitId, section.id]);
  useEffect(() => {
    box.current?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [onClose]);
  const revs = data?.revisions ?? [];
  const now: Revision | null = currentOf(revs);
  const before = revs.find((r) => r.rev === pick) ?? null;
  const nowSec = (now?.section ?? (section as RefinedSection));
  const restore = async () => {
    if (!before) return;
    setBusy(true); setErr("");
    try { await api.restore(unitId, section.id, before.rev); await onRestored(); }
    catch (e) { setErr(`Couldn't go back: ${errText(e)}`); setBusy(false); }
  };
  const label = (r: Revision) => `Version ${r.rev}${r.rev === 0 ? " (first version)" : ` · ${r.label}`}`;
  return (
    <div className="rf-overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="rf-dialog" role="dialog" aria-modal="true" aria-labelledby={`rf-h-${section.id}`} tabIndex={-1} ref={box}>
        <div className="rf-dhead">
          <h3 id={`rf-h-${section.id}`}>Compare versions: <Md inline text={section.nav || section.heading} /></h3>
          <button type="button" className="rf-x" onClick={onClose} aria-label="Close">×</button>
        </div>
        {err ? <p className="warn" role="alert">{err}</p> : null}
        {data && revs.length > 1 ? (
          <div className="row rf-pick">
            <label className="small" htmlFor={`rf-p-${section.id}`}>Earlier version</label>
            <select id={`rf-p-${section.id}`} value={pick ?? ""} onChange={(e) => setPick(Number(e.target.value))}>
              {revs.filter((r) => !r.current).map((r) => <option key={r.rev} value={r.rev}>{label(r)}</option>)}
            </select>
          </div>
        ) : null}
        <div className="rf-cols">
          <Column title={before ? label(before) : "Earlier"} sec={before?.section ?? null} pieces={sectionPieces(before?.section, nowSec)}
            side="old" loading={!data && !err} />
          <Column title={now ? `Now · ${now.rev === 0 ? "first version" : now.label}` : "Now"} sec={nowSec} pieces={sectionPieces(nowSec, before?.section)}
            side="new" note={now?.summary || undefined} />
        </div>
        <div className="row rf-foot">
          <button type="button" className="pri" onClick={restore} disabled={!before || busy} aria-busy={busy}>
            {busy ? "Going back…" : "Go back to the earlier version"}</button>
          <button type="button" onClick={onClose}>Keep this one</button>
          <span className="small mute">Every version is kept, so you can switch again later.</span>
        </div>
      </div>
    </div>
  );
}
