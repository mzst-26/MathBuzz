// Tutor API client: model picker, Models scoreboard, Compare, Draw it, quick actions and memory.
// The chat itself still goes through moduleApi.ask (module/client.ts mapi), extended with model, chip, page and step.
import { req, stream, type StreamEvent } from "../lib/api";
import { isMock } from "../module/mock";
import { mockTutorApi } from "./mockTutor";
import type { SelectionAnchor } from "../unit/selection";

export interface ModelCard { id: string; name: string; parameter_size: string; size_bytes: number }
export interface ModelList { models: ModelCard[]; default: string | null; auto: string | null; auto_name: string; compare_ok: boolean }
export interface BoardRow {
  id: string; name: string; in_use: boolean; auto_pick: boolean; up: number; n: number; rate: number; games: number;
  win_rate: number | null; elo: number; speed: number | null; score: number; ratings: number;
}
export interface AdaptRule { reason: string; label: string; n: number; action: string }
export interface Board { models: BoardRow[]; auto: string | null; in_use: string | null; auto_line: string; adjustments: { model: string; name: string; rules: AdaptRule[] }[] }
export interface Chip { id: string; label: string; kind: "ask" | "quiz" | "draw"; strategy: string | null }
export type MemKind = "preference" | "fact-about-me" | "misconception" | "good-answer" | "note";
export interface MemItem {
  id: string; kind: MemKind; label: string; text: string; source: string; page: string; step: string; used: number;
  pinned: boolean; created: number; last: number | null; shared: boolean;
}
export interface MemoryList { items: MemItem[]; count: number; matches: number; cap: number; learner: string[] }
export type ChartSpec =
  | { type: "function"; title: string; expr: string; x: [number, number]; points: [number, number][]; xlabel: string; ylabel: string }
  | { type: "points"; title: string; points: [number, number][]; xlabel: string; ylabel: string }
  | { type: "bars"; title: string; labels: string[]; values: number[] }
  | { type: "flow"; title: string; nodes: string[]; edges: [number, number, string][] };
export interface DrawResult { spec: ChartSpec; message_id: string; content: string; model: string | null }
export interface FeedbackResult { ok: boolean; model?: string | null; name?: string; adapted?: string[]; remembered?: boolean }
export type Vote = "A" | "B" | "both" | "neither";
export interface VoteResult { vote: Vote; a_model: string; b_model: string; a_name: string; b_name: string; winner: string | null }
export type SelectionAsk = SelectionAnchor & { action?: string };
export interface AskExtra { model?: string | null; chip?: string | null; page?: string; step?: string; mode?: "guide" | "quiz"; selection?: SelectionAsk | null }
export interface CompareBody extends AskExtra { text: string; concept_id: string | null; context: string; strategy?: string | null }
/** Events of the tutor streams beyond lib/api StreamEvent: memory commands and the two Compare sides. */
export type TutorEvent =
  | Exclude<StreamEvent, { type: "token" } | { type: "done" }>
  | { type: "stage"; id: string; text: string; model?: string; device?: string }
  | { type: "memory_saved"; ok: boolean; text: string; id?: string }
  | { type: "compare_side"; side: "A" | "B" }
  | { type: "side_done"; side: "A" | "B" }
  | { type: "token"; text: string; side?: "A" | "B" }
  | { type: "done"; message_id: string | null; content: string; content_b?: string; compare_id?: string; model?: string | null; mode?: string; memory_only?: boolean };

const enc = encodeURIComponent;

export const realTutorApi = {
  models: () => req<ModelList>("GET", "/tutor/models"),
  board: (pinned: string) => req<Board>("GET", `/tutor/board${pinned ? `?model=${enc(pinned)}` : ""}`),
  resetAdapt: (model: string) => req<{ ok: boolean }>("POST", "/tutor/adapt/reset", { model }),
  quick: (spaceId: string) => req<{ chips: Chip[] }>("GET", `/spaces/${enc(spaceId)}/tutor/quick`),
  /** One chat turn (the existing chat endpoint, with the picker's model, a chip, the unit and step for memory). */
  ask: (spaceId: string, text: string, conceptId: string | null, context: string, extra: AskExtra, onEvent: (e: TutorEvent) => void, signal?: AbortSignal, strategy?: string | null) =>
    stream(`/spaces/${enc(spaceId)}/chat`, { text, mode: extra.mode ?? "guide", concept_id: conceptId, context, strategy: strategy ?? null, model: extra.model || null, chip: extra.chip ?? null, page: extra.page ?? "", step: extra.step ?? "", selection: extra.selection ?? null }, onEvent as (e: StreamEvent) => void, signal),
  compare: (spaceId: string, body: CompareBody, onEvent: (e: TutorEvent) => void, signal?: AbortSignal) =>
    stream(`/spaces/${enc(spaceId)}/tutor/compare`, { ...body, model: body.model || null, mode: body.mode ?? "guide" }, onEvent as (e: StreamEvent) => void, signal),
  /** Asks the background improver to rework the section of a selection (backend route: see docs/tasks/S4.md). */
  improve: (a: SelectionAnchor, note = "") =>
    req<{ ok: boolean; queued: boolean }>("POST", `/units/${enc(a.unitId)}/sections/${enc(a.sectionId)}/improve-request`,
      { stepId: a.stepId, blockIndex: a.blockIndex, kind: a.kind, text: a.text.slice(0, 600), note: note.slice(0, 300) }),
  vote: (compareId: string, vote: Vote) => req<VoteResult>("POST", `/tutor/compare/${enc(compareId)}/vote`, { vote }),
  draw: (spaceId: string, body: { focus: string; context: string; model?: string | null; page?: string; step?: string }) =>
    req<DrawResult>("POST", `/spaces/${enc(spaceId)}/tutor/draw`, { ...body, model: body.model || null }),
  feedback: (spaceId: string, messageId: string, value: 1 | -1, reasons?: string[], note?: string) =>
    req<FeedbackResult>("POST", `/spaces/${enc(spaceId)}/feedback`, reasons ? { message_id: messageId, value, reasons, note: note ?? "" } : { message_id: messageId, value }),
  memory: (spaceId: string, q = "") => req<MemoryList>("GET", `/spaces/${enc(spaceId)}/tutor/memory${q ? `?q=${enc(q)}` : ""}`),
  addMemory: (spaceId: string, kind: MemKind, text: string, page = "", step = "") =>
    req<{ item: MemItem; added: boolean }>("POST", `/spaces/${enc(spaceId)}/tutor/memory`, { kind, text, page, step }),
  changeMemory: (spaceId: string, id: string, change: { text?: string; pinned?: boolean }) =>
    req<{ item: MemItem }>("PATCH", `/spaces/${enc(spaceId)}/tutor/memory/${enc(id)}`, change),
  deleteMemory: (spaceId: string, id: string) => req<{ ok: boolean }>("DELETE", `/spaces/${enc(spaceId)}/tutor/memory/${enc(id)}`),
  forgetMemory: (spaceId: string) => req<{ ok: boolean; deleted: number }>("POST", `/spaces/${enc(spaceId)}/tutor/memory/forget`),
  /** The memory as JSON (downloaded by the Memory view as tutor-memory.json; a plain link would not carry the token). */
  exportMemory: (spaceId: string) => req<{ v: number; items: MemItem[] }>("GET", `/spaces/${enc(spaceId)}/tutor/memory/export`),
  remember: (spaceId: string, messageId: string) => req<{ item: MemItem }>("POST", `/spaces/${enc(spaceId)}/tutor/remember`, { message_id: messageId }),
};

export type TutorApi = typeof realTutorApi;

/** The tutor API in use (decided per call so ?mock=1 works without a reload). */
export const tutorApi: TutorApi = new Proxy({} as TutorApi, {
  get: (_t, k: string) => (isMock() ? mockTutorApi : realTutorApi)[k as keyof TutorApi],
});
