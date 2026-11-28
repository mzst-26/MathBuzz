// Typed client for the local Learn Anything API. Every request carries the per-launch token the server
// injects into the page; the server also checks Host and Origin (see backend api/security.py).

export type Level = "beginner" | "intermediate" | "advanced" | "unknown";
export type Mode = "guide" | "explain" | "quiz";

export interface Space {
  id: string; title: string; goal: string; profile: { level?: Level; intent?: string; wants_plan?: boolean };
  created_at: number; updated_at: number; documents: number; concepts: number; mastered: number;
}
export interface SourceRef {
  n?: number; chunk_id: number; document_id: string; label: string; heading?: string; page?: number | null; excerpt?: string;
}
export interface Message {
  id: string; role: "user" | "assistant"; kind: "chat" | "lesson" | "creator"; content: string; concept_id: string | null;
  meta: { sources?: SourceRef[]; all_sources?: SourceRef[]; strategy?: string; concept?: string; feedback?: number; mode?: Mode };
  created_at: number;
}
export type ConceptState = "new" | "learning" | "struggling" | "mastered";
export interface Misconception { id: string; concept_id?: string; description: string; status: string; count: number; concept?: string }
export interface Concept {
  id: string; key: string; name: string; summary: string; importance: number; position: number; bloom: string;
  origin: string; attempts: number; correct: number; exposures: number; mastery: number; state: ConceptState;
  due_at: number | null; retrievability: number | null; prereqs: string[]; sources?: number; misconceptions?: Misconception[];
}
export interface NextStep {
  kind: "empty" | "learn" | "practise" | "review" | "remediate" | "probe" | "done";
  reason: string; concept?: Concept; misconception?: string; for?: Concept; due_count?: number;
}
export interface MapData { concepts: Concept[]; edges: { src: string; dst: string; weight: number }[]; next: NextStep }
export interface Doc {
  id: string; filename: string; kind: string; size: number; status: "queued" | "processing" | "ready" | "failed";
  error: string | null; pages: number; title: string; summary: string; created_at: number;
  job: { progress: number; message: string; status: string } | null;
}
export interface Job { id: string; kind: string; ref_id: string | null; status: string; progress: number; message: string; error: string | null }
export interface Question {
  id: string; concept_id: string; type: "mcq" | "numeric" | "short"; prompt: string; options: string[]; bloom: string;
  difficulty: string; has_hint: boolean; purpose: string; sources: SourceRef[];
}
export interface Learning {
  mastery_before: number; mastery_after: number; event: "mastered" | "demoted" | null; hypercorrection: boolean;
  next: NextStep; map_revised?: boolean;
}
export interface AnswerResult {
  attempt_id: string; score: number; level: "correct" | "partial" | "incorrect"; feedback: string; explanation: string;
  correct_answer: string; misconception: string; uncertain: boolean; points?: { point: string; met: boolean }[];
  learning: Learning | null;
}
export interface Progress {
  counts: Partial<Record<ConceptState, number>>; total: number; answers: number; accuracy: number | null;
  calibration: Record<"1" | "2" | "3", { n: number; accuracy: number | null }>;
  activity: { day: string; answers: number; accuracy: number }[];
  misconceptions: Misconception[]; strategies: Record<string, { alpha: number; beta: number; mean: number }>;
  due: Concept[]; upcoming: { id: string; name: string; due_at: number; retrievability: number | null }[];
  concepts: Concept[];
}
export interface SystemInfo {
  status: "ready" | "degraded" | "offline" | "unknown"; detail: string; provider: string; fake: boolean;
  roles: Record<"tutor" | "fast" | "vision" | "embed", { model: string | null; reason: string }>;
  installed: string[]; recommended: Record<string, string>; accepts: string[]; max_upload_mb: number;
  /** How coding exercises are checked: run inside an OS sandbox, or reviewed by reading only. */
  exercises?: { mode: "sandbox" | "review"; detail: string };
  /** The local voices. installed/voices/labels/detail: Kokoro (in the browser, ./start --get-voice kokoro).
   *  engines: every engine incl. the server ones (Phonon, Pocket TTS), as GET /api/tts/voices; best: the best installed. */
  voice?: { installed: boolean; voices: string[]; labels?: Record<string, string>; detail: string; engines?: unknown[]; best?: string };
}
export type StreamEvent =
  | { type: "status"; text: string }
  | { type: "space"; title: string; goal: string }
  | { type: "plan_started" }
  | { type: "sources"; sources: SourceRef[] }
  | { type: "token"; text: string }
  | { type: "done"; message_id: string; content: string; next?: NextStep; strategy?: string; lesson_id?: string }
  | { type: "error"; text: string }
  | { type: "end" };

const token = (): string => (typeof document === "undefined" ? "" : document.querySelector<HTMLMetaElement>('meta[name="la-token"]')?.content ?? "");
/** The per-launch API token the server put in the page (for requests made outside req/stream, e.g. lib/voice.ts). */
export const apiToken = token;

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function req<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const init: RequestInit = { method, headers: { "x-la-token": token() }, signal };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    (init.headers as Record<string, string>)["content-type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const r = await fetch(`/api${path}`, init);
  if (!r.ok) {
    let msg = `Request failed (${r.status})`;
    try { msg = (await r.json()).detail ?? msg; } catch { /* not JSON */ }
    throw new ApiError(r.status, typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return r.json() as Promise<T>;
}

/** POST that answers with Server-Sent Events; calls onEvent for each event until the stream ends. */
export async function stream(path: string, body: unknown, onEvent: (e: StreamEvent) => void, signal?: AbortSignal) {
  const r = await fetch(`/api${path}`, {
    method: "POST", signal,
    headers: { "x-la-token": token(), "content-type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok || !r.body) {
    let msg = `Request failed (${r.status})`;
    try { msg = (await r.json()).detail ?? msg; } catch { /* ignore */ }
    throw new ApiError(r.status, msg);
  }
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const frame = buf.slice(0, i);
      buf = buf.slice(i + 2);
      for (const line of frame.split("\n")) {
        if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)) as StreamEvent);
      }
    }
  }
}

export const api = {
  system: () => req<SystemInfo>("GET", "/system"),
  refreshSystem: () => req<SystemInfo>("POST", "/system/refresh"),
  spaces: () => req<Space[]>("GET", "/spaces"),
  createSpace: (title = "New space", goal = "") => req<Space>("POST", "/spaces", { title, goal }),
  space: (id: string) => req<Space>("GET", `/spaces/${id}`),
  patchSpace: (id: string, p: Partial<{ title: string; goal: string; level: Level }>) => req<Space>("PATCH", `/spaces/${id}`, p),
  deleteSpace: (id: string) => req<{ ok: boolean }>("DELETE", `/spaces/${id}`),
  messages: (id: string) => req<Message[]>("GET", `/spaces/${id}/messages`),
  feedback: (id: string, message_id: string, value: 1 | -1) => req("POST", `/spaces/${id}/feedback`, { message_id, value }),
  documents: (id: string) => req<Doc[]>("GET", `/spaces/${id}/documents`),
  upload: (id: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f, f.name));
    return req<{ filename: string; ok: boolean; error?: string; duplicate?: boolean }[]>("POST", `/spaces/${id}/documents`, fd);
  },
  deleteDocument: (docId: string) => req("DELETE", `/documents/${docId}`),
  retryDocument: (docId: string) => req("POST", `/documents/${docId}/retry`),
  chunk: (chunkId: number) => req<{ id: number; document_id: string; heading: string; page: number | null; page_end: number | null; text: string; filename: string; kind: string }>("GET", `/chunks/${chunkId}`),
  map: (id: string) => req<MapData>("GET", `/spaces/${id}/map`),
  next: (id: string) => req<NextStep>("GET", `/spaces/${id}/next`),
  plan: (id: string, goal?: string) => req<{ job_id: string }>("POST", `/spaces/${id}/plan`, { goal }),
  jobs: (id: string) => req<Job[]>("GET", `/spaces/${id}/jobs`),
  patchConcept: (cid: string, p: Partial<{ name: string; summary: string; importance: number }>) => req("PATCH", `/concepts/${cid}`, p),
  deleteConcept: (cid: string) => req("DELETE", `/concepts/${cid}`),
  questions: (id: string, cid: string, purpose = "practice", n = 3, probe_for?: string) =>
    req<Question[]>("POST", `/spaces/${id}/concepts/${cid}/questions`, { purpose, n, probe_for }),
  answer: (qid: string, response: string, confidence: number | null, hints_used: number, elapsed_ms: number) =>
    req<AnswerResult>("POST", `/questions/${qid}/answer`, { response, confidence, hints_used, elapsed_ms }),
  hint: (qid: string) => req<{ hint: string }>("GET", `/questions/${qid}/hint`),
  selfGrade: (attemptId: string, level: "correct" | "partial" | "incorrect") => req<AnswerResult>("POST", `/attempts/${attemptId}/self-grade`, { level }),
  explainBack: (qid: string, explanation: string) => req<{ level: string; feedback: string; uncertain: boolean }>("POST", `/questions/${qid}/explain`, { explanation }),
  resolveMisconception: (mid: string) => req("POST", `/misconceptions/${mid}/resolve`),
  progress: (id: string) => req<Progress>("GET", `/spaces/${id}/progress`),
  fileUrl: (docId: string, page?: number | null) => `/api/documents/${docId}/file${page ? `#page=${page}` : ""}`,
  exportUrl: (id: string) => `/api/spaces/${id}/export`,
};

// ---------------------------------------------------------------- module system (see lib/module.ts, docs/MODULE_SYSTEM.md)
import type { ExerciseResult, Graph, LearningView, Module, QueueItem, StepEventResult, UnitDetail } from "./module";

export interface ModuleCard {
  id: string; title: string; subtitle: string; lead: string; status: "building" | "ready" | "failed" | "legacy" | "needs_context"; created_at?: number; documents?: number;
  units_total: number; units_studied: number; concepts_total: number; concepts_mastered: number;
  next_deadline: { goal_id: string; title: string; due_at: number } | null; updated_at: number;
}

export const moduleApi = {
  list: () => req<ModuleCard[]>("GET", "/modules"),
  create: (request: string, files: File[], prefs: Record<string, string> = {}) => {
    const fd = new FormData();
    fd.append("request", request);
    fd.append("prefs", JSON.stringify(prefs));
    files.forEach((f) => fd.append("files", f, f.name));
    return req<{ id: string }>("POST", "/modules", fd);
  },
  get: (id: string) => req<Module>("GET", `/modules/${id}`),
  remove: (id: string) => req<{ ok: boolean }>("DELETE", `/spaces/${id}`),
  graph: (id: string) => req<Graph>("GET", `/modules/${id}/graph`),
  learning: (id: string) => req<LearningView>("GET", `/modules/${id}/learning`),
  /** viewing: the section the student is looking at; the section queue continues from there. */
  unit: (unitId: string, viewing?: string | null) =>
    req<UnitDetail>("GET", `/units/${unitId}${viewing ? `?viewing=${encodeURIComponent(viewing)}` : ""}`),
  /** "Write this now": a planned (or failed) section moves to the front of the section queue (409 once written). */
  writeNow: (unitId: string, sectionId: string) =>
    req<{ ok: boolean; status: "planned" | "writing"; queue_position: number | null }>("POST", `/units/${unitId}/sections/${encodeURIComponent(sectionId)}/write-now`),
  queue: (id: string) => req<QueueItem[]>("GET", `/modules/${id}/queue`),
  regenerate: (unitId: string, instructions = "", sectionId?: string) =>
    req<{ ok: boolean }>("POST", `/units/${unitId}/regenerate`, { instructions, section_id: sectionId ?? null }),
  studied: (unitId: string, studied: boolean) => req<{ ok: boolean }>("POST", `/units/${unitId}/studied`, { studied }),
  rateStep: (unitId: string, stepId: string, rating: "got" | "shaky" | "lost") =>
    req<{ ok: boolean }>("POST", `/units/${unitId}/steps/${stepId}/rate`, { rating }),
  /** `rev`: the version of the section on screen (-1: the one without revision metadata), so a version held back on
   *  screen while an improved one waits is judged as the student sees it. */
  explainStep: (unitId: string, stepId: string, text: string, rev?: number) =>
    req<StepEventResult>("POST", `/units/${unitId}/steps/${stepId}/explain`, rev === undefined ? { text } : { text, rev }),
  /** One hint for an explanation: level 1 is a nudge, 2 names the missing idea, 3 almost gives the answer. */
  explainHint: (unitId: string, stepId: string, text: string, level: number, rev?: number) =>
    req<{ level: number; hint: string; model: string | null }>("POST", `/units/${unitId}/steps/${stepId}/explain-hint`,
      rev === undefined ? { text, level } : { text, level, rev }),
  creatorHistory: (id: string) => req<Message[]>("GET", `/modules/${id}/creator`),
  /** Streams the creator's reply (SSE). Events: status, token, action {action:{type,...}}, done, error, end. */
  creator: (id: string, text: string, onEvent: (e: StreamEvent | { type: "action"; action: { type: string; [k: string]: unknown } }) => void, signal?: AbortSignal) =>
    stream(`/modules/${id}/creator`, { text }, onEvent as (e: StreamEvent) => void, signal),
  /** Applies a destructive change the creator proposed (remove a unit or goal, rewrite a whole unit). */
  creatorConfirm: (id: string, token: string) => req<{ ok: boolean; actions: { type: string; [k: string]: unknown }[] }>("POST", `/modules/${id}/creator/confirm`, { token }),
  creatorCancel: (id: string, token: string) => req<{ ok: boolean }>("POST", `/modules/${id}/creator/cancel`, { token }),
  /** Turns a space made by an earlier version into a module, reusing its documents. */
  convert: (id: string) => req<{ id: string; status: string }>("POST", `/modules/${id}/convert`),
  /** The learner's answer when research found too little to build the module; the build starts again. */
  retryBuild: (id: string) => req<{ id: string; status: string }>("POST", `/modules/${id}/retry`),
  provideContext: (id: string, text: string) => req<{ id: string; status: string }>("POST", `/modules/${id}/context`, { text }),
  checkExercise: (exerciseId: string, code: string) => req<ExerciseResult>("POST", `/exercises/${exerciseId}/check`, { code }),
  exerciseHint: (exerciseId: string) => req<{ hint: string }>("GET", `/exercises/${exerciseId}/hint`),
  exerciseSolution: (exerciseId: string) => req<{ solution: string; explanation: string }>("GET", `/exercises/${exerciseId}/solution`),
  /** Tutor (the "Ask" dock): the existing chat endpoint, scoped by concept and the step's text. */
  /** strategy: a teaching strategy named by a quick button (intuition, worked_example, analogy, formal); 👍/👎 on
   *  the answer (askFeedback) then rewards it in the learner's strategy bandit. */
  ask: (spaceId: string, text: string, conceptId: string | null, context: string, onEvent: (e: StreamEvent) => void, signal?: AbortSignal, strategy?: string) =>
    stream(`/spaces/${spaceId}/chat`, { text, mode: "guide", concept_id: conceptId, context, strategy: strategy ?? null }, onEvent, signal),
  /** 👍/👎 on a tutor answer (stored in the message's metadata). */
  askFeedback: (spaceId: string, messageId: string, value: 1 | -1) => req<{ ok: boolean }>("POST", `/spaces/${spaceId}/feedback`, { message_id: messageId, value }),
  /** 👍/👎 on a "Check my explanation" verdict. */
  checkFeedback: (checkId: string, value: 1 | -1) => req<{ ok: boolean; value: "up" | "down" }>("POST", `/explain-checks/${checkId}/feedback`, { value }),
};
