// What each local model is for, in learner words: a tutor persona, the memory a computer needs to run it, and one
// line on when to pick it. Model names stay out of the learner's view (owner rule); the tag is only a title tooltip.

export type PersonaKind = "specialist" | "fast" | "balanced" | "thoughtful" | "deep" | "code";
export interface Persona { label: string; use: string; memGb: number; kind: PersonaKind }

// download sizes (GB) of the models the app knows, from backend ai/tiers.json; others are estimated
const SIZES: Record<string, number> = {
  "qwen3.5:0.8b": 1.2, "qwen3:0.6b": 0.5, "liquidai/lfm2.5-350m": 0.38, "granite4:350m": 0.71, "gemma3:270m": 0.29, "smollm2:360m": 0.73,
  "qwen2.5:0.5b": 0.4, "qwen3:1.7b": 1.4, "gemma3:1b": 0.8, "qwen3.5:4b": 3.4, "qwen3:4b": 2.6, "gemma4:e2b": 4.6, "qwen3.5:2b": 2.7,
  "phi4-mini": 2.5, "smollm3": 1.9, "gemma4:e4b": 6.6, "qwen2.5:14b": 9.0, "qwen2.5:7b": 4.7, "qwen3:8b": 5.2, "qwen3.5:9b": 6.6,
  "gemma4:12b": 7.7, "qwen2.5-coder:32b": 20.0, "qwen2.5:32b": 20.0, "gemma4:26b": 16.0, "gemma4:31b": 19.0, "deepseek-r1:70b": 43.0,
};
const STEPS = [2, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128];

const SPECIALIST: Record<string, [string, string]> = {
  tutor: ["Pocket tutor", "Short answers on any laptop"],
  explain: ["Explain-back checker", "Checks your own explanations"],
  summary: ["Summary specialist", "Recaps and cheat sheets"],
  section: ["Writing specialist", "Drafts lessons"],
  outline: ["Planning specialist", "Plans courses"],
};

/** Billions of parameters from a tag or size label: "14b", "0.8b", "350m", "e4b", "7.6B". */
export function paramsB(tag: string, size = ""): number | null {
  const m = `${size} ${tag}`.toLowerCase().match(/(?:^|[^a-z0-9.])e?(\d+(?:\.\d+)?)([bm])\b/);
  if (!m) return null;
  return m[2] === "m" ? Number(m[1]) / 1000 : Number(m[1]);
}

/** Memory the computer should have to run the model comfortably, rounded up to a usual size. */
export function memNeeded(tag: string, sizeBytes = 0, size = ""): number {
  const gb = SIZES[tag] ?? (sizeBytes > 1e8 ? sizeBytes / 1e9 : (paramsB(tag, size) ?? 4) * 0.62);
  const need = gb * 1.25 + 1;
  return STEPS.find((s) => s >= need) ?? Math.ceil(need);
}

export function persona(tag: string, sizeBytes = 0, size = ""): Persona {
  const t = tag.toLowerCase();
  const memGb = memNeeded(tag, sizeBytes, size);
  if (t.startsWith("learnanything-tiny-")) {
    const [label, use] = SPECIALIST[t.slice("learnanything-tiny-".length).split(":")[0]] ?? ["Specialist tutor", "One narrow job, very light"];
    return { label, use, memGb, kind: "specialist" };
  }
  if (/coder|codestral|starcoder|devstral/.test(t)) return { label: "Coding tutor", use: "Code questions and debugging", memGb, kind: "code" };
  if (/(^|[^a-z])r1\b|qwq|reason|think/.test(t)) return { label: "Deep-thinking tutor", use: "Hard maths and proofs; slow", memGb, kind: "deep" };
  const b = paramsB(tag, size) ?? 7;
  if (b <= 1.8) return { label: "Quick-check tutor", use: "Quizzes, flashcards, short answers", memGb, kind: "specialist" };
  if (b <= 5) return { label: "Fast tutor", use: "Quick answers on any laptop", memGb, kind: "fast" };
  if (b <= 12) return { label: "Balanced tutor", use: "Clear explanations at good speed", memGb, kind: "balanced" };
  return { label: "Thoughtful tutor", use: "Careful, detailed explanations", memGb, kind: "thoughtful" };
}

/** Specialist (sub-1B and distilled) tutors the learner can add, smallest first. */
export const SPECIALISTS = ["qwen3.5:0.8b", "gemma3:1b", "qwen3:1.7b"];   // installable; distilled learnanything-tiny-* show once built

/** Labels for a list of models; repeated personas get a number ("Fast tutor 2") so each pick stays distinct. */
export function labels(tags: string[]): Map<string, string> {
  const seen = new Map<string, number>();
  const out = new Map<string, string>();
  for (const t of tags) {
    const l = persona(t).label;
    const n = (seen.get(l) ?? 0) + 1;
    seen.set(l, n);
    out.set(t, n > 1 ? `${l} ${n}` : l);
  }
  return out;
}

/** A very short model name: family letter(s) and size, e.g. qwen2.5:14b → Q14b, qwen2.5-coder:32b → QC32b. */
export function shortName(tag: string): string {
  const t = tag.toLowerCase().split("/").pop() ?? tag;
  const fam = t.split(/[:\-\d.]/)[0] ?? "";
  const letter = (fam[0] ?? "m").toUpperCase() + (/coder/.test(t) ? "C" : "") + (/(^|[^a-z])r1\b/.test(t) ? "R" : "");
  const size = t.match(/(?::|-)e?(\d+(?:\.\d+)?[bm])\b/)?.[1] ?? "";
  return letter + size;
}
