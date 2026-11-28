// Tiny history router for the module UI. Routes are plain paths; the per-launch API token stays in lib/api.ts.
import { useEffect, useState } from "react";

export type Route =
  | { name: "home" }
  | { name: "mathbuzz" }
  | { name: "diagnostic" }
  | { name: "mbpath" }
  | { name: "learn"; skillId: string; test: boolean }
  | { name: "dashboard"; id: string }
  | { name: "unit"; id: string; unitId: string }
  | { name: "map"; id: string }
  | { name: "learning"; id: string }
  | { name: "goal"; id: string; goalId: string }
  | { name: "materials"; id: string }
  | { name: "tools"; id: string }
  | { name: "engagement"; id: string }
  | { name: "import" }
  | { name: "installs" }
  | { name: "redirect"; to: string }
  | { name: "notfound"; path: string };

const dec = (s: string) => { try { return decodeURIComponent(s); } catch { return s; } };

/** Parse a pathname (no query or hash) into a route. */
export function parseRoute(pathname: string): Route {
  const clean = pathname.replace(/\/{2,}/g, "/").replace(/\/+$/, "") || "/";
  if (clean === "/" || clean === "/index.html") return { name: "mathbuzz" };
  if (clean === "/modules") return { name: "home" };
  const p = clean.split("/").slice(1).map(dec);
  if (clean === "/diagnostic") return { name: "diagnostic" };
  if (clean === "/path") return { name: "mbpath" };
  if (p[0] === "learn" && p[1] && p.length === 2) return { name: "learn", skillId: p[1], test: false };
  if (p[0] === "learn" && p[1] && p.length === 3 && p[2] === "test") return { name: "learn", skillId: p[1], test: true };
  if (clean === "/import") return { name: "import" };
  if (clean === "/installs") return { name: "installs" };
  if (p[0] === "s" && p[1] && p.length === 2) return { name: "redirect", to: `/m/${encodeURIComponent(p[1])}` };
  if (p[0] !== "m" || !p[1]) return { name: "notfound", path: pathname };
  const id = p[1];
  if (p.length === 2) return { name: "dashboard", id };
  if (p.length === 3) {
    if (p[2] === "map") return { name: "map", id };
    if (p[2] === "learning") return { name: "learning", id };
    if (p[2] === "materials") return { name: "materials", id };
    if (p[2] === "tools") return { name: "tools", id };
    if (p[2] === "engagement") return { name: "engagement", id };
  }
  if (p.length === 4 && p[2] === "u" && p[3]) return { name: "unit", id, unitId: p[3] };
  if (p.length === 4 && p[2] === "g" && p[3]) return { name: "goal", id, goalId: p[3] };
  return { name: "notfound", path: pathname };
}

/** Build paths (always encoded). */
export const paths = {
  home: () => "/modules",
  mathbuzz: () => "/",
  learn: (skillId: string, test = false) => `/learn/${encodeURIComponent(skillId)}${test ? "/test" : ""}`,
  diagnostic: (goal?: string | null) => `/diagnostic${goal ? `?goal=${encodeURIComponent(goal)}` : ""}`,
  mbpath: () => "/path",
  dashboard: (id: string) => `/m/${encodeURIComponent(id)}`,
  unit: (id: string, unitId: string, anchor?: string) => `/m/${encodeURIComponent(id)}/u/${encodeURIComponent(unitId)}${anchor ? `#${anchor}` : ""}`,
  map: (id: string) => `/m/${encodeURIComponent(id)}/map`,
  learning: (id: string, anchor?: string) => `/m/${encodeURIComponent(id)}/learning${anchor ? `#${anchor}` : ""}`,
  goal: (id: string, goalId: string) => `/m/${encodeURIComponent(id)}/g/${encodeURIComponent(goalId)}`,
  materials: (id: string) => `/m/${encodeURIComponent(id)}/materials`,
  tools: (id: string) => `/m/${encodeURIComponent(id)}/tools`,
  engagement: (id: string) => `/m/${encodeURIComponent(id)}/engagement`,
  import: () => "/import",
  installs: () => "/installs",
};

const EVT = "la:navigate";

export function navigate(to: string, opts: { replace?: boolean } = {}): void {
  const cur = location.pathname + location.search + location.hash;
  if (to === cur) { scrollToHash(location.hash); return; }
  if (opts.replace) history.replaceState(null, "", to); else history.pushState(null, "", to);
  window.dispatchEvent(new Event(EVT));
}

export interface Loc { pathname: string; hash: string; key: number }

let counter = 0;
const read = (): Loc => ({ pathname: location.pathname, hash: location.hash, key: ++counter });

/** Current location; re-renders on push/replace/back/forward. */
export function useLocation(): Loc {
  const [loc, setLoc] = useState<Loc>(read);
  useEffect(() => {
    const on = () => setLoc(read());
    window.addEventListener("popstate", on);
    window.addEventListener(EVT, on);
    return () => { window.removeEventListener("popstate", on); window.removeEventListener(EVT, on); };
  }, []);
  return loc;
}

/** Intercept clicks on same-origin <a href="/..."> so in-app links don't reload the page. */
export function useLinkInterception(): void {
  useEffect(() => {
    const on = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as Element | null)?.closest?.("a");
      if (!a || a.target || a.hasAttribute("download") || a.dataset.native !== undefined) return;
      const href = a.getAttribute("href") ?? "";
      if (!href.startsWith("/") || href.startsWith("//") || href.startsWith("/api/")) return;
      e.preventDefault();
      navigate(href);
    };
    document.addEventListener("click", on);
    return () => document.removeEventListener("click", on);
  }, []);
}

/** Scroll to an anchor, retrying while async content (a unit page) renders. */
export function scrollToHash(hash: string, tries = 30): void {
  const id = dec(hash.replace(/^#/, ""));
  if (!id) return;
  const el = document.getElementById(id);
  if (el) { el.scrollIntoView({ block: "start" }); return; }
  if (tries > 0) setTimeout(() => scrollToHash(hash, tries - 1), 120);
}
