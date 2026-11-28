// MathBuzz API client (docs/MATHBUZZ_CONTRACT.md). Real calls go through req() in lib/api.ts.
// Set localStorage "mathbuzz:mock" = "1" to use the small in-file mock instead (development only).
import { apiToken, req } from "../lib/api";
import type { Lang } from "./i18n";
import { mock } from "./mock";

export interface Param { name: string; min: number; max: number; value: number; step: number }
export type Widget =
  | { kind: "function"; expr: string; params: Param[]; xmin: number; xmax: number; ymin: number; ymax: number; points?: string[] }
  | { kind: "fraction"; num: number; den: number; maxDen: number }
  | { kind: "numberline"; min: number; max: number; a: number; b: number; op: string }
  | { kind: "vectors3d"; [k: string]: unknown }
  | { kind: "surface3d"; [k: string]: unknown };
export interface Task { text: string; target: { param?: string; value?: number; passesThrough?: [number, number]; vertex?: [number, number]; num?: number; den?: number; result?: number; [k: string]: unknown } }
export interface Skill { id: string; title: string; idea: string; prereqs: string[]; widget: Widget; tasks: Task[] }
export interface Question { id: string; skill: string; prompt: string; kind: string }
export interface PathItem { skill: string; title: string; p: number; status: "known" | "next" | "later"; correct?: number; asked?: number }
export interface Progress { asked: number; max: number }
export interface DiagStart { sessionId: string; question: Question; progress: Progress }
export interface DiagAnswer { correct: boolean; done: boolean; question?: Question; progress: Progress; path?: PathItem[]; mastery?: Record<string, number> }
export interface State { path: PathItem[]; mastery: Record<string, number>; goal: string | null }
export interface CheckResult { correct: boolean; steps?: string[]; mastery: Record<string, number>; path: PathItem[] }
export interface HintResult { hint: string; model: string; ms: number; source: "model" | "canned"; prereq?: { skill: string; title: string } }

const useMock = () => { try { return localStorage.getItem("mathbuzz:mock") === "1"; } catch { return false; } };
const B = "/mathbuzz";
/** The saved progress as a json blob; the token travels in the header, so this cannot be a plain link. */
export async function exportProgress(): Promise<Blob> {
  const r = await fetch(`/api${B}/export`, { headers: { "x-la-token": apiToken() } });
  if (!r.ok) throw new Error(`Request failed (${r.status})`);
  return r.blob();
}

export const mb = {
  deleteProgress: () => useMock() ? Promise.resolve({ ok: true }) : req<{ ok: boolean }>("DELETE", `${B}/state`),
  skills: (lang: Lang) => useMock() ? mock.skills(lang) : req<{ skills: Skill[] }>("GET", `${B}/skills?lang=${lang}`),
  start: (goal: string | null, lang: Lang) => useMock() ? mock.start(goal) : req<DiagStart>("POST", `${B}/diagnostic/start`, { goal, lang }),
  answer: (sessionId: string, questionId: string, answer: string) =>
    useMock() ? mock.answer(questionId, answer) : req<DiagAnswer>("POST", `${B}/diagnostic/answer`, { sessionId, questionId, answer }),
  state: (lang: Lang) => useMock() ? mock.state() : req<State>("GET", `${B}/state?lang=${lang}`),
  quiz: (skillId: string, lang: Lang) => useMock() ? mock.quiz(skillId) : req<{ questions: Question[] }>("GET", `${B}/quiz/${encodeURIComponent(skillId)}?lang=${lang}`),
  check: (questionId: string, answer: string, lang: Lang) => useMock() ? mock.check(questionId, answer) : req<CheckResult>("POST", `${B}/check`, { questionId, answer, lang }),
  hint: (questionId: string, answer: string, lang: Lang) => useMock() ? mock.hint() : req<HintResult>("POST", `${B}/hint`, { questionId, answer, lang }),
  hintFeedback: (questionId: string, hint: string, model: string, helpful: boolean) =>
    useMock() ? Promise.resolve({ ok: true }) : req<{ ok: boolean }>("POST", `${B}/hint/feedback`, { questionId, hint, model, helpful }),
  reveal: (questionId: string, lang: Lang) => useMock() ? mock.reveal(questionId) : req<{ answer: string; steps?: string[] }>("GET", `${B}/answer/${encodeURIComponent(questionId)}?lang=${lang}`),
};
