// Expandable "Built by N maths specialists" panel for the module dashboard and unit pages. Renders nothing until the backend
// has the endpoint (404) or has no specialists. Polls every 5 s while the module has running jobs.
import { useEffect, useId, useState } from "react";
import { api, req } from "../../lib/api";
import { anyRunning, describe, fallbackModels, forUnit, groupByUnit, summaryText, type SpecialistsData } from "./model";
import "./specialists.css";

export const POLL_MS = 5000;
export interface SpecialistsApi {
  get: (spaceId: string) => Promise<SpecialistsData>;
  running: (spaceId: string) => Promise<boolean>;
}
export const specialistsApi: SpecialistsApi = {
  get: (id) => req<SpecialistsData>("GET", `/spaces/${id}/specialists`),
  running: async (id) => anyRunning(await api.jobs(id)),
};

export function useSpecialists(spaceId: string, client: SpecialistsApi = specialistsApi) {
  const [data, setData] = useState<SpecialistsData | null>(null);
  useEffect(() => {
    let alive = true;
    let t: ReturnType<typeof setTimeout> | undefined;
    const run = async () => {
      let again = false;
      try {
        const d = await client.get(spaceId);
        if (!alive) return;
        setData(d);
        again = await client.running(spaceId).catch(() => false);
      } catch { if (alive) setData(null); /* 404 until built: render nothing */ }
      if (alive && again) t = setTimeout(run, POLL_MS);
    };
    run();
    return () => { alive = false; if (t) clearTimeout(t); };
  }, [spaceId, client]);
  return data;
}

export function SpecialistsPanel({ moduleId, unitId, client }: { moduleId: string; unitId?: string; client?: SpecialistsApi }) {
  const data = useSpecialists(moduleId, client);
  const [open, setOpen] = useState(false);
  const id = useId();
  if (!data || data.specialists.length === 0) return null;
  const events = unitId ? forUnit(data.events, unitId) : data.events;
  const groups = groupByUnit(events);
  const fb = fallbackModels(data);
  return (
    <div className="sp-panel">
      <button type="button" className="sp-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
        <span>{summaryText(data.specialists)}</span><span aria-hidden="true" className="sp-caret">{open ? "▴" : "▾"}</span>
      </button>
      {open && (
        <div id={id} className="sp-body">
          <ul className="sp-chips" aria-label="Specialists">
            {data.specialists.map((s) => (
              <li key={s.id} className="sp-chip"><b>{s.name}</b> <code>{s.model}</code>
                <em className={s.installed ? "sp-tiny" : "sp-fb"}>{s.installed ? "tiny model" : "fallback"}</em></li>
            ))}
            {fb.map((m) => <li key={m} className="sp-chip"><code>{m}</code><em className="sp-fb">fallback</em></li>)}
          </ul>
          {groups.length === 0 ? <p className="small mute">No specialist work recorded{unitId ? " for this unit" : ""} yet.</p> : groups.map((g) => (
            <section key={g.unitId} className="sp-group">
              {!unitId && <h4>{g.title}</h4>}
              <ol className="sp-line">
                {g.events.map((e, i) => (
                  <li key={i} data-outcome={e.outcome}>
                    {i > 0 && <span className="sp-arrow" aria-label="then">→ </span>}{describe(e)}
                    {(e.count ?? 1) > 1 && <span className="small mute"> ×{e.count}</span>}
                  </li>
                ))}
              </ol>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
