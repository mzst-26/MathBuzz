// Top-bar search (Study Hub buildSearch): units, goals, start pages, sections and steps of loaded units, and this page.
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { Module, UnitDetail } from "../lib/module";
import type { TocEntry } from "./context";
import { navigate, paths } from "./router";
import { unitLabel } from "./format";

export interface Hit { t: string; sub: string; href: string; soon?: boolean }

export function buildIndex(m: Module | null, units: Map<string, UnitDetail>, here: TocEntry[]): Hit[] {
  const idx: Hit[] = [];
  if (m) {
    const id = m.id;
    idx.push({ t: "Dashboard", sub: `${m.title} · Learn`, href: paths.dashboard(id) },
      { t: "My learning", sub: "Progress, struggles and revision", href: paths.learning(id) },
      { t: "Concept map", sub: "How every idea connects", href: paths.map(id) },
      { t: "Materials", sub: "Your files and what they feed", href: paths.materials(id) });
    [...m.units].sort((a, b) => a.position - b.position).forEach((u) =>
      idx.push({ t: u.title, sub: `${unitLabel(u)} · ${u.short}`, href: paths.unit(id, u.id), soon: u.status === "planned" || u.status === "generating" }));
    m.goals.forEach((g) => idx.push({ t: g.title, sub: "Goal", href: paths.goal(id, g.id) }));
    for (const u of units.values()) {
      for (const s of u.page?.sections ?? []) {
        idx.push({ t: s.heading || s.nav, sub: `${u.short} · ${s.nav}`, href: paths.unit(id, u.id, s.id) });
        for (const st of s.steps) idx.push({ t: st.title, sub: `${u.short} · step in ${s.nav}`, href: paths.unit(id, u.id, s.id) });
      }
    }
  }
  here.forEach((h) => idx.push({ t: h.label, sub: "On this page", href: `#${h.id}` }));
  return idx;
}

export function search(idx: Hit[], q: string, max = 12): Hit[] {
  const v = q.trim().toLowerCase();
  if (!v) return [];
  const seen = new Set<string>();
  return idx
    .map((x) => {
      const t = x.t.toLowerCase();
      const s = t.startsWith(v) ? 3 : t.includes(v) ? 2 : x.sub.toLowerCase().includes(v) ? 1 : 0;
      return [s, x] as const;
    })
    .filter(([s, x]) => s > 0 && !seen.has(x.t + x.href) && seen.add(x.t + x.href))
    .sort((a, b) => b[0] - a[0])
    .slice(0, max)
    .map(([, x]) => x);
}

export function Search({ index }: { index: Hit[] }) {
  const [q, setQ] = useState("");
  const [show, setShow] = useState(false);
  const [sel, setSel] = useState(-1);
  const box = useRef<HTMLInputElement>(null);
  const hits = useMemo(() => search(index, q), [index, q]);

  const go = (h: Hit) => {
    setShow(false); setQ(""); box.current?.blur();
    if (h.href.startsWith("#")) navigate(location.pathname + h.href); else navigate(h.href);
  };
  const keys = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!hits.length) return;
      setSel((s) => (s + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length);
    } else if (e.key === "Enter" && hits.length) { e.preventDefault(); go(hits[Math.max(0, sel)]); }
    else if (e.key === "Escape") { setShow(false); setQ(""); }
  };

  return (
    <div className="hub-search">
      <input ref={box} type="search" placeholder="Search units and sections" aria-label="Search" id="hub-q" value={q}
        role="combobox" aria-expanded={show && !!q.trim()} aria-controls="hub-res" aria-autocomplete="list"
        onChange={(e) => { setQ(e.target.value); setShow(true); setSel(-1); }} onFocus={() => setShow(true)}
        onBlur={() => setTimeout(() => setShow(false), 180)} onKeyDown={keys} />
      <div className={`res${show && q.trim() ? " show" : ""}`} id="hub-res" role="listbox">
        {hits.length ? hits.map((h, i) => (
          <a key={h.href + h.t} href={h.href} role="option" aria-selected={i === sel} className={i === sel ? "on" : ""}
            onMouseDown={(e) => e.preventDefault()} onClick={(e) => { e.preventDefault(); go(h); }}>
            {h.t}{h.soon ? " (soon)" : ""}<small>{h.sub}</small>
          </a>
        )) : <a>No matches</a>}
      </div>
    </div>
  );
}
