// CONTRACT between backend and the module UI. Mirrors backend/learnanything/ai/module_schema.py.
// Change both sides together. Fixtures in web/src/fixtures/ conform to these types.

// ---------------------------------------------------------------- visuals (right-hand "instrument" panel or inline)
export type VisualKind = "cycle" | "flow" | "cards" | "table" | "sequence" | "plot" | "bars" | "grid" | "process" | "code" | "scene" | "artifact";
export interface VNode { id: string; label: string; icon?: "agent" | "world" | "data" | "model" | "person" | "doc" | "gear" | "" ; tone?: Tone }
export interface VEdge { from: string; to: string; label?: string }
export interface VCard { title: string; text: string }
export interface VItem { text: string; group?: string }              // sequence item; group colours items consistently
export interface VSeries { label: string; expr: string }             // expr in x and params, e.g. "w*x + b", "exp(-x^2/2)"
export interface VParam { name: string; label: string; min: number; max: number; step: number; value: number }
export interface VBar { label: string; value: number }
export interface VCell { text: string; tone?: Tone }
export type Tone = "good" | "bad" | "neutral" | "start" | "goal" | "accent" | "";
/** One stage of a staged code panel: highlight some lines, explain them, optionally show how they work. */
export interface CodeStage { lines: number[]; title: string; text: string; visual?: Visual | null }
export interface Visual {
  kind: VisualKind;
  title: string;
  caption?: string;
  nodes?: VNode[];          // cycle (2–6 nodes drawn around a loop), flow (DAG / flowchart)
  edges?: VEdge[];
  direction?: "lr" | "tb";  // flow
  cards?: VCard[];          // cards; also shown under a cycle/flow as a legend
  columns?: string[];       // table
  rows?: string[][];        // table (cells may contain markdown + $maths$)
  items?: VItem[];          // sequence
  x?: { label: string; min: number; max: number };   // plot
  y?: { label: string; min?: number; max?: number };
  series?: VSeries[];
  params?: VParam[];        // sliders → makes the plot interactive ("instrument")
  readout?: string;         // template shown under a plot, e.g. "ŷ(3) = {w*3+b}" ({…} = expression evaluated live)
  bars?: VBar[]; unit?: string;
  cells?: VCell[][];        // grid (gridworlds, matrices, confusion matrices)
  steps?: VCard[];          // process (numbered algorithm steps)
  // code (staged code panel, usually the sticky right panel while a section teaches the idea):
  lang?: string; code?: string; file?: string;
  stages?: CodeStage[];     // 2–6 stages shown with Prev / Next; each highlights different lines + explanation + optional mini visual
  // scene: a designed, animated scene from the kit (web/src/kit, the Study Hub's recipes). The model only filled the
  // recipe's slots (checked on the server); the kit builds the picture and its spoken lines (shown as captions).
  recipe?: string; slots?: Record<string, unknown>;
  // artifact: a picture a local tool made once (backend modules/toolvisuals.py), shown with ArtifactView
  tool?: string; action?: string; template?: string; toolParams?: Record<string, unknown> | null;
  artifact?: { hash: string; files: string[] } | null;
}

// ---------------------------------------------------------------- blocks inside a step
export type BlockType = "md" | "equation" | "worked" | "check" | "code" | "note" | "warn" | "goal" | "table" | "visual" | "exercise" | "experience" | "mathbuzz-widget" | "mathbuzz-quiz";
/** A coding exercise as served to the browser (no solution, no hidden tests). */
export interface PublicExercise {
  id: string; title: string; prompt: string;      // markdown task description
  lang: string; starter: string;                   // starter code with TODO markers
  runnable: boolean;                               // true → the server runs hidden tests (Python); false → checked by reading (e.g. MATLAB)
  test_names: string[];                            // visible names of the hidden checks ("returns 0 for an empty list")
  has_hint: boolean; concept_id: string;
}
export interface ExerciseResult {
  attempt: number; passed: boolean; ran: boolean;  // ran = code was executed (vs. reviewed only)
  review_only?: boolean;                           // true when this computer has no working sandbox, so code is never run
  tests: { name: string; ok: boolean; output: string }[];
  level: "correct" | "partial" | "incorrect"; feedback: string; misconception: string;
  solution_available: boolean;                     // after 2 attempts the reference solution can be revealed
  error?: string;                                  // e.g. syntax error message, timeout
}
export interface PublicQuestion {   // as served to the browser: NO answer key
  id: string; type: "mcq" | "numeric" | "short"; prompt: string; options: string[]; bloom: string; difficulty?: string;
  has_hint: boolean; concept_id: string;
}
export interface CodeNote { lines: number[]; text: string }   // 1-based line numbers the note explains
export interface Block {
  type: BlockType;
  text?: string;            // md / note / warn / goal body / worked (markdown + $maths$)
  title?: string;           // goal callout title ("Goal link: build a Q-learning agent"), code file name
  tex?: string;             // equation / worked: LaTeX (display)
  say?: string;             // equation / worked: how to read it aloud, in words
  terms?: { term: string; meaning: string }[];  // equation: piece-by-piece reading
  question?: PublicQuestion; // check
  lang?: string; code?: string; highlight?: number[]; notes?: CodeNote[];  // code
  columns?: string[]; rows?: string[][];       // table
  visual?: Visual;          // visual (inline figure)
  experience?: { kind: string; spec: Record<string, unknown>; ask?: string };  // experience: an interactive widget (experiences/)
  skill?: string;           // mathbuzz-widget / mathbuzz-quiz: the MathBuzz skill id
  exercise?: PublicExercise; // exercise: "now write it yourself" in a small code editor, checked by the server
}

// ---------------------------------------------------------------- page structure
export type Level = "simple" | "building" | "harder";
export interface Step {
  id: string;               // unique within the unit, e.g. "s3"
  level: Level;
  title: string;            // "Step 1: three branches of machine learning"
  blocks: Block[];
  key_ideas?: string[];     // stored server-side only: never sent before the student submits (see StepEventResult)
  concept_id: string | null;
}
export type SectionKind = "teach" | "toolkit" | "code" | "connections" | "cheatsheet" | "quiz";
export interface SourceTag { label: string; document_id?: string | null; page?: number | null }
export interface Section {
  id: string;               // anchor, e.g. "what-rl-is"
  nav: string;              // short TOC label, e.g. "What RL is"
  kind: SectionKind;
  heading: string;          // states the point: "RL learns from rewards, not from correct answers"
  lead: string;             // one sentence: what this section builds and why
  source: SourceTag | null;
  steps: Step[];            // teach / toolkit / code / connections
  panel: Visual | null;     // teach: the live instrument / figure in the right column (sticky)
  table?: { columns: string[]; rows: string[][] } | null;  // cheatsheet
  questions?: PublicQuestion[];                              // quiz (8–12, interleaved)
  /** Section-by-section building (docs/MODULE_SYSTEM.md §2): planned → writing → ready | failed. A written section
   *  that is being rewritten is planned/writing again but keeps its content until the new version replaces it.
   *  "generating" only comes from pages stored before 21 Nov. */
  status?: SectionStatus;
  planned_steps?: string[];      // step titles from the outline (shown on a planned section's card)
  summary?: string;              // one line: what the section taught
  queue_position?: number | null; // UnitDetail: 0 = being written now, n = n-th in the section queue, null = settled
  error?: string | null;         // why a failed section couldn't be written
  started_at?: number | null;    // writing: when it started (epoch seconds)
}
export type SectionStatus = "planned" | "writing" | "ready" | "failed" | "generating";
/** A section as the sidebar and dashboard list it (UnitSummary.sections). */
export interface SectionBrief { id: string; nav: string; kind: SectionKind; status: SectionStatus }
/** GET /api/modules/{id}/queue: the sections still to write, in the order they will be written. */
export interface QueueItem {
  unit_id: string; section_id: string; heading: string; nav: string; kind: SectionKind; unit_position: number | null;
  status: "planned" | "writing"; position: number;   // 0 = being written now
}
export interface UnitPage {
  title: string;            // h1, plain words
  lead: string;             // 2–3 sentences: what problem this solves / what you'll be able to do
  tags: { text: string; kind: "source" | "goal" | "lab" | "level" }[];
  sections: Section[];
}
/** planned (from the blueprint) → outlined (its sections exist and are written one by one) → ready | failed.
 *  "generating" only comes from units interrupted before 21 Nov. */
export type UnitStatus = "planned" | "outlined" | "generating" | "ready" | "failed";
export interface UnitSummary {
  id: string; position: number; title: string; short: string;      // short = sidebar label ("L7 RL foundations" style)
  kind: "lesson" | "lab" | "project";
  summary: string; status: UnitStatus; progress: number;            // generation progress 0..1
  studied: boolean; mastery: number;                                // 0..1 over the unit's concepts
  concept_ids: string[]; goal_ids: string[]; document_ids: string[];
  error?: string | null;
  sections?: SectionBrief[]; sections_total?: number; sections_ready?: number;   // empty until the outline exists
}
export interface UnitDetail extends UnitSummary {
  page: UnitPage | null; step_ratings: Record<string, "got" | "shaky" | "lost">;
  answers?: Record<string, import("./api").AnswerResult>;          // earlier answers to this unit's checks/quiz
  exercise_attempts?: Record<string, ExerciseResult>;              // last result per exercise
  explain_checks?: Record<string, StepEventResult>;                // latest "Check my explanation" per step
}

export interface Goal {
  id: string; title: string; kind: "assessment" | "project" | "exam" | "milestone";
  description: string; weight: number | null; due_at: number | null;   // epoch seconds
  status: "open" | "done"; unit_ids: string[];
}
export interface ModuleStats {
  units_total: number; units_studied: number; concepts_total: number; concepts_mastered: number;
  reviews_due: number; struggles: number; next_deadline: { goal_id: string; title: string; due_at: number } | null;
}
export interface BuildState {
  progress: number; message: string;   // "Writing section 3 of 24: <heading> (unit 2)"
  phase?: "reading" | "blueprint" | "structure" | "sections" | "failed" | null;
  sections_ready?: number | null; sections_total?: number | null; units_outlined?: number | null; units_total?: number | null;
  current?: { unit_id: string; section_id: string; heading: string; unit_position: number | null; status: string } | null;
}
export interface Module {
  id: string; title: string; subtitle: string; lead: string; goal: string;
  level: string; prefs: Record<string, string>;                      // e.g. {code_language: "python"}
  status: "building" | "ready" | "failed" | "needs_context"; build: BuildState | null;
  questions?: string[];                                                // asked when research found too little
  units: UnitSummary[]; goals: Goal[]; stats: ModuleStats;
  how_to: string[];                                                    // "How to use this module" bullets
  next: import("./api").NextStep | null;
}

// ---------------------------------------------------------------- concept & material graphs
export interface GraphConcept { id: string; name: string; summary: string; unit_id: string | null; also_units: string[]; state: string; mastery: number }
export interface Graph {
  units: { id: string; short: string; title: string; colour: number;          // colour = index into palette c1..c5
           status?: UnitStatus; sections?: SectionBrief[]; sections_total?: number; sections_ready?: number }[];
  concepts: GraphConcept[];
  edges: { src: string; dst: string; kind: "prereq" | "related"; label?: string }[];
  goals: { id: string; title: string; concept_ids: string[]; unit_ids: string[] }[];
  documents: { id: string; title: string; filename: string; unit_ids: string[]; pages: number }[];
}

// ---------------------------------------------------------------- My learning
export interface LearningItem { unit_id: string; unit: string; section_id?: string; step_id?: string; title: string; reason: string; kind: string }
export interface LearningView {
  next: import("./api").NextStep | null;
  due: { concept_id: string; name: string; unit_id: string | null; due_at: number | null }[];
  struggles: LearningItem[];          // steps rated shaky/lost, wrong checks, confident errors, misconceptions
  explanations: { unit_id: string; step_id: string; step: string; text: string; verdict: string; at: number; unsure?: boolean; tip?: string }[];
  mastery_by_unit: { unit_id: string; title: string; mastery: number; studied: boolean; checks: number; correct: number }[];
  not_started: { unit_id: string; title: string }[];
  coach: { title: string; text: string }[];
  stats: ModuleStats;
}

export type ExplainVerdict = "correct" | "partly" | "not_yet";
/** Result of "Check my explanation" (backend orchestrator/explain_check.py; docs/MODULE_SYSTEM.md §4). */
export interface StepEventResult {
  ok: boolean; verdict?: ExplainVerdict; feedback?: string;
  key_ideas_found?: string[]; key_ideas_missing?: string[]; key_ideas_total?: number; uncertain?: boolean;
  key_ideas_missing_count?: number;  // how many key ideas are still missing
  key_ideas_hidden?: boolean;        // true: missing ideas exist but are only counted (named after a real attempt)
  real_attempt?: boolean;
  right?: string; missing?: string; wrong?: string; tip?: string; offtopic?: boolean;
  tutor_unsure?: boolean; unsure_reason?: string;          // the key-idea count and the model disagree strongly
  model_verdict?: ExplainVerdict | null; key_verdict?: ExplainVerdict | null;
  misconception_recorded?: boolean;
  check_id?: string; feedback_value?: "up" | "down" | null; // 👍/👎 (moduleApi.checkFeedback)
  check_pending?: boolean;           // saved, but the check was too slow: no verdict yet
}
