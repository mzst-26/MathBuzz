// "Make this course better": the things that suit what the learner typed and are not installed yet, with one button.
// Shows nothing when everything useful is already installed.
import { useEffect, useRef, useState } from "react";
import { req } from "../lib/api";
import { installApi, jobEnded, sizeText, type InstallJob } from "./api";
import "./install.css";

export interface Need { id: string; name: string; kind: string; why: string; sizeMb: number }
interface Needs { domains: string[]; items: Need[]; sizeMb: number }

export function InstallSuggest({ query }: { query: string }) {
  const [needs, setNeeds] = useState<Needs | null>(null);
  const [job, setJob] = useState<InstallJob | null>(null);
  const [error, setError] = useState("");
  const timer = useRef(0);

  useEffect(() => {
    window.clearTimeout(timer.current);
    if (query.trim().length < 4) { setNeeds(null); return; }
    timer.current = window.setTimeout(() => {
      req<Needs>("GET", `/orchestration/needs?q=${encodeURIComponent(query.trim().slice(0, 400))}`).then(setNeeds).catch(() => setNeeds(null));
    }, 700);
    return () => window.clearTimeout(timer.current);
  }, [query]);

  const running = !!job && !jobEnded(job);
  useEffect(() => {
    if (!running || !job) return;
    const t = window.setInterval(() => installApi.job(job.id).then(setJob).catch(() => undefined), 1500);
    return () => window.clearInterval(t);
  }, [running, job?.id]);

  if (!needs || !needs.items.length) return null;
  const done = !!job && job.state === "done";
  const installAll = () => {
    setError("");
    installApi.start(needs.items.map((i) => i.id)).then(setJob).catch((e) => setError(e instanceof Error ? e.message : "Could not start."));
  };
  return (
    <div className="la-suggest" role="region" aria-label="Make this course better">
      <div className="la-suggest-top">
        <b>{done ? "All set" : "Make it better"}</b>
        <span className="la-suggest-size">{done ? "" : sizeText(needs.sizeMb)}</span>
      </div>
      <ul>
        {needs.items.map((i) => <li key={i.id} title={i.why}><span>{i.name}</span><small>{i.why}</small></li>)}
      </ul>
      {error && <p className="warn" role="alert">{error}</p>}
      {job && job.state === "failed" && <p className="warn" role="alert">{job.error || "Something did not install."}</p>}
      {!done && (
        <button type="button" className="pri" disabled={running} onClick={installAll}>
          {running ? `Installing ${Math.round(job?.percent ?? 0)}%` : job?.state === "failed" ? "Try again" : "Install all"}
        </button>
      )}
    </div>
  );
}
