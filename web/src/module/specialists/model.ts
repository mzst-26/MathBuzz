// Pure helpers for the Specialists panel: event grouping per unit, sentences and the collapsed summary.
export interface Specialist { id: string; name: string; model: string; installed: boolean }
export interface SpecEvent {
  at: number | string; specialist: string; model: string; role: string;
  target: { id: string; title: string; unit?: { id: string; title: string } | null };
  ms: number; outcome: "ok" | "fallback" | "failed"; note?: string; count?: number;
}
export interface SpecialistsData { specialists: Specialist[]; events: SpecEvent[] }
export interface UnitGroup { unitId: string; title: string; events: SpecEvent[] }

const NUM = (v: number | string) => (typeof v === "number" ? v : Date.parse(v) || 0);
/** "Linear algebra specialist" -> "Linear algebra" */
export const shortName = (n: string): string => n.replace(/\s+specialists?$/i, "").trim();
const unitOf = (e: SpecEvent) => e.target.unit ?? e.target;

/** Events oldest first, grouped by the unit they belong to (a section event carries its unit; an outline's target is the unit). */
export function groupByUnit(events: SpecEvent[]): UnitGroup[] {
  const groups = new Map<string, UnitGroup>();
  for (const e of [...events].sort((a, b) => NUM(a.at) - NUM(b.at))) {
    const u = unitOf(e);
    let g = groups.get(u.id);
    if (!g) groups.set(u.id, (g = { unitId: u.id, title: u.title, events: [] }));
    g.events.push(e);
  }
  return [...groups.values()];
}

export const forUnit = (events: SpecEvent[], unitId: string): SpecEvent[] => events.filter((e) => unitOf(e).id === unitId);

export const secs = (ms: number): string => `${(ms / 1000).toFixed(1)} s`;

/** One step of the timeline as a sentence. */
export function describe(e: SpecEvent): string {
  const what = /outline/i.test(e.role) ? "the outline" : `${/section/i.test(e.role) ? "section" : e.role} '${e.target.title}'`;
  if (e.outcome === "fallback") return `fallback to ${e.model} for '${e.target.title}'${e.note ? ` (${e.note})` : ""}`;
  if (e.outcome === "failed") return `${shortName(e.specialist)} specialist failed on ${what}${e.note ? ` (${e.note})` : ""}`;
  return `${shortName(e.specialist)} specialist wrote ${what} (${secs(e.ms)})`;
}

/** "Built by 3 maths specialists · Linear algebra · Calculus · Statistics" */
export function summaryText(specialists: Specialist[]): string {
  const n = specialists.length;
  return `Built by ${n} maths specialist${n === 1 ? "" : "s"} · ${specialists.map((s) => shortName(s.name)).join(" · ")}`;
}

/** Models that stepped in as a fallback (not one of the specialists' own tiny models). */
export const fallbackModels = (d: SpecialistsData): string[] => {
  const own = new Set(d.specialists.map((s) => s.model));
  return [...new Set(d.events.filter((e) => e.outcome === "fallback" && !own.has(e.model)).map((e) => e.model))];
};

export const RUNNING = new Set(["running", "queued", "pending", "active"]);
export const anyRunning = (jobs: { status: string }[]): boolean => jobs.some((j) => RUNNING.has(j.status));
