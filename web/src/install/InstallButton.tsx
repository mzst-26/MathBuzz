// <InstallButton id="tool:graphviz" />: Install, then progress, then Installed. A failure shows the reason and Retry.
// When a step needs administrator rights the exact command is shown with a Copy button.
import { useCallback, useEffect, useRef, useState } from "react";
import { installApi, sizeText, type InstallEntry, type InstallJob } from "./api";
import { buttonView, followJob } from "./installView";
import "./install.css";
import { Precheck } from "./Precheck";

interface Props {
  // a catalogue id such as tool:graphviz, voice:phonon, model:qwen3.5:4b or runtime:ollama
  id: string;
  // an entry already loaded by a parent (the Installs page), saves one request
  entry?: InstallEntry;
  // called after the status changed so a parent can refresh its own view
  onChange?: (entry: InstallEntry) => void;
  // hide the size next to the button
  hideSize?: boolean;
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function CopyCommand({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard?.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };
  return (
    <span className="la-inst-cmd">
      <code>{text}</code>
      <button type="button" onClick={copy} aria-label={`Copy: ${text}`}>{copied ? "Copied" : "Copy"}</button>
    </span>
  );
}

export function InstallButton({ id, entry: given, onChange, hideSize }: Props) {
  const [entry, setEntry] = useState<InstallEntry | null>(given ?? null);
  const [job, setJob] = useState<InstallJob | null>(null);
  const [error, setError] = useState("");
  const [asking, setAsking] = useState(false);
  const alive = useRef(true);
  const following = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const fresh = await installApi.one(id);
      if (alive.current) {
        setEntry(fresh);
        onChange?.(fresh);
      }
      return fresh;
    } catch (e) {
      if (alive.current) setError(e instanceof Error ? e.message : "The status could not be read.");
      return null;
    }
  }, [id, onChange]);

  const follow = useCallback(async (start: InstallJob) => {
    if (following.current) return;
    following.current = true;
    const end = await followJob(start, {
      fetchJob: installApi.job, sleep: wait, onUpdate: (j) => alive.current && setJob(j), cancelled: () => !alive.current,
    });
    following.current = false;
    if (end && alive.current) await refresh();
  }, [refresh]);

  useEffect(() => {
    alive.current = true;
    if (!given) refresh();
    else if (given.job) installApi.job(given.job).then(follow).catch(() => undefined);
    return () => { alive.current = false; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const click = async () => {
    setAsking(false);
    setError("");
    try {
      const started = await installApi.start([id]);
      await follow(started);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The install could not start.");
    }
  };

  const check = async () => {
    setError("");
    setJob(null);
    await refresh();
  };

  const cancel = () => { if (job) installApi.cancel(job.id).catch(() => undefined); };

  const view = buttonView(entry, job, error);
  const size = !hideSize && entry && !entry.installed ? sizeText(entry.sizeMb) : "";
  return (
    <span className="la-inst" data-state={view.kind}>
      {view.kind === "installed" ? <span className="la-inst-ok" role="status">Installed</span> : null}
      {view.kind === "loading" ? <span className="la-inst-mute">Checking…</span> : null}
      {view.kind === "install" ? (
        asking ? <Precheck sizeMb={entry?.sizeMb ?? 0} onGo={click} onCancel={() => setAsking(false)} /> :
        <button type="button" className="la-inst-btn" onClick={() => setAsking(true)} aria-label={`Install ${entry?.name ?? id}`}>
          Install{size ? ` (${size})` : ""}
        </button>
      ) : null}
      {view.kind === "running" ? (
        <span className="la-inst-run" role="status" aria-live="polite">
          <progress max={100} value={view.percent ?? undefined} aria-label={`Installing ${entry?.name ?? id}`} />
          <span className="la-inst-mute">{view.label}{view.percent !== null ? ` ${view.percent}%` : ""}</span>
          <button type="button" className="la-inst-link" onClick={cancel}>Cancel</button>
        </span>
      ) : null}
      {view.kind === "error" ? (
        <span className="la-inst-err" role="alert">
          <span>{view.message}</span>
          <button type="button" className="la-inst-btn" onClick={click}>Retry</button>
        </span>
      ) : null}
      {view.kind === "admin" ? (
        <span className="la-inst-admin">
          <span className="la-inst-mute">{view.message}</span>
          {view.command ? <CopyCommand text={view.command} /> : null}
          <button type="button" className="la-inst-btn" onClick={check}>Check again</button>
        </span>
      ) : null}
      {view.kind === "manual" ? (
        <span className="la-inst-admin">
          <span className="la-inst-mute">{view.message}</span>
          <button type="button" className="la-inst-btn" onClick={check}>Check again</button>
        </span>
      ) : null}
    </span>
  );
}
