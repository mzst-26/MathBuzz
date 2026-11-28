// Materials: upload, status, summaries, retry and remove (existing documents API), and which units each file feeds.
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import type { Doc, SystemInfo } from "../lib/api";
import type { Graph } from "../lib/module";
import { docsApi, errText, mapi } from "./client";
import { Listen, useShell } from "./context";
import { Loading } from "./Dashboard";
import { pct } from "./format";
import { paths } from "./router";

const size = (n: number) => (n < 1024 ? `${n} B` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`);

export function MaterialsRoute() {
  const { module, moduleId, refresh } = useShell();
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [graph, setGraph] = useState<Graph | null>(null);
  const [sys, setSys] = useState<SystemInfo | null>(null);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const pick = useRef<HTMLInputElement>(null);
  const head = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try { setDocs(await docsApi.documents(moduleId)); } catch (e) { setMsg(errText(e, "Couldn't list your files.")); setDocs((d) => d ?? []); }
  }, [moduleId]);
  useEffect(() => { load(); docsApi.system().then(setSys).catch(() => setSys(null)); mapi.graph(moduleId).then(setGraph).catch(() => setGraph(null)); }, [load, moduleId]);
  const working = !!docs?.some((d) => d.status === "queued" || d.status === "processing");
  useEffect(() => {
    if (!working) return;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [working, load]);
  const was = useRef(false);
  useEffect(() => { if (was.current && !working) { refresh(); mapi.graph(moduleId).then(setGraph).catch(() => { /* keep */ }); } was.current = working; }, [working, refresh, moduleId]);

  const upload = async (files: FileList | File[] | null) => {
    if (!files || !files.length) return;
    setBusy(true); setMsg("");
    try {
      const res = await docsApi.upload(moduleId, Array.from(files));
      const bad = res.filter((r) => !r.ok);
      const dup = res.filter((r) => r.duplicate);
      setMsg(bad.length ? bad.map((r) => `${r.filename}: ${r.error ?? "not accepted"}`).join(" · ") : dup.length ? `${dup.map((d) => d.filename).join(", ")} ${dup.length > 1 ? "were" : "was"} already here.` : "");
      await load();
    } catch (e) { setMsg(errText(e, "Upload failed.")); } finally { setBusy(false); }
  };
  const drop = (e: DragEvent) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); };
  const remove = async (d: Doc) => {
    if (!confirm(`Remove ${d.filename}? Units already written from it keep their text.`)) return;
    try { await docsApi.deleteDocument(d.id); await load(); refresh(); } catch (e) { setMsg(errText(e)); }
  };
  const retry = async (d: Doc) => { try { await docsApi.retryDocument(d.id); await load(); } catch (e) { setMsg(errText(e)); } };

  if (!module) return <Loading />;
  const feeds = (docId: string) => (graph?.documents.find((x) => x.id === docId)?.unit_ids ?? [])
    .map((u) => module.units.find((x) => x.id === u)).filter((u): u is NonNullable<typeof u> => !!u);

  return (
    <main id="main">
      <div className="page-head" ref={head}><div className="wrap">
        <h1>Materials</h1>
        <p className="lead">The files this module is built from. Anything not in them is marked “beyond your materials”.</p>
        <Listen target={() => head.current} />
      </div></div>
      <section className="sec" id="add" data-title="Add files"><div className="wrap">
        <div className={`la-dropzone${drag ? " drag" : ""}`} onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={drop}>
          <p style={{ margin: 0 }}><b>Drop files here</b> or</p>
          <input ref={pick} type="file" multiple hidden accept={sys?.accepts.join(",")} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
          <button type="button" className="pri" disabled={busy} onClick={() => pick.current?.click()}>{busy ? "Uploading…" : "Choose files"}</button>
          <span className="small mute">{sys ? `${sys.accepts.join(" ").replace(/\./g, "")} · up to ${sys.max_upload_mb} MB each` : "Slides, notes, papers, briefs"}</span>
        </div>
        {msg && <p className="note" role="status">{msg}</p>}
      </div></section>
      <section className="sec" id="files" data-title="Your files"><div className="wrap">
        <div className="sec-head"><h2>Your files</h2></div>
        {docs === null ? <p className="small mute">Loading…</p> : docs.length === 0 ? <p>No files yet, so every unit is marked “beyond your materials”.</p> : (
          <div className="la-docs">
            {docs.map((d) => {
              const f = feeds(d.id);
              return (
                <div key={d.id} className="panel la-doc">
                  <div className="la-doc-h">
                    <div style={{ flex: 1 }}>
                      <h3>{d.title || d.filename}</h3>
                      <p className="small mute" style={{ margin: 0 }}>{d.filename} · {size(d.size)}{d.pages ? ` · ${d.pages} pages` : ""}</p>
                    </div>
                    <span className={`la-chip ${d.status}`}>{d.status === "ready" ? "ready" : d.status === "failed" ? "failed" : d.status === "queued" ? "queued" : "reading"}</span>
                  </div>
                  {(d.status === "processing" || d.status === "queued") && (
                    <><div className="bar la-gen"><i style={{ width: `${pct(d.job?.progress ?? 0.03)}%` }} /></div><p className="small mute" style={{ margin: 0 }}>{d.job?.message || "Waiting"}</p></>
                  )}
                  {d.status === "failed" && <p className="warn">{d.error || "This file couldn't be read."}</p>}
                  {d.summary && <p className="small">{d.summary}</p>}
                  {f.length > 0 && <p className="small">Feeds: {f.map((u, i) => <span key={u.id}>{i > 0 && " · "}<a href={paths.unit(module.id, u.id)}>{u.short}</a></span>)}</p>}
                  <div className="row" style={{ marginBottom: 0 }}>
                    {d.status === "ready" && <a className="la-btn" href={docsApi.fileUrl(d.id)} target="_blank" rel="noopener noreferrer">Open</a>}
                    {d.status === "failed" && <button type="button" onClick={() => retry(d)}>Try again</button>}
                    <button type="button" className="la-danger" onClick={() => remove(d)}>Remove</button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div></section>
    </main>
  );
}
