// Quick action chips of the tutor. The list comes from the module's assistant profile (GET /spaces/{id}/tutor/quick);
// these defaults (the general profile) are used until it loads or when it cannot be read. The prompt of each chip
// stays on the server: the dock sends the chip id, and the label is what the student sees as their message.
import type { Chip } from "./api";

export const DEFAULT_CHIPS: Chip[] = [
  { id: "general.simpler", label: "Explain more simply", kind: "ask", strategy: "intuition" },
  { id: "general.numeric-example", label: "Give a small numeric example", kind: "ask", strategy: "worked_example" },
  { id: "general.quiz-me", label: "Quiz me on this", kind: "quiz", strategy: null },
  { id: "general.draw-it", label: "Draw it", kind: "draw", strategy: null },
  { id: "general.goal", label: "How does this connect to my goal?", kind: "ask", strategy: null },
];

/** Reasons offered after 👎 (backend tutor/adapt.py `reasons`). */
export const REASONS: [string, string][] = [
  ["wrong", "Wrong"], ["long", "Too long"], ["hard", "Too hard"], ["offtopic", "Off-topic"], ["page", "Didn't follow the page"],
];

/** Quiz mode stays on after "Quiz me on this" until another chip is pressed (Study Hub `seg.quiz`). */
export function nextQuizMode(current: boolean, chip: Chip | null): boolean {
  if (!chip) return current;
  return chip.kind === "quiz";
}

/** What "Draw it" draws: the selection or the student's last own question, else the step title. */
export function drawFocus(lastQuestion: string, stepTitle: string | undefined): string {
  return (lastQuestion || stepTitle || "this step").slice(0, 600);
}

/** The actions offered on a selection. "draw" runs the Draw it flow, "improve" files a request with the background
 *  improver, the others are ordinary turns whose instructions stay on the server (tutor/selection.py actionRules). */
export type SelAction = "simpler" | "deeper" | "example" | "exercise" | "draw" | "improve" | "related";
export const SEL_ACTIONS: { id: SelAction; label: string }[] = [
  { id: "simpler", label: "Explain simpler" }, { id: "deeper", label: "Go deeper" }, { id: "example", label: "Give an example" },
  { id: "exercise", label: "Give me an exercise" }, { id: "draw", label: "Draw it" },
  { id: "improve", label: "Improve this material" }, { id: "related", label: "Related concepts" },
];

/** The quote shown in the chat for a selection: the text (cut), or the figure summary. */
export function quoteOf(a: { text: string; specSummary: string; kind: string }): string {
  const t = (a.text || a.specSummary).replace(/\s+/g, " ").trim();
  return t.length > 220 ? `${t.slice(0, 217)}...` : t;
}
