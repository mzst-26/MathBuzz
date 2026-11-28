// Plain helpers for the sharing screens, kept apart from the components so they can be tested on their own.

/** A size in bytes as short text. */
export function sizeText(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Minutes and seconds left, such as 14:05. */
export function clockText(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** The import choice as the mode text the API wants, or null while nothing valid is chosen. */
export type ImportChoice = { kind: "none" } | { kind: "copy" } | { kind: "replace"; spaceId: string; confirmed: boolean };
export function modeOf(choice: ImportChoice): string | null {
  if (choice.kind === "copy") return "copy";
  if (choice.kind === "replace" && choice.spaceId && choice.confirmed) return `replace:${choice.spaceId}`;
  return null;
}

/** One line about what is inside a preview. */
export function countsLine(counts: Record<string, number>): string {
  const parts: string[] = [];
  const add = (key: string, one: string, many: string) => {
    const n = counts[key] ?? 0;
    if (n > 0) parts.push(`${n} ${n === 1 ? one : many}`);
  };
  add("units", "unit", "units");
  add("sections", "section", "sections");
  add("exercises", "exercise", "exercises");
  add("questions", "check question", "check questions");
  add("concepts", "concept", "concepts");
  add("assets", "picture file", "picture files");
  return parts.join(", ");
}

/** The reasons a course in the library looks like the package, in words. */
export function reasonText(reasons: string[]): string {
  if (reasons.includes("same course id")) return "this is the same course (it has the same course id)";
  return "it has the same title";
}
