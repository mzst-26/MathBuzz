// The Study Hub shell for every module screen: top bar, binder sidebar, "On this page" rail, tutor dock, creator drawer.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ApiError } from "../lib/api";
import type { Module, UnitDetail, UnitSummary } from "../lib/module";
import type { AskContext } from "../unit/UnitPage";
import { errText, mapi } from "./client";
import { ShellContext, useSpeaking, type ShellApi, type TocEntry } from "./context";
import { CreatorDrawer } from "./CreatorDrawer";
import { DisplayMenu } from "./Display";
import { ReadAloudBar, ReadAloudSettingsHost } from "../readaloud";
import { isGenerating, LEVEL_LABEL, writingNow } from "./format";
import { paths, type Route } from "./router";
import { buildIndex, Search } from "./Search";
import { TutorDock } from "./TutorDock";
import { openStudy, StudyLayer } from "../study/StudyLayer";
import { FeedbackSpace } from "../kit/Feedback";

type ModuleRoute = Exclude<Route, { name: "home" } | { name: "mathbuzz" } | { name: "learn"; skillId: string; test: boolean } | { name: "diagnostic" } | { name: "mbpath" } | { name: "redirect" } | { name: "notfound" } | { name: "import" } | { name: "installs" }>;

export function ModuleShell({ route, children }: { route: ModuleRoute; children: ReactNode }) {
  const id = route.id;
  const [module, setModule] = useState<Module | null>(null);
  const [error, setError] = useState("");
  const [legacy, setLegacy] = useState(false);
  const [converting, setConverting] = useState(false);
  const [units, setUnits] = useState<Map<string, UnitDetail>>(new Map());
  const [tocOverride, setTocOverride] = useState<TocEntry[] | null>(null);
  const [domToc, setDomToc] = useState<TocEntry[]>([]);
  const [active, setActive] = useState("");
  const [tutor, setTutor] = useState(false);
  const [about, setAbout] = useState<AskContext | null>(null);
  const [aboutKey, setAboutKey] = useState(0);
  const [creator, setCreator] = useState(false);
  const [prefill, setPrefill] = useState("");
  const [sideOpen, setSideOpen] = useState(false);
  // wide screens: Menu hides or shows the sidebar (remembered); narrow screens: it opens the sidebar as a drawer
  const [sideHidden, setSideHidden] = useState(() => { try { return localStorage.getItem("la:side-hidden") === "1"; } catch { return false; } });
  useEffect(() => { document.body.classList.toggle("side-hidden", sideHidden); try { localStorage.setItem("la:side-hidden", sideHidden ? "1" : "0"); } catch { /* private mode */ } }, [sideHidden]);
  useEffect(() => () => document.body.classList.remove("side-hidden"), []);
  const narrow = () => typeof matchMedia === "function" && matchMedia("(max-width: 1000px)").matches;
  const [reading, read, stopRead] = useSpeaking();
  const mainRef = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    try { setModule(await mapi.get(id)); setError(""); setLegacy(false); }
    catch (e) { setLegacy(e instanceof ApiError && e.status === 409 && /legacy/i.test(e.message)); setError(errText(e, "Couldn't load this module.")); }
  }, [id]);

  useEffect(() => { setModule(null); setError(""); setUnits(new Map()); refresh(); }, [id, refresh]);
  // live build progress: poll every 2 s while anything is being written
  const generating = isGenerating(module);
  useEffect(() => {
    if (!generating) return;
    const t = setInterval(() => { if (!document.hidden) refresh(); }, 2000);   // hidden tab: no polling
    const vis = () => { if (!document.hidden) refresh(); };
    document.addEventListener("visibilitychange", vis);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", vis); };
  }, [generating, refresh]);

  useEffect(() => { document.title = module ? `${module.title} · Learn Anything` : "Learn Anything"; }, [module]);

  // mobile drawer (hub.css body.side-open)
  useEffect(() => { document.body.classList.toggle("side-open", sideOpen); }, [sideOpen]);
  useEffect(() => { setSideOpen(false); }, [route]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setSideOpen(false); };
    addEventListener("keydown", k);
    return () => { removeEventListener("keydown", k); document.body.classList.remove("side-open"); };
  }, []);

  // "On this page": unit pages set it from unitToc; other pages are read from #main section[id]
  useEffect(() => {
    const host = mainRef.current;
    if (!host) return;
    let t = 0;
    const scan = () => {
      const list = [...host.querySelectorAll<HTMLElement>("#main section[id]")].map((s) => ({
        id: s.id, label: s.dataset.title || s.querySelector("h2")?.textContent?.trim() || s.id,
      }));
      setDomToc((old) => (JSON.stringify(old) === JSON.stringify(list) ? old : list));
    };
    const mo = new MutationObserver(() => { clearTimeout(t); t = window.setTimeout(scan, 80); });
    mo.observe(host, { childList: true, subtree: true });
    scan();
    return () => { mo.disconnect(); clearTimeout(t); };
  }, []);
  const toc = tocOverride ?? domToc;

  // scroll spy (Study Hub buildToc: rootMargin -30% / -60%)
  useEffect(() => {
    setActive("");
    if (!toc.length) return;
    let io: IntersectionObserver | null = null;
    let tries = 0;
    let timer = 0;
    const attach = () => {
      const els = toc.map((x) => document.getElementById(x.id)).filter((x): x is HTMLElement => !!x);
      if (els.length < toc.length && tries++ < 25) { timer = window.setTimeout(attach, 200); }
      io?.disconnect();
      io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) setActive(e.target.id); }), { rootMargin: "-30% 0px -60% 0px" });
      els.forEach((el) => io!.observe(el));
    };
    attach();
    return () => { io?.disconnect(); clearTimeout(timer); };
  }, [toc]);

  const openTutor = useCallback((ctx?: AskContext | null) => {
    setTutor(true); setCreator(false);
    window.dispatchEvent(new Event("la:tutor-open"));
    if (ctx) { setAbout(ctx); setAboutKey((k) => k + 1); }
  }, []);
  const openCreator = useCallback((p = "") => { setPrefill(p); setCreator(true); setTutor(false); }, []);
  const rememberUnit = useCallback((u: UnitDetail) => setUnits((m) => {
    const old = m.get(u.id);
    return old && JSON.stringify(old.page) === JSON.stringify(u.page) ? m : new Map(m).set(u.id, u);
  }), []);
  const shell: ShellApi = useMemo(() => ({ moduleId: id, module, refresh, openTutor, openCreator, setToc: setTocOverride, rememberUnit }),
    [id, module, refresh, openTutor, openCreator, rememberUnit]);

  const index = useMemo(() => buildIndex(module, units, toc), [module, units, toc]);
  const sorted = useMemo(() => [...(module?.units ?? [])].sort((a, b) => a.position - b.position), [module]);
  const crumb = route.name === "unit" ? sorted.find((u) => u.id === route.unitId)?.short
    : route.name === "map" ? "Concept map" : route.name === "learning" ? "My learning" : route.name === "materials" ? "Materials" : route.name === "tools" ? "Tools" : route.name === "engagement" ? "Engagement"
    : route.name === "goal" ? module?.goals.find((g) => g.id === route.goalId)?.title : undefined;
  const badge = module ? module.stats.reviews_due + module.stats.struggles : 0;
  const tocLinks = (cls?: string) => toc.map((x) => (
    <a key={x.id} href={`#${x.id}`} data-id={x.id} data-s={x.status} className={x.id === active ? "on" : cls}
      title={x.status && x.status !== "ready" ? `${x.label}: ${SEC_LABEL[x.status]}` : undefined}>
      {x.status ? <span className={`dot${SEC_DOT[x.status] ? ` ${SEC_DOT[x.status]}` : ""}`} aria-hidden="true" /> : null}
      {x.label}{x.status && x.status !== "ready" ? <span className="sr"> ({SEC_LABEL[x.status]})</span> : null}
    </a>
  ));
  const here = (name: ModuleRoute["name"], key?: string) => route.name === name && (key === undefined || (route as { unitId?: string; goalId?: string }).unitId === key || (route as { goalId?: string }).goalId === key);
  const sideItem = (href: string, label: ReactNode, cur: boolean, extra?: { dot?: string; cls?: string; badge?: number; soon?: boolean; title?: string }) => (
    <>
      <a className={`it${cur ? " cur" : ""}${extra?.cls ? ` ${extra.cls}` : ""}`} href={href} aria-current={cur ? "page" : undefined} title={extra?.title}>
        {extra?.dot !== undefined && <span className={`dot${extra.dot ? ` ${extra.dot}` : ""}`} aria-hidden="true" />}
        <span>{label}{extra?.soon ? <> <small>(soon)</small></> : null}</span>
        {!!extra?.badge && <span className="lm-badge" aria-label={`${extra.badge} to look at`}>{extra.badge}</span>}
      </a>
      {cur && toc.length > 1 && <div className="toc" id="hub-toc">{tocLinks()}</div>}
    </>
  );
  const dotOf = (u: UnitSummary) => (u.status === "failed" ? "failed" : writingNow(u) ? "gen" : u.studied ? "done" : "");
  const dotTitle = (u: UnitSummary) => (u.status === "failed" ? "Couldn't be written" : u.status === "generating" || u.status === "outlined"
    ? `Being written: ${u.sections_ready ?? 0} of ${u.sections_total ?? 0} sections ready` : u.status === "planned" ? "Planned" : u.studied ? "Studied" : "Ready");

  return (
    <ShellContext.Provider value={shell}>
      <a className="la-skip" href="#main">Skip to the page</a>
      <header className="hub-top">
        <button className="menu-btn" type="button" aria-label={narrow() ? "Open the sidebar" : sideHidden ? "Show the sidebar" : "Hide the sidebar"}
          aria-expanded={narrow() ? sideOpen : !sideHidden} onClick={() => (narrow() ? setSideOpen((o) => !o) : setSideHidden((h) => !h))}>
          <TopIcon d="M2.5 3h11v10h-11zM6.5 3v10" /><span className="lg-only">Sidebar</span>
        </button>
        <a className="brand" href="/modules">Learn Anything</a>
        <div className="crumbs">
          {module && <span><a href={paths.dashboard(id)}>{module.title}</a></span>}
          {crumb && <span>{crumb}</span>}
        </div>
        <Search index={index} />
        <div className="la-topgroup" role="group" aria-label="Page tools">
          <button type="button" id="hub-audio" aria-pressed={reading} title={reading ? "Stop reading the page" : "Read the page aloud"} onClick={() => (reading ? stopRead() : read(document.getElementById("main")))}>
            {reading ? <TopIcon d="M4.5 4.5h7v7h-7z" fill /> : <TopIcon d="M3 6.2h2.4L8.6 3.5v9L5.4 9.8H3zM11 5.6a3.4 3.4 0 0 1 0 4.8M12.8 4a5.6 5.6 0 0 1 0 8" />}
            <span className="lg-only">{reading ? "Stop reading" : "Read aloud"}</span><span className="sm-only">{reading ? "Stop" : "Audio"}</span>
          </button>
          <DisplayMenu />
          <ReadAloudSettingsHost />
        </div>
        <div className="la-topgroup la-panels" role="group" aria-label="Panels">
          <button type="button" id="la-study" className="la-studybtn" onClick={openStudy}>
            <TopIcon d="M8 2.5v3M8 8l2 2M3.5 8a4.5 4.5 0 1 0 9 0 4.5 4.5 0 1 0-9 0" />Study
          </button>
          <button type="button" id="hub-tutor" aria-expanded={tutor} onClick={() => (tutor ? setTutor(false) : shell.openTutor())}>
            <TopIcon d="M2.8 3.5h10.4v7H8.5L5.3 13v-2.5H2.8z" />Tutor
          </button>
          <button type="button" id="la-creator" aria-expanded={creator} onClick={() => (creator ? setCreator(false) : shell.openCreator())}>
            <TopIcon d="M10.6 2.8l2.6 2.6-7.4 7.4-3.2.6.6-3.2zM9.2 4.2l2.6 2.6" />
            <span className="lg-only">Creator</span><span className="sm-only">Edit</span>
          </button>
        </div>
      </header>
      <div className="hub-shell">
        <nav className="hub-side" aria-label="Module navigation" onClick={(e) => { if ((e.target as Element).closest("a")) setSideOpen(false); }}>
          <a className="subj" href={paths.dashboard(id)}>
            <b>{module?.title ?? "Loading…"}</b>
            <span>{module ? [LEVEL_LABEL[module.level] ?? module.level, module.subtitle].filter(Boolean).join(" · ") : ""}</span>
          </a>
          <h4>Learn</h4>
          {sideItem(paths.dashboard(id), "Dashboard", here("dashboard"))}
          {sideItem(paths.learning(id), "My learning", here("learning"), { badge })}
          {sideItem(paths.map(id), "Concept map", here("map"))}
          {sideItem(paths.materials(id), "Materials", here("materials"))}
          <h4>Units</h4>
          {sorted.length ? sorted.map((u) => (
            <SideFrag key={u.id}>{sideItem(paths.unit(id, u.id), u.short || u.title, here("unit", u.id), {
              dot: dotOf(u), cls: u.status === "planned" ? "planned" : undefined, soon: u.status === "planned", title: `${u.title}: ${dotTitle(u)}`,
            })}{!here("unit", u.id) && writingNow(u) && <SectionStrip u={u} href={(sid) => `${paths.unit(id, u.id)}#${sid}`} />}</SideFrag>
          )) : <p className="small mute" style={{ margin: "4px 10px" }}>{module?.status === "building" ? "Units appear here as they are planned." : "No units yet."}</p>}
          {!!module?.goals.length && (
            <details className="la-sidegrp" open={route.name === "goal" || undefined}>
              <summary><h4>Goals <span className="la-sidecount">{module.goals.length}</span></h4></summary>
              {module.goals.map((g) => (
                <SideFrag key={g.id}>{sideItem(paths.goal(id, g.id), g.title, here("goal", g.id), { dot: g.status === "done" ? "done" : "goal" })}</SideFrag>
              ))}
            </details>
          )}
          <h4>This module</h4>
          {sideItem(paths.tools(id), "Tools", here("tools"))}
          {sideItem(paths.engagement(id), "Engagement", here("engagement"), { title: "What the module has learned about you, with privacy controls" })}
        </nav>
        <div className="hub-main" ref={mainRef}>
          {error && !module ? (
            <main id="main">
              <div className="page-head"><div className="wrap">
                {legacy ? <>
                  <h1>This space is from an earlier version</h1>
                  <p className="lead">Made before modules existed. Converting keeps everything.</p>
                  <p><button type="button" className="btn" disabled={converting} onClick={async () => {
                    setConverting(true);
                    try { await mapi.convert(id); setLegacy(false); setError(""); await refresh(); }
                    catch (e) { setError(errText(e, "This space couldn't be converted.")); setLegacy(false); }
                    finally { setConverting(false); }
                  }}>{converting ? "Converting" : "Convert to a module"}</button></p>
                </> : <>
                  <h1>This module couldn't be opened</h1>
                  <p className="lead">{error}</p>
                </>}
                <p><a href="/modules">Back to your modules</a></p>
              </div></div>
            </main>
          ) : <FeedbackSpace.Provider value={id}>{children}</FeedbackSpace.Provider>}
        </div>
        {toc.length > 1 && (
          <aside className="hub-rail" aria-label="On this page"><h4>On this page</h4><nav>{tocLinks()}</nav></aside>
        )}
      </div>
      <div className="hub-scrim" onClick={() => setSideOpen(false)} />
      <ReadAloudBar className="ra-float" title="Now reading" />
      <StudyLayer />
      <TutorDock open={tutor} onClose={() => setTutor(false)} spaceId={id} about={about} aboutKey={aboutKey} />
      <CreatorDrawer open={creator} onClose={() => setCreator(false)} module={module} onChanged={refresh} prefill={prefill} />
    </ShellContext.Provider>
  );
}

/** 16px line icon for the top bar (decorative: every button keeps a text label, visible or screen-reader only). */
function TopIcon({ d, fill }: { d: string; fill?: boolean }) {
  return <svg className="la-ti" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false" fill={fill ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>;
}

function SideFrag({ children }: { children: ReactNode }) { return <>{children}</>; }

const SEC_DOT: Record<string, string> = { ready: "done", writing: "gen", failed: "failed", planned: "" };
const SEC_LABEL: Record<string, string> = { ready: "written", writing: "being written", failed: "couldn't be written", planned: "planned" };
const secStatus = (s: string) => (s === "generating" ? "planned" : s);

/** The whole course structure in the sidebar: one small dot per section of a unit (written, writing, planned, failed),
 *  each a link to its section. Shown while a unit is still being written. */
export function SectionStrip({ u, href }: { u: UnitSummary; href: (sectionId: string) => string }) {
  const secs = u.sections ?? [];
  if (!secs.length || (u.sections_ready ?? 0) >= secs.length) return null;
  return (
    <div className="la-side-secs" aria-label={`${u.short || u.title}: ${u.sections_ready ?? 0} of ${secs.length} sections written`}>
      {secs.map((s) => {
        const st = secStatus(s.status);
        return <a key={s.id} href={href(s.id)} className={`dot${SEC_DOT[st] ? ` ${SEC_DOT[st]}` : ""}`} title={`${s.nav}: ${SEC_LABEL[st] ?? st}`} aria-label={`${s.nav}: ${SEC_LABEL[st] ?? st}`} />;
      })}
      <small>{u.sections_ready ?? 0}/{secs.length}</small>
    </div>
  );
}
