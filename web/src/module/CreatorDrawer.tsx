// The creator drawer: chat with the module builder to change the module (units, level, code language, goals).
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import type { Message } from "../lib/api";
import type { Module } from "../lib/module";
import { errText, mapi } from "./client";
import { Md } from "./context";

interface Item { id: string; kind: "me" | "bot" | "action" | "confirm"; text: string; error?: string; streaming?: boolean;
  token?: string; detail?: string; state?: "ask" | "busy" | "done" | "cancelled" }

const ACTION_TEXT: Record<string, string> = {
  add_unit: "Added a unit", remove_unit: "Removed a unit", regenerate_unit: "Rewriting a unit", update_unit: "Changed a unit",
  add_goal: "Added a goal", update_goal: "Changed a goal", remove_goal: "Removed a goal", set_pref: "Changed a preference", reorder_units: "Reordered the units",
};

export function suggestions(m: Module | null): string[] {
  if (!m) return [];
  const u2 = [...m.units].sort((a, b) => a.position - b.position)[1];
  const lang = (m.prefs.code_language ?? "").toLowerCase();
  const other = lang === "matlab" ? "Python" : "MATLAB";
  return [
    `Add a unit on ${m.units.length ? "worked exam questions" : "the basics"}`,
    u2 ? `Make unit 2 (${u2.short}) simpler` : "Make the first unit simpler",
    `Use ${other} for code`,
    "Add a goal: exam on 12 Jan",
  ];
}

let k = 0;
const toItem = (m: Message): Item => ({ id: m.id, kind: m.role === "user" ? "me" : "bot", text: m.content });

export function CreatorDrawer({ open, onClose, module, onChanged, prefill }: {
  open: boolean; onClose: () => void; module: Module | null; onChanged: () => void; prefill: string;
}) {
  const id = module?.id ?? "";
  const [items, setItems] = useState<Item[]>([]);
  const [loaded, setLoaded] = useState("");
  const [text, setText] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const abort = useRef<AbortController | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const ta = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!open || !id || loaded === id) return;
    mapi.creatorHistory(id).then((h) => { setItems(h.map(toItem)); setLoaded(id); }).catch((e) => setErr(errText(e, "Couldn't load the conversation.")));
  }, [open, id, loaded]);
  useEffect(() => { if (open) { if (prefill) setText(prefill); setTimeout(() => ta.current?.focus(), 40); } }, [open, prefill]);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }); }, [items, status]);
  useEffect(() => () => abort.current?.abort(), []);

  const send = useCallback(async (q: string) => {
    q = q.trim();
    if (!q || busy || !id) return;
    const bot: Item = { id: `b${++k}`, kind: "bot", text: "", streaming: true };
    setItems((l) => [...l, { id: `u${++k}`, kind: "me", text: q }, bot]);
    setText(""); setBusy(true); setErr(""); setStatus("Thinking about your request");
    const ac = new AbortController(); abort.current = ac;
    const upd = (f: (b: Item) => Item) => setItems((l) => l.map((x) => (x.id === bot.id ? f(x) : x)));
    let changed = false;
    try {
      await mapi.creator(id, q, (e) => {
        if (e.type === "status") setStatus(e.text);
        else if (e.type === "token") { setStatus(""); upd((b) => ({ ...b, text: b.text + e.text })); }
        else if (e.type === "action" && e.action.type === "confirm") {
          const a = e.action;
          setItems((l) => [...l, { id: `c${++k}`, kind: "confirm", text: typeof a.title === "string" ? a.title : "Apply this change?",
            detail: typeof a.detail === "string" ? a.detail : "", token: String(a.token ?? ""), state: "ask" }]);
        } else if (e.type === "action") {
          changed = true;
          const a = e.action;
          const label = ACTION_TEXT[a.type] ?? "Changed the module";
          const what = typeof a.title === "string" ? `: ${a.title}` : "";
          setItems((l) => [...l, { id: `a${++k}`, kind: "action", text: `${label}${what}` }]);
          onChanged();
        } else if (e.type === "done") upd((b) => ({ ...b, text: e.content || b.text, streaming: false }));
        else if (e.type === "error") upd((b) => ({ ...b, error: e.text, streaming: false }));
      }, ac.signal);
    } catch (e2) {
      const stopped = e2 instanceof DOMException && e2.name === "AbortError";
      upd((b) => ({ ...b, error: stopped ? "Stopped." : errText(e2, "The creator could not answer.") }));
    } finally {
      upd((b) => ({ ...b, streaming: false }));
      setBusy(false); setStatus(""); abort.current = null;
      if (changed) onChanged();
    }
  }, [busy, id, onChanged]);

  const decide = useCallback(async (it: Item, yes: boolean) => {
    if (!id || !it.token) return;
    const set = (patch: Partial<Item>) => setItems((l) => l.map((x) => (x.id === it.id ? { ...x, ...patch } : x)));
    set({ state: "busy", error: "" });
    try {
      if (!yes) { await mapi.creatorCancel(id, it.token).catch(() => undefined); set({ state: "cancelled" }); return; }
      const r = await mapi.creatorConfirm(id, it.token);
      set({ state: "done" });
      setItems((l) => [...l, ...r.actions.map((a) => ({ id: `a${++k}`, kind: "action" as const,
        text: `${ACTION_TEXT[a.type] ?? "Changed the module"}${typeof a.title === "string" ? `: ${a.title}` : ""}` }))]);
      onChanged();
    } catch (e) {
      const expired = e instanceof Error && /expired/i.test(e.message);
      set({ state: expired ? "cancelled" : "ask", error: expired ? "This request expired. Ask the creator again." : errText(e, "The change could not be applied.") });
    }
  }, [id, onChanged]);

  const submit = (e: FormEvent) => { e.preventDefault(); send(text); };

  return (
    <aside className="la-drawer noread" hidden={!open} aria-label="Creator" onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}>
      <div className="tt-head">
        <h2>Creator</h2>
        <span className="tt-chip">{module ? `Changing: ${module.title}` : "Changing this module"}</span>
        <button type="button" className="tt-x" onClick={onClose}>Close</button>
      </div>
      <p className="tt-note">Add or remove units, change difficulty or code language, or add a goal. Your progress is kept.</p>
      <div className="tt-log" ref={log} aria-live="polite">
        {err && <p className="tt-stopped" role="alert">{err}</p>}
        {items.map((it) => it.kind === "action" ? <div key={it.id} className="tt-div la-action">{it.text}</div> : it.kind === "confirm" ? (
          <div key={it.id} className="la-confirm" role="group" aria-label="Confirm change">
            <p><strong>{it.text}</strong></p>
            {it.detail && <p className="small">{it.detail}</p>}
            {it.state === "ask" || it.state === "busy" ? (
              <div className="tt-btns">
                <button type="button" className="danger" disabled={it.state === "busy"} onClick={() => decide(it, true)}>Yes, apply</button>
                <button type="button" disabled={it.state === "busy"} onClick={() => decide(it, false)}>Keep it</button>
              </div>
            ) : <p className="small">{it.state === "done" ? "Applied." : "Nothing changed."}</p>}
            {it.error && <p className="tt-stopped" role="alert">{it.error}</p>}
          </div>
        ) : (
          <div key={it.id} className={`tt-msg ${it.kind}`}>
            {it.kind === "me" ? <p>{it.text}</p> : <div className="tt-body">{it.text ? <Md text={it.text} /> : null}</div>}
            {it.error && <p className="tt-stopped" role="alert">{it.error}</p>}
          </div>
        ))}
        {status && <p className="tt-status small" style={{ padding: 0 }}><span className="la-pulse" aria-hidden="true" /> {status}</p>}
      </div>
      <div className="tt-quick" aria-label="Suggestions">
        {suggestions(module).map((s) => <button key={s} type="button" disabled={busy} onClick={() => { setText(s); ta.current?.focus(); }}>{s}</button>)}
      </div>
      <form className="tt-form" onSubmit={submit}>
        <label className="vh" htmlFor="la-cr-q">What should change?</label>
        <textarea id="la-cr-q" ref={ta} rows={2} value={text} placeholder="e.g. Add a unit on policy gradients" onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(text); } }} />
        <div className="tt-btns">
          {busy ? <button type="button" onClick={() => abort.current?.abort()}>Stop</button> : <button type="submit" className="pri" disabled={!text.trim()}>Send</button>}
        </div>
      </form>
    </aside>
  );
}
