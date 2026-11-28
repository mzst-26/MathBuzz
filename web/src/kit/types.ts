/* Types for the scene kit (web/src/kit). The kit itself is plain JS ported from the Study Hub; these describe it. */

/** One beat of a scene: a spoken line and what appears / is highlighted while it is spoken. */
export interface Beat { say: string; show?: string[]; hl?: string[]; [extra: string]: unknown }
/** A diagram spec (diagram.js): kind + kind data + beats. `_art` / `_tex` are attached by the kit, never by a model. */
export interface DiagramSpec { kind: string; beats?: Beat[]; title?: string; [k: string]: unknown }
export interface CompiledItem { k: string; own: string; [k: string]: unknown }
export interface Compiled {
  w: number; h: number; kind: string | null; items: CompiledItem[]; beats: number; geom: unknown[];
  issues: string[]; derived: string[]; title?: string; art?: Record<string, unknown>; tex?: Record<string, unknown>;
  scene3d?: unknown; views?: string[] | null; appear?: Record<string, number>; hlAt?: Record<string, number[]>;
}
/** A slot of a recipe: text (max chars), num, pic (picture name), tex (LaTeX), say (spoken line), pick, list. */
export interface Slot {
  t: "text" | "num" | "pic" | "tex" | "say" | "pick" | "list";
  desc?: string; max?: number; min?: number; opt?: boolean; part?: boolean; def?: string;
  values?: string[]; item?: Record<string, Slot>;
}
export interface RecipeInfo { id: string; family: string; moves: string[]; use: string; order: string[]; slots: Record<string, Slot> }
export interface Said { where: string; text: string }
export interface Filled { spec: DiagramSpec | null; issues: string[]; says: Said[]; values?: Record<string, unknown>; slots?: unknown }
