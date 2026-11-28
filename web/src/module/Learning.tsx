// My learning (Study Hub learner.js renderDashboard look), from moduleApi.learning.
import { useEffect, useRef, useState } from "react";
import type { LearningItem, LearningView, Module } from "../lib/module";
import type { AskContext } from "../unit/UnitPage";
import { errText, mapi } from "./client";
import { Listen, Md, useShell } from "./context";
import { nextAction } from "./Dashboard";
import { Loading } from "./Dashboard";
import { Disclosure } from "./DashboardParts";
import "./dashboard.css";
import { fmtDate, pct, plural } from "./format";
import { paths } from "./router";

const SIGNAL: Record<string, string> = { lost: "rated Lost", shaky: "rated Shaky", confident_error: "confident error", wrong: "wrong answer", misconception: "misconception", not_yet: "explanation not yet" };
const VERDICT: Record<string, string> = { correct: "correct", partly: "partly there", not_yet: "not yet", "not yet": "not yet" };

const dueText = (at: number | null) => {
  if (!at) return "now";
  const d = Math.round((at * 1000 - Date.now()) / 864e5);
  return d <= 0 ? "now" : d === 1 ? "tomorrow" : `in ${d} days`;
};

export function itemHref(moduleId: string, s: Pick<LearningItem, "unit_id" | "section_id">): string {
  return paths.unit(moduleId, s.unit_id, s.section_id);
}

export function LearningViewPage({ m, L, onAsk }: { m: Module; L: LearningView; onAsk?: (c: AskContext) => void }) {
  const head = useRef<HTMLDivElement>(null);
  const st = L.stats;
  const units = new Map(m.units.map((u) => [u.id, u]));
  const act = nextAction(m, L.next);
  const todo: { title: string; why: string; href: string; label: string }[] = [];
  if (L.next && L.next.kind !== "empty" && L.next.kind !== "done" && act) todo.push({ title: L.next.kind === "review" ? "Do your revision first" : "Next step", why: L.next.reason, href: act.href, label: act.label });
  L.struggles.slice(0, 2).forEach((s) => todo.push({ title: `Go back to: ${s.title}`, why: `${s.reason} (${s.unit}).`, href: itemHref(m.id, s), label: "Re-read this step" }));
  if (L.not_started[0] && todo.length < 4) todo.push({ title: `Start ${L.not_started[0].title}`, why: "You haven't opened this unit yet.", href: paths.unit(m.id, L.not_started[0].unit_id), label: "Start the unit" });

  return (
    <main id="main">
      <div className="page-head" ref={head}><div className="wrap">
        <h1>My learning</h1>
        <p className="lead">What to revise today, where you're stuck, and how far you've got.</p>
        <Listen target={() => head.current} />
      </div></div>

      <section className="sec" id="progress" data-title="Progress and next steps"><div className="wrap">
        <div className="kpis">
          <div className="kpi"><small>Due for revision</small><b>{L.due.length}</b><span>concepts</span></div>
          <div className="kpi"><small>Struggles</small><b>{L.struggles.length}</b><span>shaky steps and confident mistakes</span></div>
          <div className="kpi"><small>Units studied</small><b>{st.units_studied} / {st.units_total}</b></div>
          <div className="kpi"><small>Concepts mastered</small><b>{st.concepts_mastered} / {st.concepts_total}</b></div>
        </div>

        <h2 style={{ marginTop: 26 }} id="next">What to do next</h2>
        {todo.length ? (
          <div className="grid2">{todo.map((t, i) => (
            <div key={i} className="panel"><h3>{t.title}</h3><Md text={t.why} className="la-md0" />
              <div className="row" style={{ marginBottom: 0 }}><a className={`la-btn${i === 0 ? " pri" : ""}`} href={t.href}>{t.label}</a></div></div>
          ))}</div>
        ) : <p>You're up to date. Pick any unit to keep going.</p>}

        <h2 style={{ marginTop: 26 }} id="revision">Revision queue</h2>
        {L.due.length ? <>
          <p className="readable">Mixed across units on purpose. Recall each idea before you open it.</p>
          <div className="tbl"><table><thead><tr><th>Concept</th><th>Unit</th><th>Due</th><th /></tr></thead><tbody>
            {L.due.map((d) => {
              const u = d.unit_id ? units.get(d.unit_id) : undefined;
              return (
                <tr key={d.concept_id}>
                  <td>{u ? <a href={paths.unit(m.id, u.id)}>{d.name}</a> : d.name}</td>
                  <td>{u?.short ?? "–"}</td><td>{dueText(d.due_at)}</td>
                  <td className="n">{onAsk && <button type="button" className="la-sm" onClick={() => onAsk({ title: `Review: ${d.name}`, text: `Spaced review of the concept "${d.name}". Ask me one recall question at a time and wait for my answer.`, conceptId: d.concept_id })}>Quiz me</button>}</td>
                </tr>
              );
            })}
          </tbody></table></div>
        </> : <p>Nothing due. Mastered ideas return just before you'd forget them.</p>}

        <h2 style={{ marginTop: 26 }}>More</h2>
        <div className="la-group">
        <Disclosure id="struggles" title="What you're struggling with" hint={L.struggles.length ? String(L.struggles.length) : "none"} defaultOpen={typeof location !== "undefined" && location.hash === "#struggles"}>
        {L.struggles.length ? (
          <div className="tbl"><table><thead><tr><th>Topic</th><th>Signal</th><th>Unit</th></tr></thead><tbody>
            {L.struggles.map((s, i) => (
              <tr key={i}><td><a href={itemHref(m.id, s)}>{s.title || "(untitled step)"}</a><div className="small mute">{s.reason}</div></td>
                <td>{SIGNAL[s.kind] ?? s.kind.replace(/_/g, " ")}</td><td>{s.unit}</td></tr>
            ))}
          </tbody></table></div>
        ) : <p>No struggles yet. Rate steps as you go.</p>}
        </Disclosure>
        <Disclosure id="mastery" title="Mastery by unit" hint={`${L.mastery_by_unit.length} units`}>
        {L.mastery_by_unit.length ? <>
          <div className="tbl"><table><thead><tr><th>Unit</th><th className="n">Checks</th><th className="n">Correct</th><th>Mastery</th><th>Studied</th></tr></thead><tbody>
            {L.mastery_by_unit.map((r) => (
              <tr key={r.unit_id}><td><a href={paths.unit(m.id, r.unit_id)}>{r.title}</a></td><td className="n">{r.checks}</td><td className="n">{r.correct}</td>
                <td style={{ minWidth: 140 }}><div className="bar" title={`${pct(r.mastery)}%`}><i style={{ width: `${pct(r.mastery)}%` }} /></div><span className="small mute">{pct(r.mastery)}%</span></td>
                <td>{r.studied ? <span className="la-ok">✓ studied</span> : <span className="mute">–</span>}</td></tr>
            ))}
          </tbody></table></div>
          <p className="small mute">Estimated from your recent check and quiz answers.</p>
        </> : <p>Answer the quick checks on any unit and your mastery shows here.</p>}
        </Disclosure>
        {L.not_started.length > 0 && (
          <Disclosure title="Not started yet" hint={String(L.not_started.length)}>
            <p>{L.not_started.map((u, i) => <span key={u.unit_id}>{i > 0 && " · "}<a href={paths.unit(m.id, u.unit_id)}>{u.title}</a></span>)}</p>
          </Disclosure>
        )}
        <Disclosure id="explanations" title="Your explanations" hint={L.explanations.length ? String(L.explanations.length) : "none"}>
        {L.explanations.length ? L.explanations.map((x, i) => (
          <div key={i} className="panel" style={{ margin: "8px 0" }}>
            <b><a href={paths.unit(m.id, x.unit_id)}>{x.step}</a></b>
            <span className="small mute"> · {units.get(x.unit_id)?.short ?? ""}{x.verdict ? ` · check: ${x.unsure ? "the tutor wasn't sure" : (VERDICT[x.verdict] ?? x.verdict)}` : ""}{x.at ? ` · ${fmtDate(x.at)}` : ""}</span>
            <p style={{ whiteSpace: "pre-wrap", margin: "6px 0 0" }}>{x.text}</p>
          </div>
        )) : <p>None yet. Use “Explain it back” on hard steps.</p>}
        </Disclosure>
        <Disclosure id="coach" title="Coach" hint={L.coach.length ? String(L.coach.length) : undefined}>
        {L.coach.length ? <div className="grid2">{L.coach.map((c, i) => <div key={i} className="panel"><h3>{c.title}</h3><p style={{ margin: 0 }}>{c.text}</p></div>)}</div>
          : <p>Keep going with the next unit for your goal.</p>}
        </Disclosure>
        </div>
      </div></section>

      <section className="sec la-dash-sec" id="method" data-title="How this works"><div className="wrap">
        <div className="la-group"><Disclosure title="How this works">
          <div className="two even">
        <div>
          <h3>Why it tests you</h3>
          <p className="readable">Testing yourself and spacing practice work far better than rereading, so every unit quizzes you and this page brings ideas back on a schedule.</p>
          <p className="readable">Confident mistakes are the easiest to fix, if you look straight away. Shaky and Lost tell the module where to try another way in.</p>
        </div>
        <div className="panel"><h3>Signals the module records</h3>
          <div className="tbl"><table><thead><tr><th>You do</th><th>The module learns</th></tr></thead><tbody>
            <tr><td>Answer a quick check</td><td>Right or wrong, how sure you were, when to ask again</td></tr>
            <tr><td>Rate a step</td><td>What you understood, and where you're shaky or lost</td></tr>
            <tr><td>Explain it back</td><td>Which key ideas you can say in your own words</td></tr>
            <tr><td>Mark a unit studied</td><td>Your progress through the module</td></tr>
          </tbody></table></div>
          <p className="small mute">{plural(st.reviews_due, "review")} due · everything stays on this computer.</p>
        </div>
      </div>
        </Disclosure></div>
      </div></section>
    </main>
  );
}

export function LearningRoute() {
  const { module, moduleId, openTutor } = useShell();
  const [L, setL] = useState<LearningView | null>(null);
  const [err, setErr] = useState("");
  const sig = module ? `${module.stats.reviews_due}|${module.stats.struggles}|${module.stats.units_studied}` : "";
  useEffect(() => { mapi.learning(moduleId).then(setL).catch((e) => setErr(errText(e, "Couldn't load your progress."))); }, [moduleId, sig]);
  if (err && !L) return <main id="main"><div className="page-head"><div className="wrap"><h1>My learning</h1><p className="warn">{err}</p></div></div></main>;
  if (!module || !L) return <Loading what="Loading your progress…" />;
  return <LearningViewPage m={module} L={L} onAsk={openTutor} />;
}
