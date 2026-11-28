//The picker dialog: choose the maths specialist, a collaborating one, and whether the exam coach joins.
import { useEffect, useId, useRef, useState } from "react";
import type { AssistantCardData, AssistantsApi, ModuleAssistant } from "./api";
import { AssistantCard } from "./AssistantCard";
import { choiceOf, modelLine, pickerStateOf, rolesText, whyLine, type PickerState } from "./text";

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function AssistantPicker({ current, api, onSaved, onClose }: {
  current: ModuleAssistant; api: AssistantsApi; onSaved: (a: ModuleAssistant) => void; onClose: () => void;
}) {
  const [cards, setCards] = useState<AssistantCardData[] | null>(null);
  const [state, setState] = useState<PickerState>(() => pickerStateOf(current));
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const id = useId();

  useEffect(() => {
    let live = true;
    api.list().then((r) => { if (live) setCards(r.assistants); }).catch((e) => { if (live) setErr(errText(e)); });
    return () => { live = false; };
  }, [api]);
  useEffect(() => { box.current?.focus(); }, []);

  const subjects = (cards ?? []).filter((c) => c.kind !== "overlay" && !c.automatic);
  const seconds = subjects.filter((c) => c.kind === "subject" && c.id !== state.profile);
  const shownId = state.profile === "auto" ? current.primary : state.profile;
  const shown = subjects.find((c) => c.id === shownId) ?? current.card;
  const set = (p: Partial<PickerState>) => setState((s) => ({ ...s, ...p }));

  const save = async () => {
    setSaving(true);
    try {
      const a = await api.set(current.module_id, choiceOf(state));
      onSaved(a);
      onClose();
    } catch (e) { setErr(`Not saved: ${errText(e)}`); }
    finally { setSaving(false); }
  };

  return (
    <div className="as-overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="as-dialog" role="dialog" aria-modal="true" aria-labelledby={`${id}-h`} tabIndex={-1} ref={box}
        onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}>
        <div className="as-dhead">
          <h3 id={`${id}-h`}>Choose your maths specialist</h3>
          <button type="button" className="as-x" aria-label="Close" onClick={onClose}>×</button>
        </div>
        <p className="as-why">{whyLine(current)}</p>
        {err && <p className="as-err" role="alert">{err}</p>}
        <div className="as-cols">
          <fieldset className="as-list">
            <legend>Specialist</legend>
            <label className="as-opt">
              <input type="radio" name={`${id}-p`} value="auto" checked={state.profile === "auto"}
                onChange={() => set({ profile: "auto" })} />
              <span><b>Automatic</b> <small>routes each unit to the best specialist (now: {current.card.title})</small></span>
            </label>
            {cards === null && !err && <p className="small">Loading specialists…</p>}
            {subjects.map((c) => (
              <label className="as-opt" key={c.id}>
                <input type="radio" name={`${id}-p`} value={c.id} checked={state.profile === c.id}
                  onChange={() => set({ profile: c.id, secondary: state.secondary === c.id ? "auto" : state.secondary })} />
                <span><b>{c.name}</b> <small>{modelLine(c)}{rolesText(c.modelRoles) ? ` · ${rolesText(c.modelRoles)}` : ""}</small></span>
              </label>
            ))}
          </fieldset>
          <div className="as-side">
            <label className="as-field">
              <span>Collaborating specialist (adds its checks, visuals and tools)</span>
              <select value={state.secondary} onChange={(e) => set({ secondary: e.target.value })}>
                <option value="auto">Automatic</option>
                <option value="none">None</option>
                {seconds.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </label>
            <fieldset className="as-exam">
              <legend>Exam coach</legend>
              {(["auto", "on", "off"] as const).map((v) => (
                <label key={v}>
                  <input type="radio" name={`${id}-e`} value={v} checked={state.exam === v} onChange={() => set({ exam: v })} />
                  {v === "auto" ? "When an exam is near" : v === "on" ? "On" : "Off"}
                </label>
              ))}
            </fieldset>
            <AssistantCard card={shown} compact />
            <p className="small as-note">Sections written from now on use the new assistant.</p>
          </div>
        </div>
        <div className="as-actions">
          <button type="button" onClick={onClose}>Cancel</button>
          <button type="button" className="primary" disabled={saving} onClick={save}>{saving ? "Saving…" : "Save"}</button>
        </div>
      </div>
    </div>
  );
}
