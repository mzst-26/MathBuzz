// The Memory view: "the tutor learns by remembering, not retraining" (Study Hub "Memory" tab).
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { errText } from "../module/client";
import { tutorApi, type MemItem, type MemKind, type MemoryList } from "./api";

const KINDS: [MemKind, string][] = [["preference", "Preference"], ["fact-about-me", "About me"], ["note", "Note"], ["misconception", "Misconception"]];
const SOURCE: Record<string, string> = { feedback: "from your ratings", "learner-model": "from My learning", check: "from an explanation check" };

const metaLine = (it: MemItem, page: string) => [
  it.step ? `step "${it.step}"` : it.page && it.page === page ? "this unit" : it.page ? "another unit" : "",
  SOURCE[it.source] ?? "added by you",
  it.shared ? "all modules" : "",
  it.used ? `used ${it.used}×` : "",
].filter(Boolean).join(" · ");

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function MemRow({ it, spaceId, page, onChanged }: { it: MemItem; spaceId: string; page: string; onChanged: () => void }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(it.text);
  const ta = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { if (editing) ta.current?.focus(); }, [editing]);
  const act = async (f: () => Promise<unknown>) => { try { await f(); } finally { onChanged(); } };
  return (
    <li className="tt-mem" data-id={it.id}>
      <div className="tt-memtop">
        <span className="tt-kind">{it.label}</span>
        {editing ? (
          <div className="tt-memedit">
            <label className="vh" htmlFor={`tt-memed-${it.id}`}>Edit memory</label>
            <textarea id={`tt-memed-${it.id}`} ref={ta} rows={2} maxLength={300} value={draft} onChange={(e) => setDraft(e.target.value)} />
            <span>
              <button type="button" onClick={() => act(async () => { if (draft.trim()) await tutorApi.changeMemory(spaceId, it.id, { text: draft.trim() }); setEditing(false); })}>Save</button>{" "}
              <button type="button" onClick={() => { setDraft(it.text); setEditing(false); }}>Cancel</button>
            </span>
          </div>
        ) : <span className="tt-memtext">{it.text}</span>}
      </div>
      <p className="tt-memmeta">{metaLine(it, page)}</p>
      <div className="tt-memacts" hidden={editing}>
        <button type="button" onClick={() => setEditing(true)}>Edit</button>
        <button type="button" aria-pressed={it.pinned} onClick={() => act(() => tutorApi.changeMemory(spaceId, it.id, { pinned: !it.pinned }))}>{it.pinned ? "Unpin" : "Pin"}</button>
        <button type="button" onClick={() => act(() => tutorApi.deleteMemory(spaceId, it.id))}>Delete</button>
      </div>
    </li>
  );
}

export function MemoryView({ spaceId, active, page, step, refreshKey }: { spaceId: string; active: boolean; page: string; step: string; refreshKey: number }) {
  const [data, setData] = useState<MemoryList | null>(null);
  const [q, setQ] = useState("");
  const [kind, setKind] = useState<MemKind>("preference");
  const [text, setText] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try { setData(await tutorApi.memory(spaceId, q.trim())); setError(""); } catch (e) { setError(errText(e, "The memory could not be loaded.")); }
  }, [spaceId, q]);
  useEffect(() => { if (active) void load(); }, [active, load, refreshKey]);

  const add = async (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    const scoped = kind === "note" || kind === "misconception";
    try { await tutorApi.addMemory(spaceId, kind, text.trim(), scoped ? page : "", scoped ? step : ""); setText(""); }
    catch (err) { setError(errText(err, "That could not be saved.")); }
    await load();
  };
  const n = data?.count ?? 0;
  return (
    <>
      <form className="tt-memadd" onSubmit={add}>
        <label className="vh" htmlFor="tt-memkind">Kind of memory</label>
        <select id="tt-memkind" value={kind} onChange={(e) => setKind(e.target.value as MemKind)}>
          {KINDS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
        <label className="vh" htmlFor="tt-memtext">New memory</label>
        <input id="tt-memtext" type="text" maxLength={300} autoComplete="off" placeholder="e.g. I prefer short answers" value={text} onChange={(e) => setText(e.target.value)} />
        <button type="submit">Add</button>
      </form>
      {n > 5 && <>
      <label className="vh" htmlFor="tt-memsearch">Search memory</label>
      <input id="tt-memsearch" type="search" autoComplete="off" placeholder="Search memory" value={q} onChange={(e) => setQ(e.target.value)} />
      </>}
      {error && <p className="small" role="alert">{error}</p>}
      {n > 0 && <p className="small tt-memcount" title={`Up to ${data?.cap ?? 500}; the least used unpinned ones go first.`}>{n} {n === 1 ? "memory" : "memories"}{q.trim() && data ? `, ${data.matches} match` : ""}</p>}
      <ul className="tt-memlist">
        {data && !data.items.length && <li className="tt-memempty">{q.trim() ? "Nothing matches." : "Nothing yet. Press “Remember this” under an answer."}</li>}
        {data?.items.map((it) => <MemRow key={`${it.id}:${it.text}:${it.pinned}`} it={it} spaceId={spaceId} page={page} onChanged={load} />)}
      </ul>
      {!!data?.learner.length && (
        <div className="tt-learn">
          <p className="small mute" style={{ margin: "10px 0 0" }}>Also used, from My learning:</p>
          <ul>{data.learner.map((l, i) => <li key={i}>{l}</li>)}</ul>
        </div>
      )}
      {n > 0 && <div className="tt-memtools">
        <button type="button" onClick={async () => { try { download("tutor-memory.json", JSON.stringify(await tutorApi.exportMemory(spaceId), null, 2)); } catch (e) { setError(errText(e, "The export failed.")); } }}>Export as JSON</button>
        <button type="button" className="tt-forget" onClick={() => setConfirm(true)}>Forget everything</button>
      </div>}
      <div className="tt-confirm" role="alertdialog" aria-label="Confirm forgetting everything" hidden={!confirm}>
        <span>Delete every memory? This cannot be undone.</span>
        <button type="button" className="tt-yes" onClick={async () => { setConfirm(false); await tutorApi.forgetMemory(spaceId); await load(); }}>Yes, forget everything</button>
        <button type="button" onClick={() => setConfirm(false)}>Cancel</button>
      </div>
    </>
  );
}
