//Plain-text helpers for the assistant badge, picker and card (kept apart so they are easy to test).
import type { AssistantChoice, ModuleAssistant } from "./api";

//the picker state: which assistant, which second one, and the exam coach
export interface PickerState { profile: string; secondary: string; exam: "auto" | "on" | "off" }

//the words after "Assistant:" on the badge
export function badgeText(a: ModuleAssistant | null): string {
  if (!a) return "loading";
  return a.label || a.card.title;
}

//one line saying why this assistant was picked
export function whyLine(a: ModuleAssistant): string {
  if (a.source === "student") return "You chose this assistant.";
  const words = a.why.slice(0, 3).map((w) => `“${w}”`).join(", ");
  return words ? `${a.method_text}: ${words}.` : `${a.method_text}.`;
}

//the picker state that matches what the module has now
export function pickerStateOf(a: ModuleAssistant): PickerState {
  const o = a.override ?? {};
  const exam = o.exam === true ? "on" : o.exam === false ? "off" : "auto";
  return { profile: o.profile ?? "auto", secondary: o.secondary ?? "auto", exam };
}

//the POST body for a picker state
export function choiceOf(s: PickerState): AssistantChoice {
  return {
    profile: s.profile,
    secondary: s.secondary === "auto" ? null : s.secondary,
    exam: s.exam === "auto" ? null : s.exam === "on",
  };
}

//"5 min" or "" for a workflow step
export function minutesText(n: number): string {
  return n > 0 ? `${n} min` : "";
}

//the fallback model a specialist uses until its own tiny model is trained
export const fallbackModel = "qwen3:1.7b";

//the model line of a specialist card
export function modelLine(c: { model?: string | null; trained?: boolean }): string {
  if (!c.model) return "";
  return c.trained ? "Fine-tuned 0.6B model · trained" : `Fine-tuned 0.6B model · not trained yet (uses ${fallbackModel})`;
}

//the roles the tiny model handles, such as "tutor & summaries"
export function rolesText(roles: string[] | undefined): string {
  const names = (roles ?? []).map((r) => (r === "summary" ? "summaries" : r));
  if (names.length === 0) return "";
  return names.length === 1 ? names[0] : names.slice(0, -1).join(", ") + " & " + names[names.length - 1];
}
