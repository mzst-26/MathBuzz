// Small building blocks of the module dashboard (docs/DASHBOARD_UX.md): a disclosure row that can mount its content
// only when opened, the at-a-glance stats strip, the compact build status and the goal-to-unit matrix.
import { useState, type ReactNode } from "react";
import type { Module } from "../lib/module";
import { daysLabel, fmtDate, pct, plural, sectionsOf, writingNow } from "./format";
import { paths } from "./router";

/** A native <details> row. `lazy` mounts the body only while it is open (for panels that poll or fetch). */
export function Disclosure({ title, hint, children, lazy, defaultOpen, className, id }: {
  title: ReactNode; hint?: ReactNode; children: ReactNode; lazy?: boolean; defaultOpen?: boolean; className?: string; id?: string;
}) {
  const [open, setOpen] = useState(!!defaultOpen);
  return (
    <details id={id} className={`la-disc${className ? ` ${className}` : ""}`} open={open}
      onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
      <summary>
        <span className="la-disc-t">{title}</span>
        {hint ? <span className="la-disc-h">{hint}</span> : null}
        <span className="la-disc-chev" aria-hidden="true" />
      </summary>
      <div className="la-disc-b">{!lazy || open ? children : null}</div>
    </details>
  );
}

/** Four numbers a learner checks at a glance. Zero, none and unavailable are told apart in words. */
export function StatsStrip({ m }: { m: Module }) {
  const st = m.stats;
  const nd = st.next_deadline;
  return (
    <dl className="kpis la-stats">
      <div className="kpi"><dt>Units studied</dt><dd><b>{st.units_studied}<small> / {st.units_total}</small></b></dd></div>
      <div className="kpi"><dt>Concepts mastered</dt><dd><b>{st.concepts_mastered}<small> / {st.concepts_total}</small></b></dd></div>
      <div className="kpi">
        <dt>Reviews due</dt>
        <dd><b>{st.reviews_due}</b>{st.struggles ? <span>{plural(st.struggles, "struggle")} to look at</span> : <span>{st.reviews_due ? "Ready on My learning" : "Nothing due"}</span>}</dd>
      </div>
      <div className="kpi">
        <dt>Next deadline</dt>
        {nd ? <dd><b>{daysLabel(nd.due_at)}</b><span title={nd.title}>{nd.title}, {fmtDate(nd.due_at)}</span></dd>
          : <dd><b className="la-none">None set</b><span>Add one in Creator</span></dd>}
      </div>
    </dl>
  );
}

const SDOT: Record<string, string> = { ready: "done", writing: "gen", failed: "failed" };

/** Build status in one line and one bar; the per-unit list waits behind a disclosure (the unit cards show it too). */
export function BuildPanel({ m }: { m: Module }) {
  const units = [...m.units].sort((a, b) => a.position - b.position);
  const b = m.build;
  const total = b?.sections_total ?? units.reduce((n, u) => n + (u.sections_total ?? 0), 0);
  const ready = b?.sections_ready ?? units.reduce((n, u) => n + (u.sections_ready ?? 0), 0);
  const cur = b?.current;
  const title = b?.phase === "structure" ? "Planning the course structure" : b?.phase === "sections" ? "Writing your module, section by section" : "Building your module";
  const progress = pct(b?.progress ?? 0);
  return (
    <div className="la-build" role="status" aria-live="polite">
      <div className="la-build-top">
        <h3><span className="la-pulse" aria-hidden="true" /> {title}</h3>
        <span className="la-build-n">{total ? `${ready} of ${total} sections` : units.length ? plural(units.length, "unit") + " planned" : `${progress}%`}</span>
      </div>
      <div className="bar la-gen" role="progressbar" aria-label="Module build" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><i style={{ width: `${progress}%` }} /></div>
      <p className="small la-build-now">{cur ? <>{b?.message.replace(/: .*$/, ": ")}<a href={`${paths.unit(m.id, cur.unit_id)}#${cur.section_id}`}>{cur.heading}</a>{cur.unit_position ? ` (unit ${cur.unit_position})` : ""}</> : (b?.message || "Working…")}</p>
      {units.length > 0 && (
        <Disclosure title="Progress by unit" hint="Opening a unit writes it next" className="la-disc-inline">
          <ol className="la-buildlist">
            {units.map((u) => {
              const busy = u.status === "generating" || u.status === "outlined";
              const { ready: r, total: t } = sectionsOf(u);
              return (
                <li key={u.id} data-s={u.status}>
                  <span className={`dot ${u.status === "ready" ? "done" : writingNow(u) ? "gen" : u.status === "failed" ? "failed" : ""}`} aria-hidden="true" />
                  <a href={paths.unit(m.id, u.id)}>{u.title}</a>
                  {busy && (u.sections ?? []).length > 0 && (
                    <span className="la-strip" aria-hidden="true">{(u.sections ?? []).map((s) => <span key={s.id} className={`dot ${SDOT[s.status] ?? ""}`} title={`${s.nav}: ${s.status}`} />)}</span>
                  )}
                  <small>{u.status === "ready" ? "ready" : busy ? (t ? `${r}/${t} sections` : `writing ${pct(u.progress)}%`) : u.status === "failed" ? "failed" : "planning…"}</small>
                </li>
              );
            })}
          </ol>
        </Disclosure>
      )}
    </div>
  );
}

/** Which unit feeds which goal: reference information, so it sits behind a disclosure under the goals. */
export function GoalMatrix({ m }: { m: Module }) {
  const units = [...m.units].sort((a, b) => a.position - b.position);
  if (!m.goals.length || !units.length) return null;
  return (
    <Disclosure title="Which units feed which goal" hint={plural(units.length, "unit") + " × " + plural(m.goals.length, "goal")} className="la-disc-inline">
      <div className="tbl"><table className="matrix">
        <thead><tr><th scope="col">Unit</th>{m.goals.map((g) => <th key={g.id} scope="col" title={g.title}>{g.title}</th>)}</tr></thead>
        <tbody>{units.map((u) => (
          <tr key={u.id}><th scope="row"><a href={paths.unit(m.id, u.id)}>{u.short || u.title}</a></th>
            {m.goals.map((g) => { const y = g.unit_ids.includes(u.id) || u.goal_ids.includes(g.id); return <td key={g.id} className={y ? "y" : ""}>{y ? "✓" : ""}<span className="sr">{y ? "feeds this goal" : "does not feed this goal"}</span></td>; })}
          </tr>
        ))}</tbody>
      </table></div>
    </Disclosure>
  );
}
