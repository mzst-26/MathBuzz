// Background improvement (docs/MODULE_SYSTEM.md §9): the typed client for backend/learnanything/api/refine.py.
import { req } from "../lib/api";
import type { Section } from "../lib/module";

export type PassKind = "explain" | "design" | "code" | "checks" | "restore" | "original" | "snapshot" | "rewrite";
export type RefineMode = "light" | "balanced" | "thorough";

/** Stored on an improved section as `section.revision` (the unit page JSON). */
export interface RevisionMeta {
  rev: number; kind: PassKind; label: string; summary: string; at: number; by: "refine" | "student"; restored_from?: number;
}
export type RefinedSection = Section & { revision?: RevisionMeta };

export interface RefineSettings { enabled: boolean; mode: RefineMode; keep_free_gb: number }
export interface RefineStatus extends RefineSettings {
  state: "starting" | "off" | "idle" | "paused" | "working";
  message: string;
  current: { unit_id: string; section_id: string; heading: string; kind: string; label: string; model: string; judge: string | null } | null;
  memory: { total: number; available: number; total_gb: number; available_gb: number; source: string };
  models: { code: string | null; explain: string | null; design: string | null; checks: string | null; judge: string | null };
  budget_gb: number; why: string[]; foreground: string[]; accepted: number; rejected: number;
  installed: { name: string; params_b: number; size_gb: number; kind: string; need_gb: number; loaded: boolean; fits: boolean }[];
}
export interface Scores { old?: Record<string, number>; new?: Record<string, number> }
export interface Revision {
  rev: number; kind: PassKind; label: string; summary: string; models: { writer?: string; judge?: string | null };
  scores: Scores; created_at: number; current: boolean; section: RefinedSection;
}
/** The versions of the section's current chain (a rewrite starts a new chain). `kept_by_student`: the student went back to
 *  an earlier version, so the section is not improved again until they allow it (`allowImprove`). */
export interface SectionRevisions { unit_id: string; section_id: string; current_rev: number | null; kept_by_student?: boolean; revisions: Revision[] }
export interface UnitRevisions { unit_id: string; sections: Record<string, RevisionMeta & { versions: number }> }
export interface Improvement {
  unit_id: string; unit_title: string; section_id: string; heading: string; kind: PassKind; label: string; accepted: boolean;
  reason: string; summary: string; rev: number | null; models: { writer?: string; judge?: string | null }; scores: Scores; created_at: number;
}

export interface RefineApi {
  status: () => Promise<RefineStatus>;
  saveSettings: (s: Partial<RefineSettings>) => Promise<RefineSettings>;
  /** `viewing`: the section on screen (the improver leaves it alone while it is there). */
  unitRevisions: (unitId: string, viewing?: string | null) => Promise<UnitRevisions>;
  revisions: (unitId: string, sectionId: string) => Promise<SectionRevisions>;
  restore: (unitId: string, sectionId: string, rev: number) => Promise<{ ok: boolean; rev: number; changed: boolean }>;
  allowImprove: (unitId: string, sectionId: string) => Promise<{ ok: boolean }>;
  improvements: (moduleId: string) => Promise<{ module_id: string; items: Improvement[] }>;
}

const enc = encodeURIComponent;
export const refineApi: RefineApi = {
  status: () => req("GET", "/refine/status"),
  saveSettings: (s) => req("POST", "/refine/settings", s),
  unitRevisions: (u, viewing) => req("GET", `/units/${enc(u)}/revisions${viewing ? `?viewing=${enc(viewing)}` : ""}`),
  revisions: (u, s) => req("GET", `/units/${enc(u)}/sections/${enc(s)}/revisions`),
  restore: (u, s, rev) => req("POST", `/units/${enc(u)}/sections/${enc(s)}/revisions/${rev}/restore`),
  allowImprove: (u, s) => req("POST", `/units/${enc(u)}/sections/${enc(s)}/revisions/allow-improve`),
  improvements: (m) => req("GET", `/modules/${enc(m)}/improvements`),
};

export const KIND_LABEL: Record<string, string> = {
  explain: "Clearer explanation", design: "Richer visuals", code: "Better code", checks: "Better checks",
  restore: "Earlier version", original: "First version", snapshot: "Earlier version", rewrite: "Written again",
};
