import type { Filled, RecipeInfo } from "./types";
export const RECIPES: (RecipeInfo & { build: unknown; calc?: unknown; check?: unknown })[];
export const RECIPE: Record<string, RecipeInfo>;
export const RECIPE_IDS: string[];
export const FAMILIES: string[];
export function fillRecipe(id: string, raw: unknown, o?: { findArt?: (name: string, style?: string) => { miss?: boolean; name?: string; key?: string; near?: string[] } }): Filled;
export function recipeSchema(id: string): Record<string, unknown> | null;
export function recipeCard(id: string): string;
export function catalogue(ids?: string[]): string;
export function worstCase(id: string, mode?: "max" | "min"): Record<string, unknown> | null;  // null: unknown recipe
export function spokenNum(x: unknown): string;
