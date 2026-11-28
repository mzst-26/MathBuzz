// Pure helpers for the improvement UI: a section as comparable pieces (for Compare), which version is "before",
// and the status line. No React here, so they are easy to test.
import type { Block, Step } from "../lib/module";
import { describeVisual } from "../unit/visuals";
import type { RefinedSection, Revision, RefineStatus } from "./api";

export interface Piece { kind: "md" | "code" | "figure" | "check" | "exercise" | "equation"; text: string; fresh?: boolean }
export interface StepPieces { id: string; title: string; pieces: Piece[]; changed: boolean; added?: boolean }

export function blockPieces(b: Block): Piece[] {
  switch (b.type) {
    case "md": case "note": case "warn": case "worked": case "goal":
      return [{ kind: "md", text: (b.type === "goal" && b.title ? `**${b.title}.** ` : b.type === "worked" ? "**Worked example.** " : "") + (b.text ?? "") }];
    case "equation": return [{ kind: "equation", text: b.tex ?? "" }, ...(b.say ? [{ kind: "md" as const, text: `_Read as:_ ${b.say}` }] : [])];
    case "table": return [{ kind: "md", text: `Table: ${(b.columns ?? []).join(" | ")}` }];
    case "code": return [{ kind: "code", text: b.code ?? "" }];
    case "visual": return b.visual ? [{ kind: "figure", text: describeVisual(b.visual) || b.visual.title || "A figure" }] : [];
    case "check": return b.question ? [{ kind: "check", text: b.question.prompt }] : [];
    case "exercise": return b.exercise ? [{ kind: "exercise", text: `${b.exercise.title}: ${b.exercise.prompt}` }] : [];
    default: return [];
  }
}

const key = (st: Step | undefined) => (st ? JSON.stringify([st.title, st.level, st.blocks]) : "");

/** The steps of ``sec`` as readable pieces; ``changed`` marks steps that differ from the same step id in ``other``. */
export function sectionPieces(sec: RefinedSection | null | undefined, other?: RefinedSection | null): StepPieces[] {
  const others = new Map((other?.steps ?? []).map((s) => [s.id, s]));
  return (sec?.steps ?? []).map((st) => {
    const o = others.get(st.id);
    const seen = new Set((o?.blocks ?? []).flatMap(blockPieces).map((p) => p.kind + "\u0000" + p.text));
    const changed = !!other && key(st) !== key(o);
    // a piece that the other version's same step does not have is marked (new on the right, gone on the left)
    const pieces = st.blocks.flatMap(blockPieces).map((p) => (changed && !seen.has(p.kind + "\u0000" + p.text) ? { ...p, fresh: true } : p));
    return { id: st.id, title: st.title, pieces, changed, added: !!other && !o };
  });
}

/** The panel as one line (figure beside the steps). */
export function panelLine(sec: RefinedSection | null | undefined): string {
  return sec?.panel ? describeVisual(sec.panel) || sec.panel.title || "" : "";
}

/** The version to compare the current one with: the newest earlier version that is not the one on the page. */
export function earlierOf(revs: Revision[]): Revision | null {
  const cur = revs.find((r) => r.current);
  const older = revs.filter((r) => !r.current && (!cur || r.rev < cur.rev));
  return (older.length ? older : revs.filter((r) => !r.current)).sort((a, b) => b.rev - a.rev)[0] ?? null;
}

export function currentOf(revs: Revision[]): Revision | null {
  return [...revs].sort((a, b) => b.rev - a.rev).find((r) => r.current) ?? null;
}

const GB = (n: number) => `${n.toFixed(n >= 10 ? 0 : 1)} GB`;

/** One line for the dashboard: what the improver is doing and why. */
export function statusLine(s: RefineStatus | null): string {
  if (!s) return "Checking…";
  if (!s.enabled) return "Off. Turn it on to let local models improve sections while you're away.";
  return s.message || "Waiting.";
}

export function memoryLine(s: RefineStatus | null): string {
  if (!s || !s.memory.total) return "";
  return `${GB(s.memory.available_gb)} free of ${GB(s.memory.total_gb)}; ${GB(s.budget_gb)} usable after keeping ${GB(s.keep_free_gb)} free.`;
}

export function modelsLine(s: RefineStatus | null): string {
  if (!s) return "";
  const m = s.models;
  const parts: string[] = [];
  if (m.explain) parts.push(`Explanations and visuals: ${m.explain}`);
  if (m.code && m.code !== m.explain) parts.push(`code: ${m.code}`);
  if (m.judge) parts.push(`judge: ${m.judge}`);
  return parts.length ? parts.join(" · ") : "No installed model fits in the memory that is free now.";
}

export function ago(t: number, now = Date.now() / 1000): string {
  const d = Math.max(0, now - t);
  if (d < 90) return "just now";
  if (d < 3600) return `${Math.round(d / 60)} min ago`;
  if (d < 86400 * 1.5) return `${Math.round(d / 3600)} h ago`;
  return `${Math.round(d / 86400)} days ago`;
}
