// The Engagement Centre: insights first (what to revise, what to teach next, what keeps going wrong), then the learner
// profile with "This is wrong" corrections, the timeline, and privacy controls (retention, export, delete with confirmation).
// Mounted by the coordinator at the route described in docs/tasks/S5.md. All data stays on this machine.
import { useCallback, useEffect, useState } from "react";
import { Coach } from "./Coach";
import { Disclosure } from "../module/DashboardParts";
import "../module/dashboard.css";
import { engagementApi, type CorrectionState, type EngagementApi, type EngagementSettings, type Insights, type InsightItem, type LearnerProfile, type ProfileItem, type StudySession, type TimelineItem } from "./api";
import { deleteGroups, evidenceLabel, recommendationLine, retentionLabel, timeText } from "./text";
import "./engagement.css";

function Evidence({ e, corrected }: { e: "demonstrated" | "assumed"; corrected?: boolean }) {
  return <span className="eg-tag" data-evidence={e}>{corrected ? "You said so" : evidenceLabel(e)}</span>;
}

function InsightList({ title, empty, items }: { title: string; empty: string; items: InsightItem[] }) {
  return (
    <section className="eg-card" aria-label={title}>
      <h3>{title}</h3>
      {items.length === 0 ? <p className="mute small">{empty}</p> : (
        <ul className="eg-list">
          {items.map((i, n) => (
            <li key={`${i.conceptId}-${n}`}>
              <strong>{i.name}</strong> <Evidence e={i.evidence} />
              <span className="eg-why small mute">{i.reason}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

const STATES: [CorrectionState, string][] = [["understood", "I understand it"], ["struggling", "I find it hard"], ["gap", "I have not learned it"], ["clear", "Undo my correction"]];

function ProfileGroup({ title, items, onCorrect }: { title: string; items: ProfileItem[]; onCorrect: (id: string, s: CorrectionState) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section className="eg-card" aria-label={title}>
      <h3>{title} <span className="mute small">({items.length})</span></h3>
      {items.length === 0 ? <p className="mute small">Nothing here yet.</p> : (
        <ul className="eg-list">
          {items.map((i) => (
            <li key={i.conceptId}>
              <strong>{i.name}</strong> <Evidence e={i.evidence} corrected={i.corrected} />
              <span className="eg-why small mute">{i.why}</span>
              <button type="button" className="eg-link" aria-expanded={open === i.conceptId} onClick={() => setOpen(open === i.conceptId ? null : i.conceptId)}>This is wrong</button>
              {open === i.conceptId && (
                <span className="eg-fix" role="group" aria-label={`Correct ${i.name}`}>
                  {STATES.filter(([s]) => s !== "clear" || i.corrected).map(([s, label]) => (
                    <button key={s} type="button" onClick={() => { onCorrect(i.conceptId, s); setOpen(null); }}>{label}</button>
                  ))}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Privacy({ spaceId, api, settings, reload }: { spaceId: string; api: EngagementApi; settings: EngagementSettings | null; reload: () => void }) {
  const [pending, setPending] = useState<string | null | undefined>(undefined); // undefined: nothing asked, null: everything
  const [said, setSaid] = useState("");
  const doExport = async () => {
    try {
      const data = await api.exportData(spaceId);
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const a = document.createElement("a");
      a.href = url; a.download = "learner-data.json"; a.click();
      URL.revokeObjectURL(url);
      setSaid("Exported as learner-data.json.");
    } catch { setSaid("Could not export."); }
  };
  const doDelete = async () => {
    const kind = pending ?? undefined;
    setPending(undefined);
    try { const r = await api.deleteData(spaceId, kind); setSaid(`Deleted ${r.deleted} records.`); reload(); }
    catch { setSaid("Could not delete."); }
  };
  const setRetention = async (days: number) => {
    try { const r = await api.setRetention(days); setSaid(r.removed ? `Saved. ${r.removed} older records were removed.` : "Saved."); reload(); }
    catch { setSaid("Could not save the setting."); }
  };
  const label = pending === null ? "everything" : deleteGroups.find((g) => g.id === pending)?.label ?? "";
  return (
    <section className="eg-card" aria-label="Privacy">
      <h3>Privacy</h3>
      <p className="small">Stored on this computer only.</p>
      <label className="eg-row small" htmlFor="eg-retention">How long to keep records</label>
      <select id="eg-retention" value={settings?.retentionDays ?? 0} onChange={(e) => setRetention(Number(e.target.value))}>
        {(settings?.choices ?? [0]).map((d) => <option key={d} value={d}>{retentionLabel(d)}</option>)}
      </select>
      <p className="eg-row"><button type="button" onClick={doExport}>Export my learner data (JSON)</button></p>
      <h4>Delete</h4>
      <ul className="eg-list">
        {deleteGroups.map((g) => (
          <li key={g.id}><span>{g.label}</span> <span className="small mute">{g.help}</span>
            <button type="button" className="eg-link" onClick={() => setPending(g.id)}>Delete these</button></li>
        ))}
      </ul>
      <p className="eg-row"><button type="button" className="eg-danger" onClick={() => setPending(null)}>Delete all my learner data</button></p>
      {pending !== undefined && (
        <div className="eg-confirm" role="alertdialog" aria-labelledby="eg-confirm-t">
          <p id="eg-confirm-t"><strong>Delete {label}?</strong> This cannot be undone. Your course content stays.</p>
          <button type="button" className="eg-danger" onClick={doDelete}>Yes, delete</button>{" "}
          <button type="button" onClick={() => setPending(undefined)}>Cancel</button>
        </div>
      )}
      <p className="small" role="status">{said}</p>
    </section>
  );
}

export function EngagementCentre({ spaceId, api = engagementApi }: { spaceId: string; api?: EngagementApi }) {
  const [insights, setInsights] = useState<Insights | null>(null);
  const [profile, setProfile] = useState<LearnerProfile | null>(null);
  const [timeline, setTimeline] = useState<TimelineItem[]>([]);
  const [sessions, setSessions] = useState<StudySession[]>([]);
  const [settings, setSettings] = useState<EngagementSettings | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [i, p, t, s] = await Promise.all([api.insights(spaceId), api.profile(spaceId), api.timeline(spaceId), api.settings()]);
      setInsights(i); setProfile(p); setTimeline(t.items); setSettings(s); setError("");
      if (api.study) api.study(spaceId).then((r) => setSessions(r.sessions)).catch(() => setSessions([]));
    } catch { setError("Could not load your learning data."); }
  }, [api, spaceId]);
  useEffect(() => { void load(); }, [load]);

  const correct = async (conceptId: string, state: CorrectionState) => {
    try { await api.correct(spaceId, conceptId, state); await load(); } catch { setError("Could not save the correction."); }
  };

  return (
    <section className="eg" aria-labelledby="eg-title">
      <h2 id="eg-title">Engagement Centre</h2>
      {error && <p className="eg-error" role="alert">{error}</p>}
      {!insights || !profile ? <p className="mute" role="status">Loading</p> : (
        <>
          <Coach insights={insights} sessions={sessions} />
          <div className="la-group eg-more">
          <Disclosure title="What to do next" hint={`${insights.reviseNext.length + insights.teachNext.length + insights.repeatedDifficulties.length} suggestions`}>
          <p className="small mute">{recommendationLine(insights.recommendation)} <Evidence e={insights.recommendation.evidence} /></p>
          <div className="eg-grid">
            <InsightList title="Revise next" empty="Nothing is due." items={insights.reviseNext} />
            <InsightList title="Teach next" empty="No new concept is ready yet." items={insights.teachNext} />
            <InsightList title="Keeps going wrong" empty="No repeated difficulties." items={insights.repeatedDifficulties} />
          </div>
          </Disclosure>
          <Disclosure title="Your learner profile" hint={`${profile.understood.length} understood · ${profile.struggling.length} struggling`}>
          <p className="small mute">From your answers, ratings and questions. “Assumed” items are guesses: correct them and your word wins.</p>
          <div className="eg-grid">
            <ProfileGroup title="Understood" items={profile.understood} onCorrect={correct} />
            <ProfileGroup title="Struggling" items={profile.struggling} onCorrect={correct} />
            <ProfileGroup title="Not yet met" items={profile.gaps} onCorrect={correct} />
          </div>
          {profile.misconceptions.length > 0 && (
            <section className="eg-card" aria-label="Misconceptions"><h3>Misconceptions</h3>
              <ul className="eg-list">{profile.misconceptions.map((m) => <li key={m.id}>{m.description} <span className="small mute">({m.name || "general"}, seen {m.count}x)</span></li>)}</ul></section>
          )}
          {profile.curious.length > 0 && (
            <section className="eg-card" aria-label="Curiosity"><h3>You keep asking about</h3>
              <ul className="eg-list">{profile.curious.map((c) => <li key={c.topic}>{c.topic} <span className="small mute">({c.count} times)</span></li>)}</ul></section>
          )}
          </Disclosure>
          <Disclosure title="History" hint={`${timeline.length} events`}>
          {timeline.length === 0 ? <p className="small mute">Nothing recorded yet.</p> : (
            <ol className="eg-time">{timeline.slice(0, 40).map((t, n) => <li key={n}><span className="small mute">{timeText(t.t)}</span> {t.text}</li>)}</ol>
          )}
          </Disclosure>
          <Disclosure title="Privacy and your data">
            <Privacy spaceId={spaceId} api={api} settings={settings} reload={load} />
          </Disclosure>
          </div>
        </>
      )}
    </section>
  );
}
