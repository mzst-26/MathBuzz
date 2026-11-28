// Concept map (Study Hub map.html look) and the materials graph (materials → units → goals).
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { Graph, GraphConcept, Module } from "../lib/module";
import { errText, mapi } from "./client";
import { Listen, useShell } from "./context";
import { Loading } from "./Dashboard";
import { Disclosure } from "./DashboardParts";
import "./dashboard.css";
import { colourVar, pct, plural, tagClass } from "./format";
import { link, measure, nearest, upLink, type Box, type Curve } from "./geometry";
import { paths } from "./router";
import { mapLabels } from "./mapLabels";
import { domMeasure } from "../lib/graph/measure";

const STATE_LABEL: Record<string, string> = { new: "Not started", learning: "Learning", struggling: "Struggling", mastered: "Mastered" };

interface Col { id: string; short: string; title: string; colour: number; sections_total?: number; sections_ready?: number }

function useMeasured(ref: React.RefObject<HTMLElement | null>, deps: unknown[]) {
  const [geo, setGeo] = useState<{ boxes: Map<string, Box>; w: number; h: number } | null>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let raf = 0;
    const calc = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => setGeo(measure(el))); };
    calc();
    const ro = new ResizeObserver(calc);
    ro.observe(el);
    addEventListener("hub:preset", calc);
    addEventListener("resize", calc);
    document.fonts?.ready.then(calc).catch(() => { /* ignore */ });
    return () => { ro.disconnect(); removeEventListener("hub:preset", calc); removeEventListener("resize", calc); cancelAnimationFrame(raf); };
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
  return geo;
}

function MasteryMark({ c }: { c: GraphConcept }) {
  const st = STATE_LABEL[c.state] ? c.state : "new";
  return <span className="kc-m" data-state={st} style={{ "--m": c.mastery } as React.CSSProperties} title={`${STATE_LABEL[st]} · mastery ${pct(c.mastery)}%`} />;
}

export function ConceptMapView({ m, g }: { m: Module; g: Graph }) {
  const head = useRef<HTMLDivElement>(null);
  const mapRef = useRef<HTMLDivElement>(null);
  const cols: Col[] = useMemo(() => {
    const pos = new Map(m.units.map((u) => [u.id, u.position]));
    const list: Col[] = [...g.units].sort((a, b) => (pos.get(a.id) ?? 99) - (pos.get(b.id) ?? 99));
    if (g.concepts.some((c) => !c.unit_id || !list.some((u) => u.id === c.unit_id))) list.push({ id: "", short: "Other ideas", title: "Not yet in a unit", colour: -1 });
    return list;
  }, [g, m.units]);
  const colOf = useCallback((c: GraphConcept) => Math.max(0, cols.findIndex((u) => u.id === (c.unit_id && cols.some((x) => x.id === c.unit_id) ? c.unit_id : ""))), [cols]);
  const K = useMemo(() => new Map(g.concepts.map((c) => [c.id, c])), [g]);
  const edges = useMemo(() => g.edges.filter((e) => K.has(e.src) && K.has(e.dst)), [g, K]);
  const goals = useMemo(() => {
    const byId = new Map(g.goals.map((x) => [x.id, x]));
    return m.goals.map((x) => {
      const fromUnits = m.units.filter((u) => x.unit_ids.includes(u.id) || u.goal_ids.includes(x.id)).flatMap((u) => u.concept_ids);
      const ids = byId.get(x.id)?.concept_ids ?? [...new Set(fromUnits)];
      return { id: x.id, title: x.title, kind: x.kind, concept_ids: ids.filter((c) => K.has(c)) };
    });
  }, [g, m.goals, m.units, K]);

  const firstSel = g.concepts.find((c) => c.state === "struggling")?.id ?? g.concepts[0]?.id ?? "";
  const [sel, setSel] = useState(firstSel);
  const [filt, setFilt] = useState("all");
  const [q, setQ] = useState("");
  const [showRes, setShowRes] = useState(false);
  const geo = useMeasured(mapRef, [g, cols]);

  const isGoal = sel.startsWith("g:");
  const selGoal = isGoal ? goals.find((x) => `g:${x.id}` === sel) : undefined;
  const nb = useMemo(() => {
    const s = new Set<string>();
    if (selGoal) selGoal.concept_ids.forEach((c) => s.add(c));
    else {
      edges.forEach((e) => { if (e.src === sel) s.add(e.dst); if (e.dst === sel) s.add(e.src); });
      goals.forEach((x) => { if (x.concept_ids.includes(sel)) s.add(`g:${x.id}`); });
    }
    return s;
  }, [sel, selGoal, edges, goals]);
  const F = useMemo<Set<string> | null>(() => {
    if (filt === "all") return null;
    const [t, v] = [filt.slice(0, filt.indexOf(":")), filt.slice(filt.indexOf(":") + 1)];
    const s = new Set<string>();
    if (t === "unit") g.concepts.forEach((c) => { if ((c.unit_id ?? "") === v || c.also_units.includes(v)) s.add(c.id); });
    else if (t === "state") g.concepts.forEach((c) => { if (c.state === v) s.add(c.id); });
    else if (t === "goal") { s.add(`g:${v}`); goals.find((x) => x.id === v)?.concept_ids.forEach((c) => s.add(c)); }
    return s;
  }, [filt, g, goals]);

  const select = (k: string, focus = false) => {
    setSel(k);
    if (focus) requestAnimationFrame(() => mapRef.current?.querySelector<HTMLElement>(`[data-node="${CSS.escape(k)}"]`)?.focus());
  };
  const onFilter = (v: string) => {
    setFilt(v);
    if (v === "all") return;
    const t = v.slice(0, v.indexOf(":")), id = v.slice(v.indexOf(":") + 1);
    if (t === "goal") { setSel(`g:${id}`); return; }
    const first = g.concepts.find((c) => (t === "unit" ? (c.unit_id ?? "") === id || c.also_units.includes(id) : c.state === id));
    if (first && !(t === "unit" ? (K.get(sel)?.unit_id ?? "") === id : K.get(sel)?.state === id)) setSel(first.id);
  };
  const keys = (e: KeyboardEvent<HTMLElement>) => {
    const d = ({ ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] } as Record<string, [number, number]>)[e.key];
    if (!d || !geo) return;
    const from = geo.boxes.get(sel);
    if (!from) return;
    e.preventDefault();
    const best = nearest(from, [...geo.boxes].filter(([k]) => k !== sel), d);
    if (best) select(best, true);
  };

  const hits = useMemo(() => {
    const v = q.trim().toLowerCase();
    if (!v) return [];
    return g.concepts.map((c) => {
      const n = c.name.toLowerCase();
      return [n.startsWith(v) ? 3 : n.includes(v) ? 2 : c.summary.toLowerCase().includes(v) ? 1 : 0, c] as const;
    }).filter((x) => x[0]).sort((a, b) => b[0] - a[0]).slice(0, 6).map((x) => x[1]);
  }, [q, g]);

  const curves: (Curve & { i: number; on: boolean; fd: boolean; rel: boolean; label: string })[] = [];
  const gcurves: (Curve & { key: string; on: boolean; fd: boolean })[] = [];
  if (geo) {
    edges.forEach((e, i) => {
      const A = geo.boxes.get(e.src), B = geo.boxes.get(e.dst);
      if (!A || !B) return;
      const on = e.src === sel || e.dst === sel;
      curves.push({ ...link(A, B), i, on, fd: !!F && !(F.has(e.src) && F.has(e.dst)), rel: e.kind === "related", label: e.label || (e.kind === "related" ? "related to" : "leads to") });
    });
    goals.forEach((x) => x.concept_ids.forEach((c) => {
      const A = geo.boxes.get(`g:${x.id}`), B = geo.boxes.get(c);
      if (!A || !B) return;
      const on = sel === `g:${x.id}` || sel === c;
      gcurves.push({ ...upLink(A, B), key: `${x.id}-${c}`, on, fd: !!F && !(F.has(`g:${x.id}`) && F.has(c)) });
    }));
  }
  //labels of the lit links between columns, placed off the boxes and off each other
  const measure = useMemo(() => domMeasure(), [geo]);
  const lit = curves.filter((c) => c.on && !(geo?.boxes.get(edges[c.i].src)?.col === geo?.boxes.get(edges[c.i].dst)?.col));
  const litLabels = geo ? mapLabels(lit.map((c) => ({ key: c.i, mid: c.mid, label: c.label })), [...geo.boxes.values()], geo.w, geo.h, measure) : [];
  const selC = K.get(sel);
  const unitOf = (id: string | null) => cols.find((u) => u.id === (id ?? ""));
  const relText = (e: Graph["edges"][number]) => {
    const a = K.get(e.src)?.name, b = K.get(e.dst)?.name;
    return e.kind === "related" ? `${a} ${e.label || "is related to"} ${b}` : `${a} ${e.label || "comes before"} ${b}`;
  };
  const cls = (k: string) => `${k === sel ? " sel" : nb.has(k) ? " nb" : ""}${F && !F.has(k) && k !== sel ? " fd" : ""}`;
  const counts = `${plural(g.concepts.length, "concept")} · ${plural(edges.length, "link")}`;

  return (
    <main id="main">
      <div className="page-head" ref={head}><div className="wrap">
        <div className="row" style={{ marginTop: 0 }}>
          <span className="tag t2">{plural(cols.filter((c) => c.id).length, "unit")}</span>
          {goals.length > 0 && <span className="tag cwk">{plural(goals.length, "goal")}</span>}
          <span className="tag t1">{counts}</span>
        </div>
        <h1>Concept map: how every idea in this module connects</h1>
        <p className="lead">Every idea in this module and how they connect. Select one to see what it means and how well you know it.</p>
        <Listen target={() => head.current} />
      </div></div>

      <section className="sec" id="map" data-title="The map"><div className="wrap">
        <h2 className="vh">The map</h2>
        <div className="kctl noread">
          <label>Show
            <select value={filt} onChange={(e) => onFilter(e.target.value)}>
              <option value="all">All concepts</option>
              <optgroup label="One unit">{cols.map((u) => <option key={u.id || "other"} value={`unit:${u.id}`}>{u.short}</option>)}</optgroup>
              <optgroup label="How well you know it">
                <option value="state:struggling">Struggling</option><option value="state:learning">Learning</option>
                <option value="state:new">Not started</option><option value="state:mastered">Mastered</option>
              </optgroup>
              {goals.length > 0 && <optgroup label="What a goal needs">{goals.map((x) => <option key={x.id} value={`goal:${x.id}`}>{x.title}</option>)}</optgroup>}
            </select>
          </label>
          <div className="ksearch">
            <label>Find a concept
              <input type="search" autoComplete="off" placeholder="Type a name or a word from its summary" value={q} aria-controls="kres"
                onChange={(e) => { setQ(e.target.value); setShowRes(true); }} onBlur={() => setTimeout(() => setShowRes(false), 180)}
                onKeyDown={(e) => { if (e.key === "Enter" && hits[0]) { e.preventDefault(); select(hits[0].id, true); setQ(""); } if (e.key === "Escape") setQ(""); }} />
            </label>
            {showRes && q.trim() && (
              <div className="kres" id="kres">
                {hits.length ? hits.map((c) => (
                  <button key={c.id} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => { select(c.id, true); setQ(""); }}>
                    {c.name}<small>{unitOf(c.unit_id)?.short}</small>
                  </button>
                )) : <p className="small">No concept matches “{q}”.</p>}
              </div>
            )}
          </div>
        </div>
        <p className="kcount" aria-live="polite">
          {F ? `${[...F].filter((k) => K.has(k)).length} of ${g.concepts.length} concepts shown`
            : `${counts}`}
        </p>
        {g.concepts.length === 0 ? (
          <div className="panel"><p style={{ margin: 0 }}>The map fills in as units are planned and written. {m.status === "building" ? "Your module is still being built." : ""}</p></div>
        ) : (
          <div className="kbox noread">
            <div className="kmap" ref={mapRef} style={{ "--cols": cols.length } as React.CSSProperties} onKeyDown={keys}
              role="group" aria-label="Concept map. Use the arrow keys to move between concepts; the details panel below updates as you move.">
              <svg className="kedges" width={geo?.w ?? 0} height={geo?.h ?? 0} aria-hidden="true">
                <defs><marker id="km" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--accent)" /></marker></defs>
                {gcurves.filter((c) => !c.on).map((c) => <path key={c.key} className={`ke ge${c.fd ? " fd" : ""}`} d={c.d} />)}
                {curves.filter((c) => !c.on).map((c) => <path key={c.i} className={`ke${c.rel ? " rel" : ""}${c.fd ? " fd" : ""}`} d={c.d} />)}
                {gcurves.filter((c) => c.on).map((c) => <path key={c.key} className="ke ge on" d={c.d} />)}
                {curves.filter((c) => c.on).map((c) => <path key={c.i} className={`ke on${c.rel ? " rel" : ""}`} d={c.d} markerEnd="url(#km)" />)}
              </svg>
              {cols.map((u, ci) => (
                <div key={u.id || "other"} className="kcol" style={{ gridColumn: ci + 1 }}>
                  <div className="kcol-h">{u.id ? <a href={paths.unit(m.id, u.id)}>{u.short}</a> : u.short}
                    {u.sections_total && (u.sections_ready ?? 0) < u.sections_total ? <small className="la-kcol-secs">{u.sections_ready ?? 0}/{u.sections_total} sections written</small> : null}</div>
                  {g.concepts.filter((c) => colOf(c) === ci).map((c) => {
                    const also = c.also_units.map((x) => cols.find((y) => y.id === x)).find(Boolean);
                    return (
                      <button key={c.id} type="button" className={`kc${cls(c.id)}`} data-node={c.id} data-col={ci} tabIndex={c.id === sel ? 0 : -1}
                        aria-pressed={c.id === sel} aria-label={`${c.name}, ${unitOf(c.unit_id)?.short ?? "no unit"}, ${STATE_LABEL[c.state] ?? c.state}`}
                        style={{ "--bar": u.colour >= 0 ? colourVar(u.colour) : "var(--edge)", "--bar2": also ? colourVar(also.colour) : undefined } as React.CSSProperties}
                        onClick={() => select(c.id)}>
                        {also && <i className="kc-b2" aria-hidden="true" />}
                        <span className="kc-t">{c.name}</span><MasteryMark c={c} />
                      </button>
                    );
                  })}
                </div>
              ))}
              {goals.length > 0 && (
                <div className="kgband" style={{ gridColumn: `1 / span ${cols.length}` }}>
                  <span className="kgband-h">Goals</span>
                  {goals.map((x) => (
                    <button key={x.id} type="button" className={`kg${cls(`g:${x.id}`)}`} data-node={`g:${x.id}`} data-col={-1} tabIndex={sel === `g:${x.id}` ? 0 : -1}
                      aria-pressed={sel === `g:${x.id}`} onClick={() => select(`g:${x.id}`)}>
                      {x.title}<small>{plural(x.concept_ids.length, "concept")}</small>
                    </button>
                  ))}
                </div>
              )}
              <svg className="kedges top" width={geo?.w ?? 0} height={geo?.h ?? 0} aria-hidden="true">
                {litLabels.map((l) => (
                  <g key={l.key}>
                    <rect className="kl-bg" x={l.rect.x} y={l.rect.y} width={l.rect.w} height={l.rect.h} rx={6} />
                    <text className="kl" x={l.rect.x + l.rect.w / 2} y={l.rect.y + l.rect.h / 2 + 4.5} textAnchor="middle">{l.label}</text>
                  </g>
                ))}
              </svg>
            </div>
          </div>
        )}
        <Disclosure title="Key" className="la-disc-inline la-kkey">
          <div className="kleg noread" aria-hidden="true">
          <span>Bar colour = unit:</span>
          {cols.filter((u) => u.id).map((u) => <span key={u.id}><i style={{ background: colourVar(u.colour) }} />{u.short}</span>)}
          <span>a second thin bar = also in another unit</span>
          <span><b className="kc-m" data-state="new" /> not started</span><span><b className="kc-m" data-state="learning" style={{ "--m": 0.5 } as React.CSSProperties} /> learning</span>
          <span><b className="kc-m" data-state="struggling" /> struggling</span><span><b className="kc-m" data-state="mastered" /> mastered</span>
          <span>solid line = builds on · dashed = related</span>
        </div>
        </Disclosure>
        <div className="panel kinfo noread" aria-live="polite">
          {selC ? (
            <div className="ki">
              <div>
                <h3>{selC.name}</h3>
                <div className="row">
                  {[selC.unit_id, ...selC.also_units].map((uid) => unitOf(uid)).filter((u): u is Col => !!u && !!u.id).map((u) => (
                    <span key={u.id} className={`tag ${tagClass(u.colour)}`}>{u.short}</span>
                  ))}
                  <span className="small"><MasteryMark c={selC} /> {STATE_LABEL[selC.state] ?? selC.state} · {pct(selC.mastery)}%</span>
                  {selC.unit_id && unitOf(selC.unit_id)?.id && <a className="golink" href={paths.unit(m.id, selC.unit_id)}>Open unit</a>}
                </div>
                <p>{selC.summary || "No summary yet."}</p>
              </div>
              <div>
                <b className="small">Connections</b>
                <div className="rel">
                  {edges.filter((e) => e.src === sel || e.dst === sel).map((e, i) => (
                    <button key={i} type="button" onClick={() => select(e.src === sel ? e.dst : e.src, true)}>{relText(e)}</button>
                  ))}
                  {goals.filter((x) => x.concept_ids.includes(sel)).map((x) => (
                    <button key={x.id} type="button" onClick={() => select(`g:${x.id}`, true)}>Needed for the goal: {x.title}</button>
                  ))}
                  {!edges.some((e) => e.src === sel || e.dst === sel) && !goals.some((x) => x.concept_ids.includes(sel)) && <span className="small mute">No links yet.</span>}
                </div>
              </div>
            </div>
          ) : selGoal ? (
            <div className="ki">
              <div><h3>{selGoal.title}</h3><div className="row"><span className="tag cwk">Goal</span><a className="golink" href={paths.goal(m.id, selGoal.id)}>Open goal</a></div>
                <p>{m.goals.find((x) => x.id === selGoal.id)?.description}</p></div>
              <div><b className="small">Needs these ideas</b><div className="rel">
                {selGoal.concept_ids.map((c) => <button key={c} type="button" onClick={() => select(c, true)}>{K.get(c)?.name}</button>)}
                {!selGoal.concept_ids.length && <span className="small mute">No concepts linked yet.</span>}
              </div></div>
            </div>
          ) : <p style={{ margin: 0 }}>Select a concept on the map.</p>}
        </div>
      </div></section>

      <section className="sec la-dash-sec" id="more" data-title="More views"><div className="wrap">
        <div className="la-group">
          <Disclosure id="materials-graph" title="Where each unit comes from" hint="files → units → goals">
        <MaterialsGraph m={m} g={g} />
          </Disclosure>
          <Disclosure id="list" title="Every concept as a list" hint="for screen readers">
        <ul className="la-cl">
          {cols.map((u, ci) => {
            const cs = g.concepts.filter((c) => colOf(c) === ci);
            if (!cs.length) return null;
            return (
              <li key={u.id || "other"} className="band"><h3>{u.id ? <a href={paths.unit(m.id, u.id)}>{u.title}</a> : u.title}</h3>
                <ul>{cs.map((c) => (
                  <li key={c.id} className="cn" style={{ "--bar": u.colour >= 0 ? colourVar(u.colour) : "var(--edge)" } as React.CSSProperties}>
                    <h4>{c.name}</h4> <span className="small mute">{STATE_LABEL[c.state] ?? c.state} · {pct(c.mastery)}%</span>
                    <p>{c.summary}</p>
                    {edges.some((e) => e.src === c.id || e.dst === c.id) && (
                      <ul className="rels">{edges.filter((e) => e.src === c.id || e.dst === c.id).map((e, i) => <li key={i} className={e.dst === c.id ? "in" : ""}>{relText(e)}</li>)}</ul>
                    )}
                  </li>
                ))}</ul>
              </li>
            );
          })}
        </ul>
          </Disclosure>
        </div>
      </div></section>
    </main>
  );
}

export function MaterialsGraph({ m, g }: { m: Module; g: Graph }) {
  const ref = useRef<HTMLDivElement>(null);
  const [hot, setHot] = useState<string | null>(null);
  const units = useMemo(() => [...m.units].sort((a, b) => a.position - b.position), [m.units]);
  const colour = (uid: string, i: number) => g.units.find((u) => u.id === uid)?.colour ?? i;
  const L = useMemo(() => {
    const out: { a: string; b: string }[] = [];
    g.documents.forEach((d) => d.unit_ids.forEach((u) => { if (units.some((x) => x.id === u)) out.push({ a: `d:${d.id}`, b: `u:${u}` }); }));
    m.goals.forEach((x) => {
      const ids = new Set([...x.unit_ids, ...units.filter((u) => u.goal_ids.includes(x.id)).map((u) => u.id)]);
      ids.forEach((u) => { if (units.some((y) => y.id === u)) out.push({ a: `u:${u}`, b: `g:${x.id}` }); });
    });
    return out;
  }, [g, m.goals, units]);
  const geo = useMeasured(ref, [g, m]);
  const lit = useMemo(() => {
    if (!hot) return null;
    const s = new Set([hot]);
    // follow links both ways, through units only (a document lights its units and their goals)
    const via = (k: string, dir: "a" | "b") => L.forEach((l) => { if (l[dir === "a" ? "a" : "b"] === k) s.add(l[dir === "a" ? "b" : "a"]); });
    if (hot.startsWith("u:")) { via(hot, "a"); via(hot, "b"); }
    else if (hot.startsWith("d:")) { via(hot, "a"); [...s].filter((k) => k.startsWith("u:")).forEach((k) => via(k, "a")); }
    else { via(hot, "b"); [...s].filter((k) => k.startsWith("u:")).forEach((k) => via(k, "b")); }
    return s;
  }, [hot, L]);
  const node = (k: string, col: number, body: React.ReactNode, cls = "", style?: React.CSSProperties, href?: string) => {
    const p = {
      "data-node": k, "data-col": col, className: `mg-n${cls}${lit ? (lit.has(k) ? " on" : " fd") : ""}`, style,
      onMouseEnter: () => setHot(k), onMouseLeave: () => setHot(null), onFocus: () => setHot(k), onBlur: () => setHot(null),
    };
    return href ? <a key={k} {...p} href={href}>{body}</a> : <div key={k} {...p} tabIndex={0}>{body}</div>;
  };
  return (
    <div className="mg-box noread">
      <div className="mg" ref={ref}>
        <svg className="mg-links" width={geo?.w ?? 0} height={geo?.h ?? 0} aria-hidden="true">
          {geo && L.map((l, i) => {
            const A = geo.boxes.get(l.a), B = geo.boxes.get(l.b);
            if (!A || !B) return null;
            const on = !!lit && lit.has(l.a) && lit.has(l.b);
            return <path key={i} className={`mg-l${on ? " on" : lit ? " fd" : ""}`} d={link(A, B).d} />;
          })}
        </svg>
        <div className="mg-col"><h4>Materials</h4>
          {g.documents.length ? g.documents.map((d) => node(`d:${d.id}`, 0, <><b>{d.title || d.filename}</b><small>{d.filename}{d.pages ? ` · ${d.pages} pages` : ""}{!d.unit_ids.length ? " · not used yet" : ""}</small></>, " doc"))
            : <p className="small mute">No files yet. <a href={paths.materials(m.id)}>Add materials</a></p>}
        </div>
        <div className="mg-col"><h4>Units</h4>
          {units.map((u, i) => node(`u:${u.id}`, 1, <><b>{u.short || u.title}</b><small>{u.document_ids.length || g.documents.some((d) => d.unit_ids.includes(u.id)) ? u.title : "beyond your materials"}</small></>,
            " unit", { "--bar": colourVar(colour(u.id, i)) } as React.CSSProperties, paths.unit(m.id, u.id)))}
        </div>
        <div className="mg-col"><h4>Goals</h4>
          {m.goals.length ? m.goals.map((x) => node(`g:${x.id}`, 2, <><b>{x.title}</b><small>{x.kind}</small></>, " goal", undefined, paths.goal(m.id, x.id)))
            : <p className="small mute">No goals yet.</p>}
        </div>
      </div>
    </div>
  );
}

export function MapRoute() {
  const { module, moduleId } = useShell();
  const [g, setG] = useState<Graph | null>(null);
  const [err, setErr] = useState("");
  const sig = module ? `${module.units.map((u) => u.status + u.mastery).join()}|${module.goals.length}` : "";
  useEffect(() => { mapi.graph(moduleId).then(setG).catch((e) => setErr(errText(e, "Couldn't load the map."))); }, [moduleId, sig]);
  if (err && !g) return <main id="main"><div className="page-head"><div className="wrap"><h1>Concept map</h1><p className="warn">{err}</p></div></div></main>;
  if (!module || !g) return <Loading what="Drawing the map…" />;
  return <ConceptMapView m={module} g={g} />;
}
