// The tutor panel (Study Hub tutor port): header, model picker with "Auto", Compare, the Chat / Models / Memory views.
// Opened from a step's Ask button (UnitPage onAsk) or the top-bar Tutor button. Float, dock right (resizable) or
// expanded; styled with the Study Hub tutor classes (hub.css .tt-*).
import { useEffect, useRef, useState, type PointerEvent as RPointerEvent } from "react";
import { parseRoute, useLocation } from "../module/router";
import type { AskContext } from "../unit/UnitPage";
import { tutorApi, type ModelList } from "./api";
import { ChatView } from "./ChatView";
import { MemoryView } from "./MemoryView";
import { labels, persona, shortName } from "./personas";
import { ModelsView } from "./ModelsView";

type Mode = "float" | "dock" | "expanded";
type View = "chat" | "models" | "memory";
const VIEWS: [View, string][] = [["chat", "Chat"], ["models", "Models"], ["memory", "Memory"]];
const MODE_LABEL: Record<Mode, string> = { float: "Float: a window you can move and resize", dock: "Dock right: a sidebar beside the page", expanded: "Expand: large view" };
const MODE_TIP: Record<Mode, string> = { float: "Float (move and resize)", dock: "Dock to the right, side by side with the page", expanded: "Expand to a large view" };

const get = (k: string): string | null => { try { return localStorage.getItem(k); } catch { return null; } };
const put = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } };
const readMode = (): Mode => { const m = get("la:tt-mode"); return m === "float" || m === "dock" || m === "expanded" ? m : "dock"; };
const readW = (): number => { const w = Number(get("la:tt-w")); return w >= 320 ? w : 440; };

export function Dock({ open, onClose, spaceId, about, aboutKey }: {
  open: boolean; onClose: () => void; spaceId: string; about: AskContext | null; aboutKey: number;
}) {
  const [mode, setMode] = useState<Mode>(readMode);
  const [prev, setPrev] = useState<Mode>("dock");
  const [w, setW] = useState(readW);
  const [place, setPlace] = useState<{ x: number; y: number; fw: number; fh: number } | null>(null);
  const [view, setView] = useState<View>("chat");
  const [models, setModels] = useState<ModelList | null>(null);
  const [pinned, setPinned] = useState(() => get("la:tt-model") ?? "");
  const [compare, setCompare] = useState(() => get("la:tt-compare") === "1");
  const [status, setStatus] = useState("");
  const [refresh, setRefresh] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const loc = useLocation();
  const route = parseRoute(loc.pathname);
  const page = route.name === "unit" ? route.unitId : "";

  useEffect(() => { if (!open) return; tutorApi.models().then(setModels).catch(() => setModels(null)); }, [open, refresh]);
  useEffect(() => { if (about && aboutKey) setView("chat"); }, [aboutKey]); // eslint-disable-line react-hooks/exhaustive-deps
  const installed = models?.models ?? [];
  const names = labels(installed.map((m) => m.id));
  const pinnedOk = installed.some((m) => m.id === pinned) ? pinned : "";
  const compareOk = !!models?.compare_ok;

  // docking: the page makes room (hub.css body.tt-docked, --tt-w, tt-narrow / tt-tight)
  useEffect(() => {
    const b = document.body;
    const apply = () => {
      const docked = open && mode === "dock" && innerWidth > 600;
      b.classList.toggle("tt-docked", docked);
      b.style.setProperty("--tt-w", `${w}px`);
      const avail = innerWidth - (docked ? w : 0);
      b.classList.toggle("tt-narrow", docked && avail < 1800);
      b.classList.toggle("tt-tight", docked && avail - 280 < 900);
    };
    apply();
    addEventListener("resize", apply);
    put("la:tt-mode", mode); put("la:tt-w", String(w));
    return () => { removeEventListener("resize", apply); b.classList.remove("tt-docked", "tt-narrow", "tt-tight"); };
  }, [open, mode, w]);

  const choose = (m: Mode) => {
    if (m === "expanded" && mode === "expanded") { setMode(prev); return; }
    if (mode !== "expanded") setPrev(mode);
    setMode(m);
  };
  const dockMax = () => Math.max(320, Math.min(720, innerWidth - 480));
  const dragDock = (e: RPointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const el = root.current; el?.classList.add("tt-dragging");
    const move = (ev: PointerEvent) => setW(Math.round(Math.max(320, Math.min(dockMax(), innerWidth - ev.clientX))));
    const up = () => { el?.classList.remove("tt-dragging"); removeEventListener("pointermove", move); removeEventListener("pointerup", up); };
    addEventListener("pointermove", move); addEventListener("pointerup", up);
  };
  const dragGrip = (e: RPointerEvent<HTMLButtonElement>) => {
    e.preventDefault();
    const r = root.current?.getBoundingClientRect(); if (!r) return;
    const move = (ev: PointerEvent) => setPlace({ x: r.left, y: r.top, fw: Math.max(320, ev.clientX - r.left), fh: Math.max(360, ev.clientY - r.top) });
    const up = () => { removeEventListener("pointermove", move); removeEventListener("pointerup", up); };
    addEventListener("pointermove", move); addEventListener("pointerup", up);
  };
  const style = mode === "float" && place ? ({ "--tt-x": `${place.x}px`, "--tt-y": `${place.y}px`, "--tt-fw": `${place.fw}px`, "--tt-fh": `${place.fh}px` } as React.CSSProperties) : undefined;

  return (
    <div ref={root} className={`tt noread${place && mode === "float" ? " tt-placed" : ""}`} data-mode={mode} hidden={!open}
      role="complementary" aria-label="Tutor" style={style}
      onKeyDown={(e) => { if (e.key !== "Escape") return; if (mode === "expanded") setMode(prev); else onClose(); }}>
      <div className="tt-dockgrip" role="separator" aria-orientation="vertical" aria-label="Resize the tutor" tabIndex={0}
        aria-valuemin={320} aria-valuemax={dockMax()} aria-valuenow={w} aria-valuetext={`${w} pixels wide`} onPointerDown={dragDock}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") setW((x) => Math.min(dockMax(), x + 16));
          if (e.key === "ArrowRight") setW((x) => Math.max(320, x - 16));
          if (e.key === "Home") setW(320);
          if (e.key === "End") setW(dockMax());
        }} />
      <div className="tt-head">
        <h2>Tutor</h2>
        <span className="tt-chip" title={about?.title}>{about ? `About: ${about.title}` : page ? "About: this page" : "About: this module"}</span>
        <span className="tt-modes" role="group" aria-label="Panel layout">
          {(["float", "expanded", "dock"] as Mode[]).map((m) => (
            <button key={m} type="button" className="tt-mode" data-mode={m} aria-pressed={mode === m}
              title={m === "expanded" && mode === "expanded" ? "Leave the large view (Esc)" : MODE_TIP[m]}
              aria-label={m === "expanded" && mode === "expanded" ? "Leave the large view (Esc)" : MODE_LABEL[m]} onClick={() => choose(m)}>
              <ModeIcon m={m} />
            </button>
          ))}
        </span>
        <button type="button" className="tt-x" onClick={onClose}>Close</button>
      </div>
      <div className="tt-bar">
        <label className="vh" htmlFor="tt-model">Model</label>
        <select id="tt-model" value={pinnedOk} disabled={!installed.length}
          onChange={(e) => { setPinned(e.target.value); put("la:tt-model", e.target.value); setRefresh((k) => k + 1); }}>
          <option value="">{models?.auto ? `Auto · ${names.get(models.auto) ?? persona(models.auto).label} (${shortName(models.auto)})` : "Auto"}</option>
          {installed.map((m) => { const p = persona(m.id, m.size_bytes, m.parameter_size); return <option key={m.id} value={m.id} title={m.name}>{`${names.get(m.id)} · ${shortName(m.id)} · needs ${p.memGb} GB RAM`}</option>; })}
        </select>
        {(() => { const tag = pinnedOk || models?.auto || ""; if (!tag) return null; const m = installed.find((x) => x.id === tag); const p = persona(tag, m?.size_bytes, m?.parameter_size);
          return <span className="tt-persona" title={`${p.use}. This computer needs about ${p.memGb} GB of RAM for it.`}><MemIcon />{p.memGb} GB RAM<span className="tt-use"> · {p.use}</span></span>; })()}
        <label className="tt-cmp" title="Send each question to two models and pick the better answer" hidden={!compareOk}>
          <input type="checkbox" id="tt-cmp" checked={compare} onChange={(e) => { setCompare(e.target.checked); put("la:tt-compare", e.target.checked ? "1" : "0"); }} /> Compare
        </label>
        <span className="tt-views" role="group" aria-label="Tutor views">
          {VIEWS.map(([v, label]) => <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}>{label}</button>)}
        </span>
      </div>
      <div className="tt-status" data-kind="" role="status"><span className="tt-stext">{status}</span></div>
      <div className="tt-view tt-chatv" data-v="chat" hidden={view !== "chat"}>
        <ChatView spaceId={spaceId} about={about} aboutKey={aboutKey} open={open} page={page} model={pinnedOk} compare={compare && compareOk}
          compareOk={compareOk} setStatus={setStatus} onRated={() => setRefresh((k) => k + 1)} />
      </div>
      <div className="tt-view tt-pane" data-v="models" hidden={view !== "models"} aria-label="Models" tabIndex={-1}>
        <ModelsView pinned={pinnedOk} active={open && view === "models"} refreshKey={refresh} />
      </div>
      <div className="tt-view tt-pane" data-v="memory" hidden={view !== "memory"} aria-label="Memory" tabIndex={-1}>
        <MemoryView spaceId={spaceId} active={open && view === "memory"} page={page} step={about?.title ?? ""} refreshKey={refresh} />
      </div>
      <button type="button" className="tt-grip" aria-label="Resize the tutor panel" onPointerDown={dragGrip}>
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M11 3L3 11M11 7L7 11" stroke="currentColor" strokeWidth="1.5" /></svg>
      </button>
    </div>
  );
}

/** a tiny memory-chip icon */
function MemIcon() {
  return <svg className="tt-memic" width="12" height="12" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="3" y="3" width="10" height="10" rx="1.5" /><path d="M6 1v2M10 1v2M6 13v2M10 13v2M1 6h2M1 10h2M13 6h2M13 10h2" /></svg>;
}

function ModeIcon({ m }: { m: Mode }) {
  const p = { fill: "none", stroke: "currentColor", strokeWidth: 1.6 } as const;
  if (m === "float") return <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="3" width="12" height="10" rx="1.5" {...p} /><rect x="8" y="8" width="5" height="4" rx="1" fill="currentColor" /></svg>;
  if (m === "dock") return <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="3" width="12" height="10" rx="1.5" {...p} /><path d="M10 3v10" {...p} /></svg>;
  return <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 2H2v4M10 2h4v4M6 14H2v-4M10 14h4v-4" {...p} /></svg>;
}
