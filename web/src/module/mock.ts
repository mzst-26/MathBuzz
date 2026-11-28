// Mock mode: serve the module API from the fixtures so the UI can be developed and screenshotted
// before the backend exists. Enabled by `?mock=1` (kept in sessionStorage; `?mock=0` turns it off).
// Builds progress on every poll, creator and tutor streams answer with canned text. No network calls.
import type { Doc, Message, ModuleCard, SourceRef, StreamEvent, SystemInfo } from "../lib/api";
import type { moduleApi } from "../lib/api";
import type { ExerciseResult, Goal, Graph, LearningView, Module, ModuleStats, QueueItem, Section, StepEventResult, UnitDetail, UnitPage, UnitSummary } from "../lib/module";
import moduleRl from "../fixtures/module-rl.json";
import graphRl from "../fixtures/graph-rl.json";
import learningRl from "../fixtures/learning-rl.json";
import unitRl from "../fixtures/unit-rl.json";

const KEY = "la-mock";

export function isMock(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const q = new URLSearchParams(window.location.search).get("mock");
    if (q === "1") sessionStorage.setItem(KEY, "1");
    else if (q === "0") sessionStorage.removeItem(KEY);
    return sessionStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
}

const clone = <T,>(v: unknown): T => JSON.parse(JSON.stringify(v)) as T;
const nowSec = () => Math.floor(Date.now() / 1000);
let seq = 0;
const uid = (p: string) => `${p}-${Date.now().toString(36)}${(++seq).toString(36)}`;

interface Store {
  modules: Map<string, Module>;
  graphs: Map<string, Graph>;
  learning: Map<string, LearningView>;
  pages: Map<string, UnitPage>;           // unitId → page (ready units)
  ratings: Map<string, Record<string, "got" | "shaky" | "lost">>;
  creator: Map<string, Message[]>;
  docs: Map<string, Doc[]>;
  phase: Map<string, number>;             // new modules: 0 reading, 1 planning, 2+ writing
  updated: Map<string, number>;
}

let S: Store = fresh();

function fresh(): Store {
  const m = clone<Module>(moduleRl);
  const g = clone<Graph>(graphRl);
  const docs: Doc[] = g.documents.map((d, i) => ({
    id: d.id, filename: d.filename, kind: "pdf", size: 1_200_000 + i * 380_000, status: "ready", error: null, pages: d.pages,
    title: d.title, summary: `Slides for ${d.title.replace(/^COMP3003 /, "")}: definitions, worked examples and the lab brief.`,
    created_at: nowSec() - 86400 * (3 - i), job: null,
  }));
  const s: Store = {
    modules: new Map([[m.id, m]]), graphs: new Map([[m.id, g]]), learning: new Map([[m.id, clone<LearningView>(learningRl)]]),
    pages: new Map([["u-rl", clone<UnitDetail>(unitRl).page as UnitPage]]), ratings: new Map([["u-rl", { ...clone<UnitDetail>(unitRl).step_ratings }]]),
    creator: new Map([[m.id, [
      msg("user", "Teach me reinforcement learning from my COMP3003 lecture slides, up to Q-learning. I need to build a Q-learning agent for Task 3."),
      msg("assistant", "I've planned **5 units** from your two lecture files, from rewards and returns to Q-learning and a grid-world lab, and linked them to your goal *Build and explain a Q-learning agent* (due 11 Jan 2027). Code examples use Python. Units are written one at a time; open any unit to move it to the front of the queue."),
    ]]]),
    docs: new Map([[m.id, docs]]), phase: new Map(), updated: new Map([[m.id, nowSec() - 3600]]),
  };
  return s;
}

/** Reset the mock store (tests). */
export function resetMock(): void { S = fresh(); }

function msg(role: "user" | "assistant", content: string): Message {
  return { id: uid("msg"), role, kind: "creator" as Message["kind"], content, concept_id: null, meta: {}, created_at: nowSec() };
}

function need<T>(v: T | undefined, what: string): T {
  if (v === undefined) throw Object.assign(new Error(`${what} not found`), { status: 404 });
  return v;
}

function moduleOfUnit(unitId: string): Module | undefined {
  for (const m of S.modules.values()) if (m.units.some((u) => u.id === unitId)) return m;
  return undefined;
}

function recompute(m: Module): void {
  const st: ModuleStats = m.stats;
  st.units_total = m.units.length;
  st.units_studied = m.units.filter((u) => u.studied).length;
  const g = S.graphs.get(m.id);
  if (g) {
    st.concepts_total = Math.max(st.concepts_total, g.concepts.length);
  }
  const open = m.goals.filter((x) => x.status === "open" && x.due_at && x.due_at > nowSec()).sort((a, b) => (a.due_at ?? 0) - (b.due_at ?? 0));
  st.next_deadline = open[0] ? { goal_id: open[0].id, title: open[0].title, due_at: open[0].due_at as number } : null;
  S.updated.set(m.id, nowSec());
}

/** One tick of the pretend build: progress the generating unit, then start the next planned one. */
function advance(m: Module): void {
  if (m.status !== "building") return;
  const phase = S.phase.get(m.id);
  if (phase !== undefined && phase < 2) {
    S.phase.set(m.id, phase + 1);
    m.build = { progress: phase === 0 ? 0.06 : 0.12, message: phase === 0 ? "Reading your materials and request" : "Planning the units and goals" };
    if (phase === 1) planUnits(m);
    return;
  }
  // structure first (every unit gets its sections), then one section at a time (like the server)
  const sorted = [...m.units].sort((a, b) => a.position - b.position);
  const plan = sorted.find((u) => u.status === "planned");
  if (plan) { plan.status = "outlined"; plan.progress = 0; briefs(plan); }
  else {
    let gen = sorted.find((u) => u.status === "generating" || u.status === "outlined");
    if (gen) {
      gen.progress = Math.min(1, +(gen.progress + 1 / SECTION_NAMES.length).toFixed(3));
      briefs(gen);
      if (gen.progress >= 0.999) { gen.status = "ready"; gen.progress = 1; ensurePage(gen); briefs(gen); gen = undefined; }
    }
  }
  const total = m.units.length * SECTION_NAMES.length || 1;
  const done = Math.round(m.units.reduce((n, u) => n + (u.status === "planned" ? 0 : u.progress * SECTION_NAMES.length), 0));
  const cur = sorted.find((u) => u.status === "outlined" || u.status === "generating");
  if (!cur && !sorted.some((u) => u.status === "planned")) { m.status = "ready"; m.build = null; }
  else if (sorted.some((u) => u.status === "planned")) m.build = { progress: 0.3, message: "Planning the course structure", phase: "structure" };
  else if (cur) {
    const k = Math.floor(cur.progress * SECTION_NAMES.length);
    m.build = { progress: +(0.4 + 0.6 * done / total).toFixed(2), message: `Writing section ${done + 1} of ${total}: ${SECTION_NAMES[k]} (unit ${cur.position})`,
      phase: "sections", sections_ready: done, sections_total: total,
      current: { unit_id: cur.id, section_id: `sec-${k + 1}`, heading: SECTION_NAMES[k], unit_position: cur.position, status: "writing" } };
  }
  recompute(m);
}

function planUnits(m: Module): void {
  const topic = m.title;
  const lang = m.prefs.code_language && m.prefs.code_language !== "auto" ? m.prefs.code_language : "Python";
  const defs: [string, string, UnitSummary["kind"], string][] = [
    [`What ${topic.toLowerCase()} is for`, "Foundations", "lesson", `The problem ${topic.toLowerCase()} solves, the key words and a first worked example.`],
    ["The core ideas, one step at a time", "Core ideas", "lesson", "The main definitions and equations, each with a small example in numbers."],
    ["Using it on real problems", "In practice", "lesson", "How the ideas are applied, common mistakes and how to check your answers."],
    [`Lab: ${topic.toLowerCase()} in ${lang}`, `Lab: ${lang}`, "lab", `Write and test the method yourself in ${lang}, line by line.`],
  ];
  const goal: Goal = {
    id: uid("g"), title: m.goal || `Understand ${topic.toLowerCase()}`, kind: m.prefs.deadline ? "exam" : "milestone",
    description: "Be able to explain the ideas in your own words and solve typical problems.", weight: null,
    due_at: m.prefs.deadline ? Math.floor(new Date(m.prefs.deadline + "T09:00:00").getTime() / 1000) : null, status: "open", unit_ids: [],
  };
  m.units = defs.map(([title, short, kind, summary], i) => ({
    id: uid("u"), position: i + 1, title, short, kind, summary, status: "planned", progress: 0, studied: false, mastery: 0,
    concept_ids: [], goal_ids: [goal.id], document_ids: [], error: null,
  }));
  goal.unit_ids = m.units.map((u) => u.id);
  m.goals = [goal];
  m.subtitle = `${m.units.length} units · ${lang} for code`;
  const g = S.graphs.get(m.id);
  if (g) g.units = m.units.map((u, i) => ({ id: u.id, short: u.short, title: u.title, colour: i }));
}

function ensurePage(u: UnitSummary): UnitPage {
  let p = S.pages.get(u.id);
  if (!p) {
    p = {
      title: u.title, lead: u.summary,
      tags: [{ text: "Mock content", kind: "source" }],
      sections: [{
        id: "intro", nav: "The idea", kind: "teach", heading: u.title, lead: u.summary, source: null, panel: null,
        steps: [{
          id: "s1", level: "simple", title: "Step 1: the idea in plain words", concept_id: u.concept_ids[0] ?? null, key_ideas: ["plain words"],
          blocks: [{ type: "md", text: `This is placeholder text from **mock mode** for *${u.title}*. The real unit is written by the module builder from your materials.` }],
        }],
      }],
    };
    S.pages.set(u.id, p);
  }
  return p;
}

const SECTION_NAMES = ["What it is", "The key equation", "A worked example", "Code walkthrough", "Cheat sheet", "Quiz"];
const SECTION_KINDS: Section["kind"][] = ["teach", "teach", "teach", "code", "cheatsheet", "quiz"];

/** The unit's sections as the sidebar and dashboard list them (mock: written in order). */
function briefs(u: UnitSummary): void {
  const done = u.status === "ready" ? SECTION_NAMES.length : Math.floor(u.progress * SECTION_NAMES.length);
  u.sections = SECTION_NAMES.map((n, i) => ({ id: `sec-${i + 1}`, nav: n, kind: SECTION_KINDS[i], status: i < done ? "ready" : i === done ? "writing" : "planned" }));
  u.sections_total = SECTION_NAMES.length;
  u.sections_ready = Math.min(done, SECTION_NAMES.length);
}

function outline(u: UnitSummary): UnitPage {
  const doneN = Math.floor(u.progress * SECTION_NAMES.length);
  return {
    title: u.title, lead: u.summary, tags: [],
    sections: SECTION_NAMES.map((n, i) => ({
      id: `sec-${i + 1}`, nav: n, kind: SECTION_KINDS[i], heading: n, lead: "", source: null, panel: null,
      steps: i < doneN ? [{ id: `s${i + 1}`, level: "simple" as const, title: `Step ${i + 1}: ${n.toLowerCase()} in plain words`, concept_id: u.concept_ids[0] ?? null,
        blocks: [{ type: "md" as const, text: `Placeholder text from **mock mode** for *${n}*. The real section is written by the module builder.` }] }] : [],
      status: i < doneN ? "ready" as const : i === doneN ? "writing" as const : "planned" as const,
      queue_position: i < doneN ? null : i - doneN, planned_steps: i < doneN ? [] : ["The idea in plain words", "A small worked example"],
      started_at: i === doneN ? Math.floor(Date.now() / 1000) - 5 : null,
    })),
  };
}

function card(m: Module): ModuleCard {
  return {
    id: m.id, title: m.title, subtitle: m.subtitle, lead: m.lead, status: m.status,
    units_total: m.stats.units_total, units_studied: m.stats.units_studied, concepts_total: m.stats.concepts_total,
    concepts_mastered: m.stats.concepts_mastered, next_deadline: m.stats.next_deadline, updated_at: S.updated.get(m.id) ?? nowSec(),
  };
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const later = async <T,>(v: () => T, ms = 60): Promise<T> => { await sleep(ms); return v(); };

async function play<E>(events: E[], onEvent: (e: E) => void, signal?: AbortSignal, delay = 22): Promise<void> {
  for (const e of events) {
    if (signal?.aborted) throw new DOMException("The request was stopped.", "AbortError");
    await sleep(delay);
    onEvent(e);
  }
}

const words = (t: string) => t.match(/\S+\s*/g) ?? [];

type CreatorEvent = StreamEvent | { type: "action"; action: { type: string; [k: string]: unknown } };

function creatorReply(m: Module, text: string): { reply: string; action: { type: string; [k: string]: unknown } | null } {
  const t = text.trim();
  let r: RegExpMatchArray | null;
  if ((r = t.match(/add (?:a |an )?(?:unit|lesson|lab)(?: on| about)?\s+(.+)/i))) {
    const title = r[1].replace(/[.?!]+$/, "");
    const u: UnitSummary = {
      id: uid("u"), position: m.units.length + 1, title: title.charAt(0).toUpperCase() + title.slice(1), short: (title.charAt(0).toUpperCase() + title.slice(1)).slice(0, 24),
      kind: /lab/i.test(t) ? "lab" : "lesson", summary: `A new unit on ${title}, written from your materials.`, status: "planned", progress: 0,
      studied: false, mastery: 0, concept_ids: [], goal_ids: [], document_ids: [], error: null,
    };
    m.units.push(u);
    if (m.status === "ready") { m.status = "building"; }
    advance(m);
    return { reply: `Done. I've added **${u.title}** as unit ${u.position}. It's queued and will be written next; you'll see it appear in the sidebar.`, action: { type: "add_unit", unit_id: u.id, title: u.title } };
  }
  if ((r = t.match(/add (?:a )?goal:?\s*(.+)/i))) {
    const g: Goal = { id: uid("g"), title: r[1].replace(/[.?!]+$/, ""), kind: /exam/i.test(t) ? "exam" : "milestone", description: "Added from the creator.", weight: null, due_at: null, status: "open", unit_ids: m.units.slice(0, 2).map((u) => u.id) };
    m.goals.push(g);
    recompute(m);
    return { reply: `Added the goal **${g.title}** and linked it to the first two units. Tell me a date if it has a deadline.`, action: { type: "add_goal", goal_id: g.id } };
  }
  if ((r = t.match(/\b(python|matlab|javascript|r|julia|java|c\+\+)\b/i)) && /code|use/i.test(t)) {
    m.prefs = { ...m.prefs, code_language: r[1].toLowerCase() };
    return { reply: `From now on code examples use **${r[1]}**. Units already written keep their code until you ask me to rewrite them.`, action: { type: "set_pref", key: "code_language", value: r[1].toLowerCase() } };
  }
  if (/simpl|easier/i.test(t)) {
    const u = m.units.find((x) => /unit\s*2|second/i.test(t) ? x.position === 2 : x.status === "ready");
    if (u) { u.status = "generating"; u.progress = 0.1; m.status = "building"; advance(m); }
    return { reply: `I'll rewrite ${u ? `**${u.short}**` : "that unit"} with more plain-words steps and smaller numeric examples before any notation. Your ratings and explanations are kept.`, action: u ? { type: "regenerate_unit", unit_id: u.id } : null };
  }
  return { reply: "I can add or remove units, make a unit simpler or harder, change the code language, or add a goal with a date. What would you like to change?", action: null };
}

export const mockModuleApi: typeof moduleApi = {
  creatorConfirm: () => later(() => ({ ok: true, actions: [] })),
  creatorCancel: () => later(() => ({ ok: true })),
  convert: (id) => later(() => ({ id, status: "building" })),
  provideContext: (id) => later(() => ({ id, status: "building" })),
  retryBuild: (id) => later(() => ({ id, status: "building" })),
  list: () => later(() => [...S.modules.values()].map(card).sort((a, b) => b.updated_at - a.updated_at)),
  create: (request, _files, prefs = {}) => later(() => {
    const id = uid("m");
    const title = request.replace(/^(teach me|i want to learn|learn|help me (understand|learn))\s+/i, "").split(/[.,;\n]/)[0].trim().slice(0, 60) || "New module";
    const T = title.charAt(0).toUpperCase() + title.slice(1);
    const m: Module = {
      id, title: T, subtitle: "Being planned", lead: `A module built for you from your request: “${request.trim().slice(0, 180)}”.`, goal: request.trim().slice(0, 120),
      level: prefs.level ?? "unknown", prefs, status: "building", build: { progress: 0.02, message: "Starting" }, units: [], goals: [],
      stats: { units_total: 0, units_studied: 0, concepts_total: 0, concepts_mastered: 0, reviews_due: 0, struggles: 0, next_deadline: null },
      how_to: clone<Module>(moduleRl).how_to, next: null,
    };
    S.modules.set(id, m);
    S.graphs.set(id, { units: [], concepts: [], edges: [], goals: [], documents: [] });
    S.learning.set(id, { next: null, due: [], struggles: [], explanations: [], mastery_by_unit: [], not_started: [], coach: [], stats: m.stats });
    S.creator.set(id, [msg("user", request.trim())]);
    S.docs.set(id, _files.map((f) => ({ id: uid("d"), filename: f.name, kind: f.name.split(".").pop() ?? "", size: f.size, status: "processing", error: null, pages: 0, title: f.name, summary: "", created_at: nowSec(), job: { progress: 0.1, message: "Extracting text", status: "running" } })));
    S.phase.set(id, 0);
    S.updated.set(id, nowSec());
    return { id };
  }),
  get: (id) => later(() => { const m = need(S.modules.get(id), "Module"); advance(m); return clone<Module>(m); }),
  remove: (id) => later(() => { S.modules.delete(id); return { ok: true }; }),
  graph: (id) => later(() => {
    const g = clone<Graph>(need(S.graphs.get(id), "Module"));
    const m = S.modules.get(id);
    if (m && !g.units.length) g.units = m.units.map((u, i) => ({ id: u.id, short: u.short, title: u.title, colour: i }));
    return g;
  }),
  learning: (id) => later(() => {
    const L = clone<LearningView>(need(S.learning.get(id), "Module"));
    const m = S.modules.get(id);
    if (m) L.stats = clone<ModuleStats>(m.stats);
    return L;
  }),
  unit: (unitId) => later(() => {
    const m = need(moduleOfUnit(unitId), "Unit");
    const u = m.units.find((x) => x.id === unitId) as UnitSummary;
    if (u.status === "planned") { u.status = "outlined"; u.progress = 0; briefs(u); m.status = "building"; }
    const page = u.status === "ready" ? ensurePage(u) : u.status === "outlined" || u.status === "generating" ? outline(u) : null;
    const d: UnitDetail = { ...clone<UnitSummary>(u), page: page ? clone<UnitPage>(page) : null, step_ratings: { ...(S.ratings.get(unitId) ?? {}) } };
    return d;
  }),
  regenerate: (unitId) => later(() => {
    const m = need(moduleOfUnit(unitId), "Unit");
    const u = m.units.find((x) => x.id === unitId) as UnitSummary;
    u.status = "planned"; u.progress = 0; u.error = null; S.pages.delete(unitId); m.status = "building"; advance(m);
    return { ok: true };
  }),
  writeNow: (unitId, sectionId) => later(() => {
    need(moduleOfUnit(unitId), "Unit");
    return { ok: true, status: "planned" as const, queue_position: sectionId ? 1 : null };
  }),
  queue: (id) => later(() => {
    const m = need(S.modules.get(id), "Module");
    const out: QueueItem[] = [];
    for (const u of [...m.units].sort((a, b) => a.position - b.position)) {
      if (u.status !== "outlined") continue;
      const done = Math.floor(u.progress * SECTION_NAMES.length);
      SECTION_NAMES.forEach((n, i) => { if (i >= done) out.push({ unit_id: u.id, section_id: `sec-${i + 1}`, heading: n, nav: n, kind: SECTION_KINDS[i], unit_position: u.position, status: i === done ? "writing" : "planned", position: 0 }); });
    }
    let n = 0;
    for (const q of out) q.position = q.status === "writing" ? 0 : ++n;
    return out;
  }),
  studied: (unitId, studied) => later(() => {
    const m = need(moduleOfUnit(unitId), "Unit");
    (m.units.find((x) => x.id === unitId) as UnitSummary).studied = studied;
    recompute(m);
    return { ok: true };
  }),
  rateStep: (unitId, stepId, rating) => later(() => {
    const r = S.ratings.get(unitId) ?? {};
    r[stepId] = rating; S.ratings.set(unitId, r);
    const m = moduleOfUnit(unitId);
    if (m && rating !== "got") {
      const L = S.learning.get(m.id);
      const u = m.units.find((x) => x.id === unitId) as UnitSummary;
      if (L && !L.struggles.some((s) => s.unit_id === unitId && s.step_id === stepId)) {
        L.struggles.unshift({ unit_id: unitId, unit: u.short, step_id: stepId, title: `Step ${stepId.replace(/^s/, "")}`, reason: `You rated this step ${rating === "lost" ? "Lost" : "Shaky"}`, kind: rating });
        m.stats.struggles = L.struggles.length;
      }
    }
    return { ok: true };
  }),
  explainHint: (_unitId, _stepId, _text, level) => later(() => ({
    level, model: null,
    hint: ["Think about what the step says and why it must be true.", "You have not yet said why it is true.",
      "The step says the idea and gives a reason for it."][Math.min(2, level - 1)],
  })),
  explainStep: (_unitId, _stepId, text) => later((): StepEventResult => {
    const n = text.trim().split(/\s+/).length;
    const base = { ok: true, key_ideas_total: 2, check_id: uid("chk"), feedback_value: null, tutor_unsure: false, uncertain: false, offtopic: false };
    if (/\b(always|never)\b/i.test(text)) return { ...base, verdict: "not_yet", model_verdict: "not_yet", key_verdict: "partly", key_ideas_found: ["reward signal"], key_ideas_missing: ["maximise reward"],
      right: "You name the reward signal.", missing: "Why the agent wants the most reward over time.", wrong: "Rewards are not always immediate: they can come later.", tip: "Say what the agent is trying to maximise.", misconception_recorded: true,
      feedback: "Right: You name the reward signal. Not quite: Rewards are not always immediate. Tip: Say what the agent is trying to maximise." };
    return n >= 12
      ? { ...base, verdict: "correct", model_verdict: "correct", key_verdict: "correct", key_ideas_found: ["reward signal", "maximise reward"], key_ideas_missing: [], right: "You explain the reward signal and why it guides learning.", missing: "", wrong: "", tip: "Add a small example with numbers.", feedback: "That covers the key ideas in your own words." }
      // a short attempt: the missing key ideas are counted, not named (like the server)
      : { ...base, verdict: "partly", model_verdict: "partly", key_verdict: "not_yet", key_ideas_found: [], key_ideas_missing: [], key_ideas_missing_count: 2, key_ideas_hidden: true, right: "You are on the right topic.", missing: "The reward signal.", wrong: "", tip: "Say why it is true, not only what it says.", feedback: "A good start. Say why it is true, not only what it says." };
  }, 400),
  askFeedback: () => later(() => ({ ok: true })),
  checkFeedback: (_checkId, value) => later(() => ({ ok: true, value: value > 0 ? "up" as const : "down" as const })),
  creatorHistory: (id) => later(() => clone<Message[]>(S.creator.get(id) ?? [])),
  creator: async (id, text, onEvent, signal) => {
    const m = need(S.modules.get(id), "Module");
    const log = S.creator.get(id) ?? [];
    log.push(msg("user", text));
    const { reply, action } = creatorReply(m, text);
    const events: CreatorEvent[] = [{ type: "status", text: "Reading your request" }];
    for (const w of words(reply)) events.push({ type: "token", text: w });
    if (action) events.push({ type: "action", action });
    const done = msg("assistant", reply);
    events.push({ type: "done", message_id: done.id, content: reply }, { type: "end" });
    await play(events, onEvent as (e: CreatorEvent) => void, signal);
    log.push(done); S.creator.set(id, log);
  },
  checkExercise: (_exerciseId, code) => later((): ExerciseResult => {
    const ok = !/TODO/.test(code);
    return {
      attempt: 1, passed: ok, ran: true, tests: [{ name: "runs without errors", ok: true, output: "" }, { name: "returns the right value", ok, output: ok ? "" : "expected 0.81, got None" }],
      level: ok ? "correct" : "incorrect", feedback: ok ? "All checks pass." : "One check fails: the TODO is still there.", misconception: "", solution_available: false,
    };
  }, 500),
  exerciseHint: () => later(() => ({ hint: "Start from the update rule: new value = old value + learning rate × (target − old value)." })),
  exerciseSolution: () => later(() => ({ solution: "# mock solution\n", explanation: "Mock mode has no reference solutions." })),
  ask: async (_spaceId, text, _conceptId, context, onEvent, signal) => {
    const about = context.split("\n").find((l) => l.trim())?.replace(/^#+\s*/, "").slice(0, 80) ?? "this step";
    const sources: SourceRef[] = [{ n: 1, chunk_id: 1, document_id: "d-l7", label: "Lecture 7 · slide 12", page: 12, excerpt: "The return is the total discounted reward from time t." }];
    const answer = `Here's another way in, about **${about}**.\n\nThink of the return as a running total where each later reward counts a bit less. With $\\gamma = 0.9$ and rewards $1, 0, 2$:\n\n$$G_0 = 1 + 0.9 \\times 0 + 0.9^2 \\times 2 = 2.62$$\n\nSo the agent prefers rewards that come sooner [1]. ${/quiz/i.test(text) ? "\n\n**Your turn:** with $\\gamma = 0.5$ and rewards $2, 2$, what is $G_0$?" : "Want me to give you a small example to try yourself?"}`;
    const events: StreamEvent[] = [{ type: "status", text: "Looking at this step and your materials" }, { type: "sources", sources }];
    for (const w of words(answer)) events.push({ type: "token", text: w });
    events.push({ type: "done", message_id: uid("msg"), content: answer }, { type: "end" });
    await play(events, onEvent, signal, 18);
  },
};

function advanceDocs(list: Doc[]): void {
  for (const d of list) {
    if (d.status !== "processing" && d.status !== "queued") continue;
    const p = Math.min(1, (d.job?.progress ?? 0) + 0.3);
    if (p >= 1) { d.status = "ready"; d.job = null; d.pages = d.pages || 12; d.summary = d.summary || `Summary of ${d.filename} (mock).`; d.title = d.title.replace(/\.[a-z0-9]+$/i, ""); }
    else d.job = { progress: p, message: p < 0.5 ? "Extracting text" : "Finding concepts", status: "running" };
  }
}

export const mockDocsApi = {
  system: () => later((): SystemInfo => ({
    status: "ready", detail: "Mock mode: demo data, no models are called.", provider: "mock", fake: true,
    roles: { tutor: { model: "demo", reason: "mock" }, fast: { model: "demo", reason: "mock" }, vision: { model: null, reason: "mock" }, embed: { model: "demo", reason: "mock" } },
    installed: [], recommended: {}, accepts: [".pdf", ".docx", ".pptx", ".md", ".txt", ".png", ".jpg"], max_upload_mb: 50,
  })),
  documents: (spaceId: string) => later(() => { const l = S.docs.get(spaceId) ?? []; advanceDocs(l); return clone<Doc[]>(l); }),
  upload: (spaceId: string, files: File[]) => later(() => {
    const l = S.docs.get(spaceId) ?? [];
    files.forEach((f) => l.push({ id: uid("d"), filename: f.name, kind: f.name.split(".").pop() ?? "", size: f.size, status: "processing", error: null, pages: 0, title: f.name, summary: "", created_at: nowSec(), job: { progress: 0.05, message: "Queued", status: "queued" } }));
    S.docs.set(spaceId, l);
    return files.map((f) => ({ filename: f.name, ok: true }));
  }),
  deleteDocument: (docId: string) => later(() => { for (const [k, l] of S.docs) S.docs.set(k, l.filter((d) => d.id !== docId)); return { ok: true }; }),
  retryDocument: (docId: string) => later(() => {
    for (const l of S.docs.values()) for (const d of l) if (d.id === docId) { d.status = "processing"; d.error = null; d.job = { progress: 0.1, message: "Retrying", status: "running" }; }
    return { ok: true };
  }),
  fileUrl: (_docId: string, _page?: number | null) => "#mock-file",
};
