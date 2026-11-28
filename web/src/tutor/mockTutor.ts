// Mock mode (?mock=1) for the tutor API: canned models, scores, memory, Compare and Draw it. No network calls.
import type { SourceRef } from "../lib/api";
import type { Board, BoardRow, Chip, DrawResult, FeedbackResult, MemItem, MemKind, MemoryList, ModelList, TutorApi, TutorEvent, Vote } from "./api";

const MODELS = [
  { id: "qwen3.5:9b", name: "Qwen3.5 9B", parameter_size: "9B", size_bytes: 6.6e9 },
  { id: "qwen3:4b", name: "Qwen3 4B", parameter_size: "4B", size_bytes: 2.5e9 },
  { id: "gemma3:4b", name: "Gemma3 4B", parameter_size: "4B", size_bytes: 3.3e9 },
  { id: "llama3.2:3b", name: "Llama3.2 3B", parameter_size: "3B", size_bytes: 2e9 },
];
const CHIPS: Chip[] = [
  { id: "general.simpler", label: "Explain more simply", kind: "ask", strategy: "intuition" },
  { id: "general.numeric-example", label: "Give a small numeric example", kind: "ask", strategy: "worked_example" },
  { id: "general.quiz-me", label: "Quiz me on this", kind: "quiz", strategy: null },
  { id: "general.draw-it", label: "Draw it", kind: "draw", strategy: null },
  { id: "general.goal", label: "How does this connect to my goal?", kind: "ask", strategy: null },
];
const LABEL: Record<MemKind, string> = { preference: "Preference", "fact-about-me": "About me", misconception: "Misconception", "good-answer": "Helpful answer", note: "Note" };

let seq = 0;
const uid = (p: string) => `${p}${Date.now().toString(36)}${(++seq).toString(36)}`;
const later = <T,>(f: () => T, ms = 120): Promise<T> => new Promise((r) => setTimeout(() => r(f()), ms));
const now = () => Date.now() / 1000;
const name = (id: string) => MODELS.find((m) => m.id === id)?.name ?? id;

const state = {
  memory: [
    { id: "m1", kind: "good-answer", label: "Helpful answer", text: "A function chart helped: Discounted return", source: "feedback", page: "u-rl", step: "Powers of gamma", used: 7, pinned: false, created: now() - 3600, last: now() - 60, shared: false },
    { id: "m2", kind: "preference", label: "Preference", text: "I prefer short answers with one small example.", source: "user", page: "", step: "", used: 3, pinned: true, created: now() - 7200, last: null, shared: true },
  ] as MemItem[],
  adjustments: [{ model: "gemma3:4b", name: "Gemma3 4B", rules: [{ reason: "long", label: "Too long", n: 3, action: "shorter answers (60% of the token limit, under 120 words)" }] }],
  compare: new Map<string, [string, string]>(),
};

function boardRows(pinned: string): BoardRow[] {
  const auto = "qwen3.5:9b";
  const use = pinned || auto;
  const rows: Omit<BoardRow, "in_use" | "auto_pick" | "name">[] = [
    { id: "qwen3.5:9b", up: 6, n: 8, rate: 8 / 12, games: 6, win_rate: 0.67, elo: 1071, speed: 38, score: 0.651, ratings: 14 },
    { id: "qwen3:4b", up: 2, n: 4, rate: 0.5, games: 1, win_rate: 0.5, elo: 1000, speed: 57, score: 0.5, ratings: 5 },
    { id: "llama3.2:3b", up: 0, n: 0, rate: 0.5, games: 1, win_rate: 0.5, elo: 1000, speed: 72, score: 0.5, ratings: 1 },
    { id: "gemma3:4b", up: 1, n: 4, rate: 0.375, games: 0, win_rate: null, elo: 1000, speed: 49, score: 0.375, ratings: 4 },
  ];
  return rows.map((r) => ({ ...r, name: name(r.id), in_use: r.id === use, auto_pick: r.id === auto && !pinned }));
}

const sigmoid = (): [number, number][] => Array.from({ length: 200 }, (_, i) => { const x = -6 + 12 * i / 199; return [x, 1 / (1 + Math.exp(-x))]; });

async function play(events: TutorEvent[], onEvent: (e: TutorEvent) => void, signal?: AbortSignal, ms = 16) {
  for (const e of events) {
    if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
    onEvent(e);
    if (e.type === "token") await new Promise((r) => setTimeout(r, ms));
  }
}

const pieces = (s: string) => s.match(/\S+\s*/g) ?? [s];
const SOURCES: SourceRef[] = [{ n: 1, chunk_id: 1, document_id: "d-l7", label: "Lecture 7 · slide 12", page: 12, excerpt: "The return is the total discounted reward from time t." }];
const answerFor = (text: string, about: string) =>
  `About **${about}**: think of the return as a running total where each later reward counts a bit less. With $\\gamma = 0.9$ and rewards $1, 0, 2$: $G_0 = 1 + 0 + 0.81 \\times 2 = 2.62$ [1].${/quiz/i.test(text) ? "\n\n**Your turn:** with $\\gamma = 0.5$ and rewards $2, 2$, what is $G_0$?" : ""}`;

export const mockTutorApi: TutorApi = {
  models: () => later((): ModelList => ({ models: MODELS, default: "qwen3.5:9b", auto: "qwen3.5:9b", auto_name: "Qwen3.5 9B", compare_ok: true })),
  board: (pinned) => later((): Board => ({
    models: boardRows(pinned), auto: "qwen3.5:9b", in_use: pinned || "qwen3.5:9b", adjustments: state.adjustments,
    auto_line: pinned ? `You chose ${name(pinned)} in the menu. Choose "Auto" to let the scores decide.` : "Auto uses Qwen3.5 9B: the best score among models with 10 or more ratings.",
  })),
  resetAdapt: (model) => later(() => { state.adjustments = state.adjustments.filter((a) => a.model !== model); return { ok: true }; }),
  quick: () => later(() => ({ chips: CHIPS })),
  ask: async (_s, text, _c, context, extra, onEvent, signal) => {
    const cmd = /^(remember|i prefer|never|always)\b/i.exec(text.trim());
    if (cmd) {
      const saved = text.trim().replace(/^remember( that)?\s*/i, "").replace(/[.!]*$/, ".");
      state.memory.unshift({ id: uid("m"), kind: "preference", label: "Preference", text: saved, source: "user", page: "", step: "", used: 0, pinned: false, created: now(), last: null, shared: true });
      await play([{ type: "memory_saved", ok: true, text: saved }, { type: "done", message_id: null, content: "", memory_only: true }], onEvent, signal);
      return;
    }
    const about = context.split("\n").find((l) => l.trim())?.slice(0, 60) || "this step";
    const answer = answerFor(text, about);
    const events: TutorEvent[] = [{ type: "status", text: "Looking through your materials…" }, { type: "sources", sources: SOURCES }];
    for (const w of pieces(answer)) events.push({ type: "token", text: w });
    events.push({ type: "done", message_id: uid("msg"), content: answer, model: extra.model || "qwen3.5:9b", mode: extra.mode ?? "guide" });
    await play(events, onEvent, signal);
  },
  compare: async (_s, body, onEvent, signal) => {
    const pair: [string, string] = Math.random() < 0.5 ? ["qwen3.5:9b", "qwen3:4b"] : ["qwen3:4b", "qwen3.5:9b"];
    const id = uid("cmp");
    state.compare.set(id, pair);
    const a = answerFor(body.text, "the discounted return");
    const b = "Short version: later rewards are multiplied by $\\gamma$ once per step, so with $\\gamma = 0.9$ a reward two steps away counts $0.81$ as much.";
    const events: TutorEvent[] = [{ type: "sources", sources: SOURCES }];
    for (const [side, text] of [["A", a], ["B", b]] as const) {
      events.push({ type: "compare_side", side });
      for (const w of pieces(text)) events.push({ type: "token", side, text: w });
      events.push({ type: "side_done", side });
    }
    events.push({ type: "done", compare_id: id, message_id: uid("msg"), content: a, content_b: b });
    await play(events, onEvent, signal, 8);
  },
  vote: (compareId, vote: Vote) => later(() => {
    const [a, b] = state.compare.get(compareId) ?? ["qwen3.5:9b", "qwen3:4b"];
    return { vote, a_model: a, b_model: b, a_name: name(a), b_name: name(b), winner: vote === "A" ? a : vote === "B" ? b : null };
  }),
  improve: () => later(() => ({ ok: true, queued: true })),
  draw: (_s, body) => later((): DrawResult => {
    const flow = /loop|process|steps/i.test(body.focus);
    const spec: DrawResult["spec"] = flow
      ? { type: "flow", title: "The RL loop", nodes: ["Agent", "Environment", "Reward"], edges: [[0, 1, "action"], [1, 2, "gives"], [2, 0, "learns"]] }
      : { type: "function", title: "A sigmoid squashes any number into 0 to 1", expr: "1/(1+exp(-x))", x: [-6, 6], points: sigmoid(), xlabel: "x", ylabel: "sigma(x)" };
    return { spec, message_id: uid("msg"), content: `I drew a ${spec.type} chart: ${spec.title}.`, model: body.model || "qwen3.5:9b" };
  }, 400),
  feedback: (_s, _m, value, reasons) => later((): FeedbackResult => ({ ok: true, model: "qwen3.5:9b", name: "Qwen3.5 9B", adapted: reasons?.includes("long") ? ["shorter answers (60% of the token limit, under 120 words)"] : [], remembered: value === 1 })),
  memory: (_s, q = "") => later((): MemoryList => {
    const items = state.memory.filter((m) => !q || m.text.toLowerCase().includes(q.toLowerCase()) || m.label.toLowerCase().includes(q.toLowerCase()));
    return { items, count: state.memory.length, matches: items.length, cap: 500, learner: ["Thinks a higher gamma makes the agent more short-sighted"] };
  }),
  addMemory: (_s, kind, text, page = "", step = "") => later(() => {
    const item: MemItem = { id: uid("m"), kind, label: LABEL[kind], text, source: "user", page, step, used: 0, pinned: false, created: now(), last: null, shared: kind === "preference" || kind === "fact-about-me" };
    state.memory.unshift(item);
    return { item, added: true };
  }),
  changeMemory: (_s, id, change) => later(() => {
    const item = state.memory.find((m) => m.id === id)!;
    Object.assign(item, change);
    return { item };
  }),
  deleteMemory: (_s, id) => later(() => { state.memory = state.memory.filter((m) => m.id !== id); return { ok: true }; }),
  forgetMemory: () => later(() => { const deleted = state.memory.length; state.memory = []; return { ok: true, deleted }; }),
  exportMemory: () => later(() => ({ v: 1, items: state.memory })),
  remember: (_s, messageId) => later(() => {
    const item: MemItem = { id: uid("m"), kind: "good-answer", label: "Helpful answer", text: `Answer ${messageId} helped.`, source: "user", page: "", step: "", used: 0, pinned: false, created: now(), last: null, shared: false };
    state.memory.unshift(item);
    return { item };
  }),
};
