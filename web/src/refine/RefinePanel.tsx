// "Improve in the background" (dashboard): on/off, mode, memory to keep free, a live status line, the models the
// memory allows now, and the last improvements (accepted and rejected, with the reason). docs/MODULE_SYSTEM.md §9.
import { useCallback, useEffect, useId, useState } from "react";
import { paths } from "../module/router";
import { refineApi, type Improvement, type RefineApi, type RefineMode, type RefineStatus } from "./api";
import { ago, memoryLine, modelsLine, statusLine } from "./text";
import "./refine.css";

const MODES: { id: RefineMode; label: string; help: string }[] = [
  { id: "light", label: "Light", help: "Only when your computer is idle, with small models." },
  { id: "balanced", label: "Balanced", help: "The strongest model that fits in free memory, up to about 32B." },
  { id: "thorough", label: "Thorough", help: "Allows the biggest models that fit, including slow reasoning models." },
];
const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function RefinePanel({ moduleId, api = refineApi, pollMs = 4000, limit = 8 }: {
  moduleId: string; api?: RefineApi; pollMs?: number; limit?: number;
}) {
  const [st, setSt] = useState<RefineStatus | null>(null);
  const [items, setItems] = useState<Improvement[] | null>(null);
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);
  const [more, setMore] = useState(false);
  const id = useId();

  const load = useCallback(async () => {
    try {
      const [s, imp] = await Promise.all([api.status(), api.improvements(moduleId)]);
      setSt(s); setItems(imp.items); setErr("");
    } catch (e) { setErr(errText(e)); }
  }, [api, moduleId]);
  useEffect(() => {
    load();
    if (pollMs <= 0) return;
    const t = setInterval(() => { if (typeof document === "undefined" || !document.hidden) load(); }, pollMs);
    return () => clearInterval(t);
  }, [load, pollMs]);

  const save = async (patch: Partial<RefineStatus>) => {
    setSaving(true);
    try {
      const s = await api.saveSettings({ enabled: patch.enabled, mode: patch.mode, keep_free_gb: patch.keep_free_gb });
      setSt((o) => (o ? { ...o, ...s } : o));
      load();
    } catch (e) { setErr(`Not saved: ${errText(e)}`); }
    finally { setSaving(false); }
  };

  const shown = (items ?? []).slice(0, limit);
  const state = st?.enabled === false ? "off" : st?.state ?? "starting";
  return (
    <div className="panel rf-panel" aria-labelledby={`${id}-h`}>
      <div className="rf-phead">
        <h3 id={`${id}-h`}>Improve in the background</h3>
        <label className="rf-switch">
          <input type="checkbox" checked={!!st?.enabled} disabled={!st || saving} onChange={(e) => save({ enabled: e.target.checked })} />
          <span>{st?.enabled ? "On" : "Off"}</span>
        </label>
      </div>
      <p className="small rf-why">While you're away, a local model rewrites weak sections. A second model compares versions blind; only clear improvements are kept, and you can always go back.</p>
      <p className="rf-status" data-state={state} role="status" aria-live="polite">
        <span className="rf-dot" aria-hidden="true" />{statusLine(st)}
      </p>
      {err ? <p className="small" role="alert">{err}</p> : null}
      {st ? (
        <div className="rf-settings">
          <fieldset disabled={saving || !st.enabled}>
            <legend className="small">Mode</legend>
            <div className="rf-modes">
              {MODES.map((m) => (
                <label key={m.id} className="rf-mode" data-on={st.mode === m.id}>
                  <input type="radio" name={`${id}-mode`} value={m.id} checked={st.mode === m.id} onChange={() => save({ mode: m.id })} />
                  <b>{m.label}</b><span className="small mute">{m.help}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="row rf-mem">
            <label className="small" htmlFor={`${id}-free`}>Memory to keep free for your other apps</label>
            <input id={`${id}-free`} type="number" min={1} max={256} step={1} value={st.keep_free_gb} disabled={saving || !st.enabled}
              onChange={(e) => { const v = Number(e.target.value); if (v >= 1 && v <= 256) setSt({ ...st, keep_free_gb: v }); }}
              onBlur={() => save({ keep_free_gb: st.keep_free_gb })} />
            <span className="small">GB</span>
          </div>
          <p className="small mute rf-memline">{memoryLine(st)}</p>
          <button type="button" className="rf-link small" aria-expanded={more} onClick={() => setMore((o) => !o)}>{more ? "Hide the details" : "Advanced: which models"}</button>
          {more ? (
            <ul className="small rf-whylist">
              <li>{modelsLine(st)}</li>
              {st.why.map((w, i) => <li key={i}>{w}</li>)}
              {st.installed.length ? <li>Installed: {st.installed.map((m) => `${m.name} (needs about ${m.need_gb} GB${m.loaded ? ", loaded" : ""}${m.fits ? "" : ", does not fit now"})`).join("; ")}</li> : null}
            </ul>
          ) : null}
        </div>
      ) : null}
      <h4 className="rf-h4">Improvements</h4>
      {items === null ? <p className="small mute">Loading…</p> : shown.length === 0 ? (
        <p className="small mute">Nothing yet. Sections you rate Shaky or Lost go first.</p>
      ) : (
        <ul className="rf-list">
          {shown.map((it, i) => (
            <li key={i} data-ok={it.accepted}>
              <span className="rf-mark" aria-hidden="true">{it.accepted ? "✓" : "–"}</span>
              <span className="rf-item">
                <a href={paths.unit(moduleId, it.unit_id, it.section_id)}>{it.heading}</a>
                <span className="small mute"> · {it.unit_title} · {ago(it.created_at)}</span>
                <span className="small rf-what">{it.kind === "restore" ? "You went back to an earlier version."
                  : it.accepted ? `${it.label}: ${it.summary}` : `${it.label} tried, kept as it was: ${it.reason}`}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
