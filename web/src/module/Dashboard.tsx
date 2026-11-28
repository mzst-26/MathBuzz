// Module dashboard (Study Hub look, docs/DASHBOARD_UX.md): page head, today (next step and four numbers), build status,
// units, goals with the ✓ matrix behind a disclosure, and "About this module" (how to use, improver, sources, delete).
import { useRef, useState } from "react";
import type { NextStep } from "../lib/api";
import type { Goal, Module, UnitSummary } from "../lib/module";
import { errText, mapi } from "./client";
import { Listen, Md, useShell } from "./context";
import { daysLabel, daysTo, fmtDate, GOAL_KIND, LEVEL_LABEL, pct, plural, sectionsOf, unitChip, unitForConcept, unitLabel, writingNow } from "./format";
import { navigate, paths } from "./router";
import { RefinePanel } from "../refine/RefinePanel";
import { AssistantBadge } from "../assistants/AssistantBadge";
import { FundamentalsNudge } from "./FundamentalsNudge";
import { SpecialistsPanel } from "./specialists/SpecialistsPanel";
import { BuildFailed, ModuleSources, NeedsContextPanel, ShareButton } from "./DashboardExtras";
import { BuildPanel, Disclosure, GoalMatrix, StatsStrip } from "./DashboardParts";
import "./dashboard.css";

const NEXT_TITLE: Record<NextStep["kind"], string> = {
  empty: "Getting started", learn: "Learn next", practise: "Practise next", review: "Review now", remediate: "Fix a misunderstanding",
  probe: "Check what you already know", done: "You're up to date",
};

export function nextAction(m: Module, n: NextStep | null): { label: string; href: string } | null {
  if (!n) return null;
  const units = [...m.units].sort((a, b) => a.position - b.position);
  if (n.kind === "review") return { label: "Open the revision queue", href: paths.learning(m.id, "revision") };
  if (n.kind === "remediate") return { label: "See what you're struggling with", href: paths.learning(m.id, "struggles") };
  const u = unitForConcept(m, n.concept?.id) ?? units.find((x) => x.status === "ready" && !x.studied) ?? units.find((x) => x.status !== "failed");
  if (u) return { label: `${n.kind === "practise" ? "Practise in" : "Open"} ${u.short || u.title}`, href: paths.unit(m.id, u.id) };
  return null;
}

/** "4/6 sections ready" with a bar (a unit whose sections are being written one by one). */
export function SectionsBar({ u }: { u: UnitSummary }) {
  const { ready, total } = sectionsOf(u);
  if (!total) return null;
  return (
    <div className="la-secbar" title={`${ready} of ${total} sections written`}>
      <div className="bar la-gen"><i style={{ width: `${Math.max(3, Math.round((ready / total) * 100))}%` }} /></div>
      <small>{`${ready}/${total} sections ready`}</small>
    </div>
  );
}

export function UnitCard({ m, u }: { m: Module; u: UnitSummary }) {
  const chip = unitChip(u);
  const busy = writingNow(u);
  return (
    <a className={`card la-unit${u.status === "planned" ? " planned" : ""}`} href={paths.unit(m.id, u.id)}>
      <span className={`st ${chip.cls}`}>{busy && <span className="la-pulse" aria-hidden="true" />}{chip.text}</span>
      <span className="k">{unitLabel(u)} · {u.short}</span>
      <h3>{u.title}</h3>
      {u.summary && <p>{u.summary}</p>}
      {u.status === "outlined" ? <SectionsBar u={u} />
        : u.status === "generating"
        ? <div className="bar la-gen" title={`Being written: ${pct(u.progress)}%`}><i style={{ width: `${pct(u.progress)}%` }} /></div>
        : u.status === "ready" ? <><div className="bar" title={`Mastery ${pct(u.mastery)}%`}><i style={{ width: `${pct(u.mastery)}%` }} /></div><p className="small la-mast">Mastery {pct(u.mastery)}%</p></> : null}
      {u.status === "failed" && <p className="small la-bad">{u.error || "This unit couldn't be written. Open it to try again."}</p>}
    </a>
  );
}

export function GoalCard({ m, g }: { m: Module; g: Goal }) {
  const feeds = m.units.filter((u) => g.unit_ids.includes(u.id));
  const studied = feeds.filter((u) => u.studied).length;
  return (
    <a className="card" href={paths.goal(m.id, g.id)}>
      <span className={`st ${g.status === "done" ? "done" : "ready"}`}>{g.status === "done" ? "done" : "open"}</span>
      <span className="k">{GOAL_KIND[g.kind]}{g.weight ? ` · ${g.weight}%` : ""}</span>
      <h3>{g.title}</h3>
      <p>{plural(feeds.length, "unit")} feed it · {studied} studied{g.due_at ? <> · due <b>{fmtDate(g.due_at)}</b></> : ""}</p>
    </a>
  );
}


/** The module dashboard, in three layers (docs/DASHBOARD_UX.md): glance (next step, four numbers, build status),
 *  explore (units, goals), manage (how it works, background improvement, sources, delete) behind disclosures. */
export function DashboardView({ m, onDelete }: { m: Module; onDelete?: () => void }) {
  const head = useRef<HTMLDivElement>(null);
  const units = [...m.units].sort((a, b) => a.position - b.position);
  const st = m.stats;
  const nd = st.next_deadline;
  const act = nextAction(m, m.next);
  const studied = units.filter((u) => u.studied).length;
  const writing = units.filter(writingNow).length;
  const kicker = [LEVEL_LABEL[m.level] ?? m.level, m.subtitle].filter(Boolean).join(" · ");
  const hasNext = !!m.next && m.next.kind !== "empty";
  return (
    <main id="main" className="la-dash">
      <div className="page-head" ref={head}><div className="wrap">
        <div className="la-dash-head">
          <div className="la-dash-title">
            {kicker && <p className="la-eyebrow">{kicker}</p>}
            <h1>{m.title}</h1>
            <p className="lead">{m.lead || m.goal}</p>
          </div>
          <div className="la-dash-tools">
            <span className="la-dash-listen"><Listen label="Listen" target={() => head.current} /></span>
            <ShareButton id={m.id} title={m.title} />
          </div>
        </div>
        <p className="la-assistant-line"><AssistantBadge moduleId={m.id} /></p>
        <SpecialistsPanel moduleId={m.id} />
      </div></div>

      <section className="sec la-dash-sec" id="overview" data-title="Overview"><div className="wrap">
        {m.status === "failed" && <BuildFailed id={m.id} message={m.build?.message || ""} />}
        {m.status === "needs_context" && <NeedsContextPanel id={m.id} questions={m.questions ?? []} />}
        <div className="la-today">
          <div className="la-today-next">
            <p className="la-eyebrow">{hasNext ? NEXT_TITLE[m.next!.kind] : m.status === "building" ? "Getting started" : "Next step"}</p>
            {hasNext && m.next!.concept ? (
              <div className="la-today-concept">
                <b>{m.next!.concept.name}</b>
                <div className="la-ring" style={{ "--p": pct(m.next!.concept.mastery) } as React.CSSProperties} role="img" aria-label={`Mastery ${pct(m.next!.concept.mastery)}%`}><span>{pct(m.next!.concept.mastery)}%</span></div>
              </div>
            ) : hasNext ? <div className="la-today-why"><Md text={m.next!.reason} /></div>
              : <p className="la-today-why">{m.status === "building" ? "Your first unit opens as soon as it's written." : "Open any unit to begin."}</p>}
            <div className="la-today-act">
              {act && <a className="la-btn pri" href={act.href}>{act.label}</a>}
              {(st.reviews_due > 0 || st.struggles > 0) && act?.href !== paths.learning(m.id, "revision") && (
                <a className="la-btn" href={paths.learning(m.id)}>My learning{st.reviews_due ? ` (${st.reviews_due} due)` : ""}</a>
              )}
            </div>
          </div>
          <StatsStrip m={m} />
        </div>
        {m.status === "building" && <BuildPanel m={m} />}
      </div></section>

      <section className="sec la-dash-sec" id="units" data-title="Units"><div className="wrap">
        <div className="la-sec-head">
          <h2>Units</h2>
          {units.length > 0 && <p className="la-sec-sum">{studied} of {units.length} studied{writing ? ` · ${writing} being written` : ""}</p>}
        </div>
        {units.length ? <div className="cards la-cards">{units.map((u) => <UnitCard key={u.id} m={m} u={u} />)}</div>
          : <p className="mute">Units appear here once planned.</p>}
      </div></section>

      {m.goals.length > 0 && (
        <section className="sec la-dash-sec" id="goals" data-title="Goals"><div className="wrap">
          <div className="la-sec-head">
            <h2>Goals</h2>
            <p className="la-sec-sum">{m.goals.filter((g) => g.status === "done").length} of {m.goals.length} done{nd ? ` · next due ${fmtDate(nd.due_at)}` : ""}</p>
          </div>
          <div className="cards la-cards">{m.goals.map((g) => <GoalCard key={g.id} m={m} g={g} />)}</div>
          <GoalMatrix m={m} />
        </div></section>
      )}

      <section className="sec la-dash-sec la-manage" id="manage" data-title="About this module"><div className="wrap">
        <div className="la-sec-head"><h2>About this module</h2></div>
        <div className="la-group">
          <Disclosure title="How to use this module">
            <ol className="la-how">{(m.how_to.length ? m.how_to : DEFAULT_HOW).map((h, i) => <li key={i} className="readable"><Md text={h} inline /></li>)}</ol>
          </Disclosure>
          <Disclosure title="How it adapts to you">
            <p className="readable">Your checks, ratings and explanations update what it thinks you know. Shaky steps and confident mistakes go to My learning; mastered ideas return for review before you forget them.</p>
            <p className="readable">To change it, ask the <b>Creator</b>: add a unit, simplify one, switch code language{m.prefs.code_language && m.prefs.code_language !== "auto" ? ` (now ${m.prefs.code_language})` : ""}, or add a goal.</p>
            {nd && daysTo(nd.due_at) > 0 && <p className="small mute">{daysLabel(nd.due_at)} until {nd.title}.</p>}
          </Disclosure>
          <Disclosure title="Improve in the background" lazy>
            <RefinePanel moduleId={m.id} />
          </Disclosure>
        </div>
        <ModuleSources id={m.id} />
        {onDelete && (
          <div className="la-group la-danger-zone">
            <div className="la-row">
              <div><b>Delete this module</b><p className="small mute">Removes its units, progress and files. Can't be undone.</p></div>
              <button type="button" className="la-btn la-danger" onClick={onDelete}>Delete…</button>
            </div>
          </div>
        )}
      </div></section>
    </main>
  );
}

const DEFAULT_HOW = [
  "Work through the units in order; each step is tagged Simple, Building up or Harder.",
  "Answer every quick check before moving on.",
  "Rate each step and explain it back in your own words.",
  "Do your reviews on My learning when they are due.",
];

export function DashboardRoute() {
  const { module, moduleId } = useShell();
  const [err, setErr] = useState("");
  if (!module) return <Loading />;
  const del = async () => {
    if (!confirm(`Delete “${module.title}” and everything in it (units, progress, files)? This can't be undone.`)) return;
    try { await mapi.remove(moduleId); navigate(paths.home()); } catch (e) { setErr(errText(e)); }
  };
  return <>{err && <p className="warn">{err}</p>}<DashboardView m={module} onDelete={del} /><FundamentalsNudge moduleId={moduleId} /></>;
}

export function Loading({ what = "Loading the module…" }: { what?: string }) {
  return <main id="main"><div className="page-head"><div className="wrap"><p className="lead mute"><span className="la-pulse" aria-hidden="true" /> {what}</p></div></div></main>;
}
