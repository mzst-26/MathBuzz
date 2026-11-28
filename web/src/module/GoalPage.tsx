// Goal page (like a Study Hub coursework study kit overview): what it needs, the units and concepts that feed it, progress.
import { useEffect, useRef, useState } from "react";
import type { Graph, Module } from "../lib/module";
import { mapi } from "./client";
import { Listen, useShell } from "./context";
import { Loading, UnitCard } from "./Dashboard";
import { daysLabel, daysTo, fmtDate, GOAL_KIND, pct, plural } from "./format";
import { paths } from "./router";

const STATE: Record<string, string> = { new: "not started", learning: "learning", struggling: "struggling", mastered: "mastered" };

export function GoalView({ m, goalId, g }: { m: Module; goalId: string; g: Graph | null }) {
  const head = useRef<HTMLDivElement>(null);
  const goal = m.goals.find((x) => x.id === goalId);
  if (!goal) return <main id="main"><div className="page-head"><div className="wrap"><h1>Goal not found</h1><p><a href={paths.dashboard(m.id)}>Back to the dashboard</a></p></div></div></main>;
  const units = m.units.filter((u) => goal.unit_ids.includes(u.id) || u.goal_ids.includes(goal.id)).sort((a, b) => a.position - b.position);
  const studied = units.filter((u) => u.studied).length;
  const ready = units.filter((u) => u.status === "ready").length;
  const mastery = units.length ? units.reduce((s, u) => s + u.mastery, 0) / units.length : 0;
  const gc = g?.goals.find((x) => x.id === goal.id)?.concept_ids ?? [...new Set(units.flatMap((u) => u.concept_ids))];
  const concepts = (g?.concepts ?? []).filter((c) => gc.includes(c.id));
  const nextUnit = units.find((u) => u.status === "ready" && !u.studied) ?? units.find((u) => u.status !== "ready");
  return (
    <main id="main">
      <div className="page-head" ref={head}><div className="wrap">
        <div className="row" style={{ marginTop: 0 }}>
          <span className="tag cwk">{GOAL_KIND[goal.kind]}{goal.weight ? ` · ${goal.weight}%` : ""}</span>
          {goal.due_at && <span className="tag t2">Due {fmtDate(goal.due_at)}</span>}
          <span className={`tag ${goal.status === "done" ? "t1" : "t4"}`}>{goal.status === "done" ? "Done" : "Open"}</span>
        </div>
        <h1>{goal.title}</h1>
        <p className="lead">{goal.description}</p>
        <Listen target={() => head.current} />
      </div></div>
      <section className="sec" id="overview" data-title="Where you are"><div className="wrap">
        <div className="kpis">
          <div className="kpi"><small>Due</small><b>{goal.due_at ? daysLabel(goal.due_at) : "No date"}</b><span>{goal.due_at ? fmtDate(goal.due_at) : "Add one in Creator"}</span></div>
          <div className="kpi"><small>Units studied</small><b>{studied} / {units.length}</b><span>{ready} ready to study</span></div>
          <div className="kpi"><small>Mastery</small><b>{pct(mastery)}%</b><span>across its units</span></div>
          <div className="kpi"><small>Concepts</small><b>{concepts.filter((c) => c.state === "mastered").length} / {concepts.length || gc.length}</b><span>mastered</span></div>
        </div>
        {nextUnit && (
          <div className="cw"><b>Next for this goal</b>
            <p style={{ margin: 0 }}>{nextUnit.status === "ready" ? `Study ${nextUnit.title}.` : `${nextUnit.title} is ${(nextUnit.status === "generating" || nextUnit.status === "outlined") ? "being written" : "queued"}; open it to move it to the front.`}
              {goal.due_at && daysTo(goal.due_at) > 0 ? ` You have ${daysLabel(goal.due_at)}.` : ""}</p>
            <div className="row" style={{ marginBottom: 0 }}><a className="la-btn pri" href={paths.unit(m.id, nextUnit.id)}>Open {nextUnit.short}</a></div>
          </div>
        )}
        <h2 style={{ marginTop: 28 }}>The units that feed it</h2>
        {units.length ? <div className="cards">{units.map((u) => <UnitCard key={u.id} m={m} u={u} />)}</div> : <p className="mute">No units are linked to this goal yet.</p>}
      </div></section>
      <section className="sec" id="needs" data-title="What it needs"><div className="wrap two even">
        <div>
          <div className="sec-head"><h2>What it needs: {plural(concepts.length || gc.length, "idea")}</h2></div>
          {concepts.length ? (
            <div className="tbl"><table><thead><tr><th>Concept</th><th>Unit</th><th>State</th><th>Mastery</th></tr></thead><tbody>
              {concepts.map((c) => {
                const u = m.units.find((x) => x.id === c.unit_id);
                return (
                  <tr key={c.id}><td><b>{c.name}</b><div className="small mute">{c.summary}</div></td><td>{u ? <a href={paths.unit(m.id, u.id)}>{u.short}</a> : "–"}</td>
                    <td>{STATE[c.state] ?? c.state}</td><td style={{ minWidth: 110 }}><div className="bar"><i style={{ width: `${pct(c.mastery)}%` }} /></div></td></tr>
                );
              })}
            </tbody></table></div>
          ) : <p className="readable">Appears once its units are written.</p>}
        </div>
        <div className="panel">
          <h3>How to prepare</h3>
          <ol>
            <li className="readable">Study the units above in order.</li>
            <li className="readable">Answer every check and rate each step honestly.</li>
            <li className="readable">Explain each idea and its links in your own words, using the concept map.</li>
            <li className="readable">Do your reviews when due, up to the deadline.</li>
          </ol>
          <p className="small"><a href={paths.map(m.id)}>Open the concept map</a> · <a href={paths.learning(m.id)}>My learning</a></p>
        </div>
      </div></section>
    </main>
  );
}

export function GoalRoute({ goalId }: { goalId: string }) {
  const { module, moduleId } = useShell();
  const [g, setG] = useState<Graph | null>(null);
  useEffect(() => { mapi.graph(moduleId).then(setG).catch(() => setG(null)); }, [moduleId]);
  if (!module) return <Loading />;
  return <GoalView m={module} goalId={goalId} g={g} />;
}
