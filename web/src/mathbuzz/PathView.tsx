// The learning path: a numbered vertical route with mastery bars, plus a compact SVG skill graph.
import { useState } from "react";
import { navigate, paths } from "../module/router";
import { exportProgress, mb, type PathItem, type Skill } from "./api";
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
function wrapLabel(title: string, max = 14): string[] {
  const words = title.split(" ");
  const lines: string[] = [];
  let cur = "";
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (next.length > max && cur) { lines.push(cur); cur = w; } else cur = next;
  }
  if (cur) lines.push(cur);
  // at most two lines: anything beyond the second is folded into it so no text is dropped
  return lines.length <= 2 ? lines : [lines[0], lines.slice(1).join(" ")];
}

function SkillGraph({ skills, path, onStart }: { skills: Skill[]; path: PathItem[]; onStart: (id: string) => void }) {
  const byId = new Map(skills.map((s) => [s.id, s]));
  const depth = new Map<string, number>();
  const d = (id: string): number => { if (depth.has(id)) return depth.get(id)!; depth.set(id, 0); const s = byId.get(id); const v = s && s.prereqs.length ? 1 + Math.max(...s.prereqs.map(d)) : 0; depth.set(id, v); return v; };
  skills.forEach((s) => d(s.id));
  const cols = Math.max(0, ...depth.values()) + 1;
  const layers: string[][] = Array.from({ length: cols }, () => []);
  skills.forEach((s) => layers[depth.get(s.id)!].push(s.id));
  const rows = Math.max(1, ...layers.map((l) => l.length));
  // geometry: columns are layers, rows are slots; labels sit under each node (2 lines of 14px)
  const R = 15, colW = 140, rowH = 100, padX = 64, padTop = 40, padBottom = 64;
  const W = padX * 2 + cols * colW, H = padTop + rows * rowH + padBottom;
  const pos = new Map<string, [number, number]>();
  layers.forEach((l, c) => l.forEach((id, r) => pos.set(id, [padX + colW * (c + 0.5), padTop + rowH * (r + 0.5 + (rows - l.length) / 2)])));
  const st = new Map(path.map((p) => [p.skill, p]));
  return (
    <div className="mb-graphwrap">
      <svg className="mb-graph" viewBox={`0 0 ${W} ${H}`} style={{ minWidth: W }} role="img" aria-label="Skill graph">
        {skills.flatMap((s) => s.prereqs.map((p) => {
          const a = pos.get(p), b = pos.get(s.id);
          if (!a || !b) return null;
          // elbow from the prerequisite's right edge to the dependent's left edge; the vertical run sits in the gap after the prerequisite's column, clear of every label
          const vx = a[0] + colW / 2;
          const dd = `M${a[0] + R} ${a[1]} H${vx} V${b[1]} H${b[0] - R}`;
          return <path key={p + s.id} d={dd} className="mb-edge" fill="none" />;
        }))}
        {skills.map((s) => {
          const [x, y] = pos.get(s.id)!, it = st.get(s.id), p = it?.p ?? 0;
          const lines = wrapLabel(s.title);
          return (
            <g key={s.id} className="mb-node" data-status={it?.status ?? "later"} onClick={() => onStart(s.id)} tabIndex={0} role="button" aria-label={`${s.title} ${pct(p)}%`} onKeyDown={(e) => e.key === "Enter" && onStart(s.id)}>
              <circle cx={x} cy={y} r={R} className="mb-ring" />
              <circle cx={x} cy={y} r={R * Math.sqrt(p)} className="mb-fill" />
              <text x={x} y={y + R + 16} textAnchor="middle">
                {lines.map((ln, i) => <tspan key={i} x={x} dy={i === 0 ? 0 : 15}>{ln}</tspan>)}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function PathView({ path, skills, onStart, onRedo }: { path: PathItem[]; skills: Skill[]; onStart: (id: string) => void; onRedo: () => void }) {
  const { t } = useLang();
  const [view, setView] = useState<"route" | "map">("route");
  const [err, setErr] = useState("");
  const download = async () => {
    setErr("");
    try {
      const url = URL.createObjectURL(await exportProgress());
      const a = document.createElement("a");
      a.href = url; a.download = "mathbuzz-progress.json";
      document.body.appendChild(a); a.click(); a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch { setErr(t("progressErr")); }
  };
  const remove = async () => {
    if (!window.confirm(t("deleteConfirm"))) return;
    setErr("");
    try { await mb.deleteProgress(); navigate(paths.mathbuzz()); } catch { setErr(t("progressErr")); }
  };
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
      <p>
        <button type="button" onClick={onRedo}>{t("redo")}</button>{" "}
        <button type="button" className="mb-linkbtn" onClick={download}>{t("exportProgress")}</button>{" "}
        <button type="button" className="mb-linkbtn mb-danger" onClick={remove}>{t("deleteProgress")}</button>
      </p>
      {err && <p className="mb-err" role="alert">{err}</p>}
    </section>
  );
}
