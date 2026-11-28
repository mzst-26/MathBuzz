//The dashboard header badge "Assistant: Maths tutor · change", the picker it opens and a hook for other panels.
import { useCallback, useEffect, useState } from "react";
import { assistantsApi, type AssistantsApi, type ModuleAssistant } from "./api";
import { AssistantCard } from "./AssistantCard";
import { AssistantPicker } from "./AssistantPicker";
import { badgeText, whyLine } from "./text";
import "./assistants.css";

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

//the assistant of a module, reloaded on demand (the tutor dock can read quick_actions from it)
export function useModuleAssistant(moduleId: string, api: AssistantsApi = assistantsApi) {
  const [assistant, setAssistant] = useState<ModuleAssistant | null>(null);
  const [error, setError] = useState("");
  const reload = useCallback(async () => {
    try { setAssistant(await api.get(moduleId)); setError(""); } catch (e) { setError(errText(e)); }
  }, [api, moduleId]);
  useEffect(() => { reload(); }, [reload]);
  return { assistant, setAssistant, error, reload };
}

export function AssistantBadge({ moduleId, api = assistantsApi, onChange }: {
  moduleId: string; api?: AssistantsApi; onChange?: (a: ModuleAssistant) => void;
}) {
  const { assistant, setAssistant, error } = useModuleAssistant(moduleId, api);
  const [open, setOpen] = useState(false);
  if (error) return <span className="as-badge as-off" title={error}>Assistant unavailable</span>;
  return (
    <span className="as-badge" title={assistant ? whyLine(assistant) : undefined}>
      <span>Assistant: <b>{badgeText(assistant)}</b></span>
      <span aria-hidden="true"> · </span>
      <button type="button" className="as-link" disabled={!assistant} onClick={() => setOpen(true)}
        aria-haspopup="dialog">change</button>
      {open && assistant && (
        <AssistantPicker current={assistant} api={api} onClose={() => setOpen(false)}
          onSaved={(a) => { setAssistant(a); onChange?.(a); }} />
      )}
    </span>
  );
}

//the panel that explains the module's assistants: primary, collaborating specialist and exam coach
export function AssistantPanel({ assistant }: { assistant: ModuleAssistant }) {
  return (
    <div className="panel as-panel">
      <h3>Your assistant</h3>
      <p className="small as-why">{whyLine(assistant)}</p>
      <div className="as-cards">
        <AssistantCard card={assistant.card} role="Main" />
        {assistant.secondary_card && <AssistantCard card={assistant.secondary_card} role="Collaborating specialist" compact />}
        {assistant.overlay_card && <AssistantCard card={assistant.overlay_card} role="Exam coach" compact />}
      </div>
    </div>
  );
}
