// v4 pieces of the module dashboard: the questions asked when research found too little, the course sources with
// their trust labels, and the Share button with its dialog.
import { useEffect, useState } from "react";
import { NeedsContext, researchApi, SourcesList, type ResearchSource } from "../research";
import type { ContextAnswer } from "../research/api";
import { ShareDialog, sharingApi } from "../sharing";
import { errText, mapi } from "./client";
import { isMock } from "./mock";
import { useShell } from "./context";

export function NeedsContextPanel({ id, questions }: { id: string; questions: string[] }) {
  const { refresh } = useShell();
  const [err, setErr] = useState("");
  const submit = async (answers: ContextAnswer[]) => {
    setErr("");
    const text = answers.map((a) => `${a.question}\n${a.answer}`).join("\n\n");
    if (!text.trim()) { setErr("Answer at least one question."); return; }
    // the answers are kept as course material when the research area takes them; the build starts again either way
    try { await researchApi.answer(id, answers); } catch { /* optional */ }
    try { await mapi.provideContext(id, text); await refresh(); }
    catch (e) { setErr(errText(e, "Couldn't send your answer.")); }
  };
  return (
    <div className="note" role="status">
      <b>I need a little more context before I build this.</b>
      <p className="small">I couldn't find enough reliable material, and I won't guess. Answer what you can.</p>
      <NeedsContext questions={questions.length ? questions : ["What do you want to learn, and what do you already know?"]} onSubmit={submit} />
      {err && <p className="warn" role="alert">{err}</p>}
    </div>
  );
}

export function ModuleSources({ id }: { id: string }) {
  const [sources, setSources] = useState<ResearchSource[]>([]);
  useEffect(() => {
    if (isMock()) return;
    let alive = true;
    researchApi.last(id).then((r) => { if (alive) setSources(r.result?.sources ?? []); }).catch(() => undefined);
    return () => { alive = false; };
  }, [id]);
  if (!sources.length) return null;
  return <SourcesList sources={sources} title="Where this course comes from" />;
}

export function ShareButton({ id, title }: { id: string; title: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="btn" onClick={() => setOpen(true)}>Share</button>
      {open && <ShareDialog spaceId={id} title={title} api={sharingApi} onClose={() => setOpen(false)} />}
    </>
  );
}

/** A failed build in plain words, with what to do and a Try again button. */
export function friendlyError(raw: string): { title: string; fix: string; offline: boolean } {
  if (/ollama|runtime|11434|connection|reach/i.test(raw)) return { title: "The local AI isn't running", fix: "Open the Ollama app (or run ollama serve), then try again.", offline: true };
  if (/memory|out of memory|oom/i.test(raw)) return { title: "This computer ran out of memory", fix: "Close other apps, or pick Lightest in the learning style, then try again.", offline: false };
  if (/model.*(not found|missing)|pull/i.test(raw)) return { title: "A model is missing", fix: "Install one from Installs, then try again.", offline: false };
  return { title: "Building stopped", fix: "Try again; if it keeps stopping, tell the Creator what you want.", offline: false };
}

export function BuildFailed({ id, message }: { id: string; message: string }) {
  const { refresh, openCreator } = useShell();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const f = friendlyError(message);
  const retry = async () => {
    setBusy(true); setErr("");
    try { await mapi.retryBuild(id); await refresh(); }
    catch (e) { setErr(errText(e, "Still not working. Check the fix above, then try again.")); }
    finally { setBusy(false); }
  };
  return (
    <div className="la-fail" role="alert">
      <span className="la-fail-ic" aria-hidden="true">!</span>
      <div className="la-fail-body">
        <b>{f.title}</b>
        <p>{f.fix}</p>
        <div className="la-fail-acts">
          <button type="button" className="pri" disabled={busy} onClick={retry}>{busy ? "Trying…" : "Try again"}</button>
          {f.offline ? <a className="la-btn" href="/installs">Installs</a> : <button type="button" onClick={() => openCreator()}>Ask the Creator</button>}
        </div>
        {err && <p className="la-fail-err">{err}</p>}
        <details className="la-fail-more"><summary>Details</summary><code>{message}</code></details>
      </div>
    </div>
  );
}
