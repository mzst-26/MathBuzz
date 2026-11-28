// The Models view: which tutor model helps more (Study Hub "Models" tab). Scores come from GET /tutor/board.
import { useCallback, useEffect, useState } from "react";
import { errText } from "../module/client";
import { tutorApi, type Board } from "./api";
import { InstallButton } from "../install";
import { labels, persona, shortName, SPECIALISTS } from "./personas";

const pct = (v: number) => `${Math.round(v * 100)}%`;
export const HOW_SCORES = "Helpful = (👍 + 2) ÷ (ratings + 4): a prior of 2 helpful and 2 not helpful, so a few ratings cannot make a model look perfect or useless. Compare = share of votes won (ties count half) and a Bradley–Terry rating (1000 = average). Score = Helpful, averaged with the chance of beating an average model once it has 5 or more Compare votes. Speed = median tokens per second on this computer.";

/** Shown when the tab opens (and after a reset); `pinned` is the model chosen in the menu ("" = Auto). */
export function ModelsView({ pinned, active, refreshKey }: { pinned: string; active: boolean; refreshKey: number }) {
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try { setBoard(await tutorApi.board(pinned)); setError(""); } catch (e) { setError(errText(e, "The scores could not be loaded.")); }
  }, [pinned]);
  useEffect(() => { if (active) void load(); }, [active, load, refreshKey]);

  if (error) return <p className="small" role="alert">{error}</p>;
  if (!board) return <p className="small mute">Loading the scores…</p>;
  if (!board.models.length) return (
    <div className="small">
      <p>No tutors installed yet.</p>
      <InstallButton id="model:qwen3.5:9b" />
      <InstallButton id="model:qwen3.5:4b" />
    </div>
  );
  const have = new Set(board.models.map((m) => m.id));
  const names = labels(board.models.map((m) => m.id));
  const addable = SPECIALISTS.filter((t) => !have.has(t));
  return (
    <>
      <ul className="tt-models" aria-label="Tutors on this computer">
        {board.models.map((m) => {
          const p = persona(m.id);
          return (
            <li key={m.id} className="tt-mcard" data-model={m.id} data-kind={p.kind} title={m.name}>
              <div className="tt-mtop">
                <b>{names.get(m.id)}</b><span className="tt-short">{shortName(m.id)}</span>
                {m.in_use && <span className="tt-tag">in use</span>}
                {m.auto_pick && !m.in_use && <span className="tt-tag">auto</span>}
                <span className="tt-mem" title="RAM this computer needs to run it"><MemChip />{p.memGb} GB RAM</span>
              </div>
              <p className="tt-muse">{p.use}</p>
              <div className="tt-meter" role="meter" aria-label={`${p.label} score`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(m.score * 100)}><i style={{ width: pct(m.score) }} /></div>
              <p className="tt-mstat">{m.n ? <>👍 {m.up}/{m.n}</> : "Not rated"}{m.games && m.win_rate !== null ? <> · wins {pct(m.win_rate)}</> : null}{m.speed ? <> · {Math.round(m.speed)} tok/s</> : null}</p>
            </li>
          );
        })}
      </ul>
      {addable.length > 0 && (
        <details className="tt-addspec">
          <summary>Add a specialist tutor</summary>
          <ul className="tt-models">{addable.map((t) => { const p = persona(t); return (
            <li key={t} className="tt-mcard" data-kind={p.kind}>
              <div className="tt-mtop"><b>{p.label}</b><span className="tt-mem" title="RAM this computer needs to run it"><MemChip />{p.memGb} GB RAM</span></div>
              <p className="tt-muse">{p.use}</p>
              <InstallButton id={`model:${t}`} hideSize />
            </li>); })}</ul>
        </details>
      )}
      {board.adjustments.map((a) => (
        <div key={a.model} className="tt-adapt" data-model={a.model}>
          <b>{names.get(a.model) ?? persona(a.model).label}: </b>
          <span>{a.rules.map((r) => `${r.action} (${r.label} × ${r.n})`).join("; ")}</span>
          <button type="button" className="tt-reset" aria-label={`Reset the adjustments for ${persona(a.model).label}`}
            onClick={async (e) => { e.currentTarget.disabled = true; try { await tutorApi.resetAdapt(a.model); } finally { await load(); } }}>Reset</button>
        </div>
      ))}
      <details className="tt-how"><summary>How scores work</summary><p className="small">{HOW_SCORES}</p></details>
    </>
  );
}

function MemChip() {
  return <svg className="tt-memic" width="12" height="12" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="3" y="3" width="10" height="10" rx="1.5" /><path d="M6 1v2M10 1v2M6 13v2M10 13v2M1 6h2M1 10h2M13 6h2M13 10h2" /></svg>;
}
