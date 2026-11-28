//Subject assistants (docs/research/ASSISTANTS.md): the typed client for backend/learnanything/api/assistants.py.
import { req } from "../lib/api";

export interface WorkflowStep { step: string; label: string; minutes: number }
export interface ToolRef { id: string; name: string }
export interface AssistantCardData {
  id: string; name: string; title: string; summary: string; kind: "subject" | "overlay" | "fallback";
  extends: string | null; differences: string[]; workflow: WorkflowStep[]; tools: ToolRef[]; checks: string[];
  quick_actions: string[]; avoid: string[];
  automatic?: boolean; model?: string | null; trained?: boolean; modelRoles?: string[]; visuals?: string[];
}
export type PickMethod = "clear" | "blend" | "ambiguous" | "general" | "model" | "student";
export interface AssistantOverride { profile?: string; secondary?: string; exam?: boolean }
export interface QuickAction { id: string; label: string; strategy: string; tool: string }
export interface ModuleAssistant {
  module_id: string; primary: string; secondary: string | null; overlay: string | null; method: PickMethod;
  method_text: string; source: "auto" | "student"; label: string; why: string[]; exam_why: string[];
  scores: { id: string; score: number }[]; override: AssistantOverride;
  card: AssistantCardData; secondary_card: AssistantCardData | null; overlay_card: AssistantCardData | null;
  quick_actions: QuickAction[]; tools: ToolRef[];
}
/** POST body: "auto" or null puts that part back to the automatic choice; secondary "none" removes it. */
export interface AssistantChoice { profile?: string; secondary?: string | null; exam?: boolean | null }

export interface AssistantsApi {
  list: () => Promise<{ assistants: AssistantCardData[] }>;
  get: (moduleId: string) => Promise<ModuleAssistant>;
  set: (moduleId: string, choice: AssistantChoice) => Promise<ModuleAssistant>;
}

const enc = encodeURIComponent;
export const assistantsApi: AssistantsApi = {
  list: () => req("GET", "/assistants"),
  get: (m) => req("GET", `/modules/${enc(m)}/assistant`),
  set: (m, choice) => req("POST", `/modules/${enc(m)}/assistant`, choice),
};
