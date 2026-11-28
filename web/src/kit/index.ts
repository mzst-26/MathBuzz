/* The scene kit: the Study Hub's "design templates" (diagram kit + scene recipes) for Learn Anything.
   Ported from the Study Hub (site/assets/js/video/diagram.js, icons.js, player.js; tools/forge/recipes.mjs,
   speak.mjs, assets.mjs). Runs entirely in the browser: nothing is loaded from the Study Hub folder.
   - diagram.js: 15 kinds of animated diagrams laid out by code (compile / svg / frame), pure, no eval.
   - recipes.js: 38 designed scenes; a model only fills short slots (fillRecipe → diagram spec + spoken lines).
   - speak.js: speakable / speakIssues (maths → words for the voice; checks on spoken lines).
   - art.js: Fluent Emoji pictures (lazy, 5 MB) and KaTeX formula boxes.
   - SceneView.tsx: renders a spec (palette 'css' follows hub.css presets and dark mode; space3d via lazy three.js). */
import * as D from "./diagram.js";
import * as R from "./recipes.js";
import { enrichSpec, loadArt, specHasArt, findArt, type ArtLib } from "./art.js";
import { speakable as speak0, speakIssues as issues0 } from "./speak.js";
import type { Compiled, DiagramSpec, Filled, RecipeInfo } from "./types";

export type { Beat, Compiled, CompiledItem, DiagramSpec, Filled, RecipeInfo, Said, Slot } from "./types";
export { SceneView } from "./SceneView";
export type { SceneViewProps } from "./SceneView";

export const KINDS: string[] = D.KINDS.slice();
export const FAMILIES: string[] = R.FAMILIES.slice();
/** The 38 recipes: {id, family, moves, use, order, slots} (no code). */
export const RECIPES: RecipeInfo[] = R.RECIPES.map((r) => ({ id: r.id, family: r.family, moves: r.moves.slice(), use: r.use, order: r.order.slice(), slots: r.slots }));
export const recipeSchema = (id: string) => R.recipeSchema(id);
export const recipeCard = (id: string) => R.recipeCard(id);
export const catalogue = (ids?: string[]) => R.catalogue(ids);
export const worstCase = (id: string, mode: "max" | "min" = "max") => R.worstCase(id, mode);
export { findArt, loadArt };

const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x ?? null));
let ART: ArtLib | null = null;
/** Load the picture library (lazy chunk) so compile() and SceneView can draw pictures. */
export async function ensureArt(): Promise<ArtLib> { ART = ART ?? (await loadArt()); return ART; }
/** A copy of the spec with pictures (if the library is loaded or `lib` given) and formula boxes attached. */
export function prepareSync(spec: DiagramSpec, lib: ArtLib | null = ART): { spec: DiagramSpec; issues: string[] } {
  const sp = clone(spec) as DiagramSpec;
  const issues = enrichSpec(sp, lib);
  return { spec: sp, issues };
}
/** Same, loading the picture library first when the spec uses pictures. */
export async function prepare(spec: DiagramSpec): Promise<{ spec: DiagramSpec; issues: string[] }> {
  return prepareSync(spec, specHasArt(spec) ? await ensureArt() : ART);
}

/** Fill a recipe's slots → {spec, issues, says, values}. issues are for the model (repair); says are the spoken lines in order. */
export function fillRecipe(id: string, slots: unknown): { spec: DiagramSpec | null; issues: string[]; says: { where: string; text: string }[]; values?: Record<string, unknown> } {
  const out: Filled = R.fillRecipe(id, slots);
  return { spec: out.spec, issues: out.issues, says: out.says ?? [], values: out.values };
}

/** Lay a spec out (the spec is not changed). Formula boxes are attached; pictures only once ensureArt() has run. */
export function compile(spec: DiagramSpec): Compiled {
  return D.compile(prepareSync(spec).spec);
}
/** Text a voice can read: maths written out in words ("one over N", "epsilon"). */
export function speakable(text: string): string { return speak0(text); }
/** Problems with one spoken line (symbols the voice can't read, not a sentence…); empty = fine. */
export function speakIssues(text: string, where?: string): string[] { return issues0(text, where); }
