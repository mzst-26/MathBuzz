// What a learner has really done in a step: the activities a step holds, and whether they were tried.
// "Got it" and "Studied" only count once the work was done, so nothing can be ticked off unread or untried.
import { createContext } from "react";
import type { Block } from "../lib/module";

/** Called by an activity block when the learner has really tried it. */
export const BlockDoneContext = createContext<(() => void) | null>(null);

/** Experience kinds that ask the learner to do something and report when they have. */
export const ACTIVE_KINDS = ["predict-reveal", "sort", "order", "match", "ear-trainer", "play-back", "show-work"];

/** The blocks of a step that must be tried: quick checks, exercises and the experiences above. */
export function requiredBlocks(blocks: Block[]): number[] {
  const out: number[] = [];
  blocks.forEach((b, i) => {
    if (b.type === "check" && b.question) out.push(i);
    else if (b.type === "exercise" && b.exercise) out.push(i);
    else if (b.type === "experience" && b.experience && ACTIVE_KINDS.includes(b.experience.kind)) out.push(i);
  });
  return out;
}

/** True when a step has words to read aloud, not only a picture or an empty shell. */
export function hasReadableText(blocks: Block[]): boolean {
  return blocks.some((b) => {
    if (b.type === "md" || b.type === "note" || b.type === "warn" || b.type === "goal" || b.type === "worked" || b.type === "equation") {
      return !!(b.text ?? b.say ?? "").trim() || b.type === "equation";
    }
    return false;
  });
}
