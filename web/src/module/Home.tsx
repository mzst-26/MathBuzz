// Home (Study Hub site/index.html look): the module creator and "Your modules".
import { useEffect, useRef, useState } from "react";
import type { ModuleCard, SystemInfo } from "../lib/api";
import { docsApi, errText, mapi } from "./client";
import { CreateForm } from "./create/CreateForm";
import { Listen } from "./context";
import { AppTop } from "./AppTop";
import { ShareDialog, sharingApi } from "../sharing";
import { Disclosure } from "./DashboardParts";
import "./dashboard.css";
import "./home.css";
import { HomeHero } from "./HomeHero";
import { InstallButton } from "../install";
import { ResearchSettings } from "../research";
import { daysTo, fmtDate, pct } from "./format";
import { navigate, paths } from "./router";

function LegacyCard({ c, onConverted }: { c: ModuleCard; onConverted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const convert = async () => {
    setBusy(true); setErr("");
    try { await mapi.convert(c.id); onConverted(); navigate(paths.dashboard(c.id)); }
    catch (e) { setErr(errText(e, "This space couldn't be converted.")); setBusy(false); }
  };
  return (
    <div className="card">
      <span className="st draft">earlier version</span>
      <span className="k">{c.subtitle || "From an earlier version"}</span>
      <h3>{c.title}</h3>
      <p>Made before modules existed. Converting keeps everything.</p>
      <p><button type="button" className="btn" disabled={busy} onClick={convert}>{busy ? "Converting" : "Convert to a module"}</button></p>
      {err && <p className="small" role="alert">{err}</p>}
    </div>
  );
}

export function ModuleCardView({ c, onChanged }: { c: ModuleCard; onChanged?: () => void }) {
  const [share, setShare] = useState(false);
  const [err, setErr] = useState("");
  if (c.status === "legacy") return <LegacyCard c={c} onConverted={onChanged ?? (() => undefined)} />;
  const next = c.next_deadline && daysTo(c.next_deadline.due_at) > 0 ? c.next_deadline : null;
  const del = async () => {
    if (!confirm(`Delete “${c.title}” and everything in it (units, progress, files)? This can't be undone.`)) return;
    try { await mapi.remove(c.id); onChanged?.(); } catch (e) { setErr(errText(e, "Couldn't delete it.")); }
  };
  return (
    <article className="card la-mcard" data-status={c.status}>
      <div className="la-mcard-top">
        <span className="k">{c.subtitle || "Module"}</span>
        {c.status !== "ready" && <span className={`la-mstate ${c.status === "failed" ? "failed" : "draft"}`}>{c.status === "failed" ? "failed" : c.status === "needs_context" ? "needs you" : <><span className="la-pulse" aria-hidden="true" />building</>}</span>}
      </div>
      <h3><a className="la-mcard-link" href={paths.dashboard(c.id)}>{c.title}</a></h3>
      {c.lead && <p className="la-mcard-lead">{c.lead}</p>}
      <div className="la-mcard-foot">
        <div className="bar" aria-hidden="true"><i style={{ width: `${c.units_total ? pct(c.units_studied / c.units_total) : 0}%` }} /></div>
        <small>{c.units_total ? `${c.units_studied}/${c.units_total} units` : c.status === "building" ? "Planning" : "No units yet"}
          {next && <> · due <b>{fmtDate(next.due_at)}</b></>}</small>
        <span className="la-mcard-acts">
          <button type="button" className="la-iconbtn" aria-label={`Share ${c.title}`} title="Share" onClick={() => setShare(true)}>
            <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M8 10V2.5M5 5.5l3-3 3 3M3.5 8.5v4.5h9V8.5" /></svg>
          </button>
          <button type="button" className="la-iconbtn la-del" aria-label={`Delete ${c.title}`} title="Delete" onClick={del}>
            <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5" /></svg>
          </button>
        </span>
      </div>
      {err && <p className="small la-bad" role="alert">{err}</p>}
      {share && <ShareDialog spaceId={c.id} title={c.title} api={sharingApi} onClose={() => setShare(false)} />}
    </article>
  );
}

export function SystemLine({ sys, failed }: { sys: SystemInfo | null; failed: boolean }) {
  if (failed) return <p className="small mute la-sys"><span className="la-dot bad" aria-hidden="true" /> The MathBuzz server isn't answering. Start it with <code>./start</code> in the project folder, then reload.</p>;
  if (!sys) return null;
  if (sys.fake) return <p className="small mute la-sys"><span className="la-dot ok" aria-hidden="true" /> {sys.provider === "mock" ? "Mock mode: demo data, nothing is sent to a model." : "Demo model: answers are canned. Install Ollama for real tutoring."}</p>;
  const ex = sys.exercises && sys.exercises.mode === "review" && !/self-test running/i.test(sys.exercises.detail)
    ? <> Coding exercises are checked by reading, not run ({sys.exercises.detail}).</> : null;
  if (sys.status === "ready") return <p className="small mute la-sys"><span className="la-dot ok" aria-hidden="true" /> Local AI ready. Everything stays on this computer.{ex}</p>;
  if (sys.status === "offline") return (
    <div className="note la-sys" role="status"><b>The local AI runtime isn't running.</b> Modules can't be written until it is. Open the Ollama app (or run <code>ollama serve</code>), then reload this page.</div>
  );
  const missing = (Object.entries(sys.roles) as [string, { model: string | null }][]).filter(([, r]) => !r.model).map(([k]) => k);
  return (
    <div className="note la-sys" role="status">
      <b>Some models are missing</b>{missing.length ? ` (${missing.join(", ")})` : ""}. {sys.detail}
      {missing.map((k) => sys.recommended[k] && <div key={k} className="small la-sys-install"><InstallButton id={`model:${sys.recommended[k]}`} /></div>)}
      <p className="small"><a href={paths.installs()}>See everything you can install</a></p>
    </div>
  );
}

const FUNDAMENTALS_ID = "fundamentals";
const FUNDAMENTALS_CARD: ModuleCard = {
  id: FUNDAMENTALS_ID, title: "Maths fundamentals", subtitle: "Start here: numbers, algebra, graphs — interactive", lead: "",
  status: "ready", units_total: 0, units_studied: 0, concepts_total: 0, concepts_mastered: 0, next_deadline: null, updated_at: 0,
};

/** Fundamentals always first: the real module when it exists, else a placeholder linking to it. */
export function withFundamentals(cards: ModuleCard[]): ModuleCard[] {
  const real = cards.find((c) => c.id === FUNDAMENTALS_ID);
  return [real ?? FUNDAMENTALS_CARD, ...cards.filter((c) => c.id !== FUNDAMENTALS_ID)];
}

export function Home() {
  const [cards, setCards] = useState<ModuleCard[] | null>(null);
  const [sys, setSys] = useState<SystemInfo | null>(null);
  const [sysFailed, setSysFailed] = useState(false);
  const head = useRef<HTMLDivElement>(null);

  useEffect(() => { document.title = "MathBuzz"; }, []);
  useEffect(() => {
    let alive = true;
    const load = () => mapi.list().then((c) => alive && setCards(c)).catch(() => alive && setCards((c) => c ?? []));
    load();
    docsApi.system().then((s) => { setSys(s); setSysFailed(false); }).catch(() => setSysFailed(true));
    const t = setInterval(load, 4000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  const list = cards === null ? null : withFundamentals(cards);
  const has = true;
  const modules = (
    <section className="sec" id="modules" data-title="Your modules" key="modules"><div className="wrap">
      <div className="la-sec-head"><h2>{has ? "Continue learning" : "Your modules"}</h2>
        {list !== null && <p className="la-sec-sum">{list.length} {list.length === 1 ? "module" : "modules"} on this computer</p>}</div>
      <div>
        {list === null ? <p className="small mute">Loading…</p> : has ? (
          <div className="cards la-mcards">{list.map((c) => <ModuleCardView key={c.id} c={c} onChanged={() => setCards((l) => (l ?? []).filter((x) => x.id !== c.id))} />)}</div>
        ) : <p className="mute">No modules yet.</p>}
      </div>
    </div></section>
  );
  const create = (
    <section className="sec" id="create" data-title="Create a module" key="create"><div className="wrap">
      <CreateForm sys={sys} />
      <p className="small mute la-placement"><a href={paths.diagnostic()}>Not sure of your level? Optional 2-minute check</a></p>
      <SystemLine sys={sys} failed={sysFailed} />
    </div></section>
  );
  return (
    <>
      <AppTop />
      <main id="main" className="la-home">
        <div className="page-head" ref={head}><div className="wrap">
          <div className="la-dash-head la-home-head">
            <div className="la-dash-title">
              <p className="la-eyebrow la-home-eyebrow"><span className="la-dot ok" aria-hidden="true" /> Offline maths tutor</p>
              <h1>Math<span className="la-home-buzz">Buzz</span></h1>
              <p className="lead">Say what you want to learn, add slides or notes if you have them, and get a full course that adapts to you. Everything runs on this computer.</p>
              <div className="la-dash-tools"><span className="la-dash-listen"><Listen label="Listen" target={() => head.current} /></span></div>
            </div>
            <HomeHero />
          </div>
        </div></div>

        {/* the create box leads; the module grid (fundamentals first) follows */}
        {[create, modules]}

        <section className="sec la-dash-sec" id="privacy" data-title="Privacy and research"><div className="wrap">
          <div className="la-group">
            <Disclosure title="Privacy and research" hint="Web lookups" lazy>
              <ResearchSettings />
            </Disclosure>
          </div>
        </div></section>
      </main>
    </>
  );
}
