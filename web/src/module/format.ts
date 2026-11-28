// Small formatting helpers shared by the module screens (dates as in the Study Hub: "11 Jan 2027").
import type { Goal, Module, UnitSummary } from "../lib/module";

export const fmtDate = (epochSec: number): string =>
  new Date(epochSec * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const daysTo = (epochSec: number, now = Date.now()): number => Math.ceil((epochSec * 1000 - now) / 864e5);

export function daysLabel(epochSec: number, now = Date.now()): string {
  const d = daysTo(epochSec, now);
  if (d < 0) return `${-d} day${d === -1 ? "" : "s"} ago`;
  if (d === 0) return "today";
  return `${d} day${d === 1 ? "" : "s"}`;
}

export const pct = (v: number): number => Math.round(Math.max(0, Math.min(1, v || 0)) * 100);

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const GOAL_KIND: Record<Goal["kind"], string> = { assessment: "Assessment", project: "Project", exam: "Exam", milestone: "Milestone" };

export const LEVEL_LABEL: Record<string, string> = {
  beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced", unknown: "Any level", "": "Any level",
};

export function unitChip(u: UnitSummary): { text: string; cls: string } {
  if (u.status === "failed") return { text: "failed", cls: "failed" };
  if (u.status === "outlined") return writingNow(u)
    ? { text: `writing ${u.sections_ready ?? 0}/${u.sections_total ?? 0}`, cls: "draft" }
    : { text: `${u.sections_ready ?? 0}/${u.sections_total ?? 0} ready`, cls: "" };
  if (u.status === "generating") return { text: `writing ${pct(u.progress)}%`, cls: "draft" };
  if (u.status === "planned") return { text: "soon", cls: "" };
  if (u.studied) return { text: "studied", cls: "done" };
  return { text: "ready", cls: "ready" };
}

export function unitLabel(u: UnitSummary): string {
  return `${u.kind === "lab" ? "Lab" : u.kind === "project" ? "Project" : "Unit"} ${u.position}`;
}

/** The unit that teaches a concept (first match by position). */
export function unitForConcept(m: Module, conceptId: string | undefined | null): UnitSummary | undefined {
  if (!conceptId) return undefined;
  return [...m.units].sort((a, b) => a.position - b.position).find((u) => u.concept_ids.includes(conceptId));
}

export const isGenerating = (m: Module | null): boolean =>
  !!m && (m.status === "building" || !!m.build || m.units.some((u) => u.status === "generating" || u.status === "outlined"));

/** A section of this unit is being written right now (old-style units: "generating"). */
export const writingNow = (u: UnitSummary): boolean =>
  u.status === "generating" || (u.sections ?? []).some((s) => s.status === "writing");

/** Sections written so far, for "4/6 sections ready" bars (0/0 before the outline exists). */
export const sectionsOf = (u: UnitSummary): { ready: number; total: number } =>
  ({ ready: u.sections_ready ?? 0, total: u.sections_total ?? 0 });

/** Palette index → CSS variable / tag class (graph unit colour, 0-based). */
export const colourVar = (i: number) => `var(--c${(((i % 5) + 5) % 5) + 1})`;
export const tagClass = (i: number) => `t${(((i % 5) + 5) % 5) + 1}`;
