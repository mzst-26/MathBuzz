// v4 parts of a step: blocks wrapped so a selection can be asked about, the sources a step cites with an
// "uncertain" note when no source stands behind it, and feedback under each output.
import { BlockDoneContext } from "./activity";
import { Feedback } from "../kit/Feedback";
import type { Block, Step } from "../lib/module";
import { BlockView } from "./blocks";

type BlockKind = "text" | "visual" | "code" | "table" | "chart";

function kindOf(b: Block): BlockKind {
  if (b.type === "visual") return (b.visual as { kind?: string } | undefined)?.kind === "plot" ? "chart" : "visual";
  if (b.type === "code") return "code";
  if (b.type === "table") return "table";
  return "text";
}

/** The blocks of a step; each sits in a .blk wrapper (display: contents for text) that the selection hook finds. */
export function StepBlocks({ blocks, unitId, conceptId, onChanged, onDone }: {
  blocks: Block[]; unitId: string; conceptId?: string | null; onChanged: () => void; onDone?: (index: number) => void;
}) {
  return (
    <>
      {blocks.map((b, i) => {
        const kind = kindOf(b);
        const figure = kind === "visual" || kind === "chart";
        const title = (b.visual as { title?: string } | undefined)?.title ?? "Figure";
        return (
          <div key={i} className="blk" data-block={i} data-kind={kind} tabIndex={figure ? 0 : undefined}
            role={figure ? "group" : undefined} aria-label={figure ? `${title}. Press Enter to ask about it` : undefined}>
            <BlockDoneContext.Provider value={() => onDone?.(i)}>
              <BlockView b={b} onChanged={() => { onDone?.(i); onChanged(); }} />
            </BlockDoneContext.Provider>
            {b.type === "exercise" && b.exercise ? (
              <Feedback target={{ kind: "exercise", id: String((b.exercise as { id?: string }).id ?? i), unitId, conceptId: conceptId ?? undefined }} label="this exercise" />
            ) : null}
          </div>
        );
      })}
    </>
  );
}

type StepRef = { id: string; kind: string; title: string; url: string; trust: string };

/** Sources cited by a step and the uncertainty flag set when no source stands behind it. */
export function StepTrust({ step }: { step: Step }) {
  const extra = step as Step & { sources?: StepRef[]; uncertain?: boolean | null; uncertainNote?: string | null };
  const refs = extra.sources ?? [];
  if (!refs.length && !extra.uncertain) return null;
  return (
    <div className="small la-trust noread">
      {extra.uncertain ? <p className="la-uncertain" role="note"><b>Not confirmed by a source.</b> {extra.uncertainNote || "Check this step before relying on it."}</p> : null}
      {refs.length ? (
        <p className="mute">Sources: {refs.map((r, i) => (
          <span key={r.id || i}>{i ? "; " : ""}{r.url && /^https?:\/\//.test(r.url)
            ? <a href={r.url} target="_blank" rel="noopener noreferrer">{r.title || r.url}</a> : r.title}
          {r.trust === "established" ? "" : " (uncertain)"}</span>
        ))}</p>
      ) : null}
    </div>
  );
}

/** Thumbs under a step. */
export function StepFeedback({ step, unitId }: { step: Step; unitId: string }) {
  return <Feedback target={{ kind: "step", id: step.id, unitId, conceptId: step.concept_id ?? undefined }} label="this step" />;
}
