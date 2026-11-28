// The learning path: a numbered vertical route with mastery bars, plus a compact SVG skill graph.
import { useState } from "react";
import type { PathItem, Skill } from "./api";
import { useLang } from "./i18n";

const pct = (p: number) => Math.round(Math.max(0, Math.min(1, p)) * 100);
// the bar is the model's estimate, but never above zero when every answer on the skill was wrong
const shown = (s: PathItem) => ((s.asked ?? 0) > 0 && !s.correct ? 0 : s.p);

function Route({ path, onStart }: { path: PathItem[]; onStart: (id: string) => void }) {
  const { t } = useLang();
  const [open, setOpen] = useState(false);
  const known = path.filter((x) => x.status === "known");
  const rest = path.filter((x) => x.status !== "known");
  return (
    <ol className="mb-route">
      {known.length > 0 && (
        <li className="mb-step known-group">
          <button type="button" className="mb-knownbtn" aria-expanded={open} onClick={() => setOpen(!open)}>✓ {known.length} {t("knownN")} <span aria-hidden="true">{open ? "▴" : "▾"}</span></button>
          {open && <ul>{known.map((k) => <li key={k.skill}>{k.title}<em>{pct(k.p)}%</em></li>)}</ul>}
        </li>
      )}
      {rest.map((s, i) => (
        <li key={s.skill} className="mb-step" data-status={s.status}>
          <span className="mb-num">{i + 1}</span>
          <div className="mb-stepbody">
            <b>{s.title}</b>
            <div className="mb-mastery" role="meter" aria-label={t("mastery")} aria-valuenow={pct(shown(s))} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${pct(shown(s))}%` }} /></div>
            <small className="mb-score">{s.asked ? `${s.correct}/${s.asked} ${t("correctOf")}` : t("notTested")}{s.status !== "known" && pct(shown(s)) < 50 ? ` · ${t("notYet")}` : ""}</small>
          </div>
          {s.status === "next" ? <button type="button" className="la-btn pri" onClick={() => onStart(s.skill)}>{t("start")}</button> : null}
        </li>
      ))}
      {rest.length === 0 && <li className="mb-dim">{t("allKnown")}</li>}
    </ol>
  );
}

/** Layered layout by prerequisite depth. */
function SkillGraph({ skills, path, onStart }: { skills: Skill[]; path: PathItem[]; onStart: (id: string) => void }) {
  const byId = new Map(skills.map((s) => [s.id, s]));
  const depth = new Map<string, number>();
  const d = (id: string): number => { if (depth.has(id)) return depth.get(id)!; depth.set(id, 0); const s = byId.get(id); const v = s && s.prereqs.length ? 1 + Math.max(...s.prereqs.map(d)) : 0; depth.set(id, v); return v; };
  skills.forEach((s) => d(s.id));
  const cols = Math.max(0, ...depth.values()) + 1;
  const layers: string[][] = Array.from({ length: cols }, () => []);
  skills.forEach((s) => layers[depth.get(s.id)!].push(s.id));
  const rows = Math.max(1, ...layers.map((l) => l.length));
  const W = 720, H = Math.max(240, rows * 62 + 40), pos = new Map<string, [number, number]>();
  layers.forEach((l, c) => l.forEach((id, r) => pos.set(id, [50 + c * ((W - 100) / Math.max(1, cols - 1)), (H / (l.length + 1)) * (r + 1)])));
  const st = new Map(path.map((p) => [p.skill, p]));
  return (
    <svg className="mb-graph" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Skill graph">
      {skills.flatMap((s) => s.prereqs.map((p) => { const a = pos.get(p), b = pos.get(s.id); return a && b ? <line key={p + s.id} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} className="mb-edge" /> : null; }))}
      {skills.map((s) => {
        const [x, y] = pos.get(s.id)!, it = st.get(s.id), p = it?.p ?? 0;
        return (
          <g key={s.id} className="mb-node" data-status={it?.status ?? "later"} onClick={() => onStart(s.id)} tabIndex={0} role="button" aria-label={`${s.title} ${pct(p)}%`} onKeyDown={(e) => e.key === "Enter" && onStart(s.id)}>
            <circle cx={x} cy={y} r={15} className="mb-ring" />
            <circle cx={x} cy={y} r={15 * Math.sqrt(p)} className="mb-fill" />
            <text x={x} y={y + 30} textAnchor="middle">{s.title}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function PathView({ path, skills, onStart, onRedo }: { path: PathItem[]; skills: Skill[]; onStart: (id: string) => void; onRedo: () => void }) {
  const { t } = useLang();
  const [view, setView] = useState<"route" | "map">("route");
  return (
    <section className="mb-path">
      <div className="mb-pathhead">
        <h1>{t("yourPath")}</h1>
        <div className="st-row mb-seg" role="radiogroup" aria-label={t("yourPath")}>
          <button type="button" role="radio" aria-checked={view === "route"} onClick={() => setView("route")}>{t("routeView")}</button>
          <button type="button" role="radio" aria-checked={view === "map"} onClick={() => setView("map")}>{t("mapView")}</button>
        </div>
      </div>
      {view === "route" ? <Route path={path} onStart={onStart} /> : <SkillGraph skills={skills} path={path} onStart={onStart} />}
      <p><button type="button" onClick={onRedo}>{t("redo")}</button></p>
    </section>
  );
}
