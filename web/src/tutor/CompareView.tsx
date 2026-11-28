// Compare: one question answered by two models, shown blind as "Answer A" and "Answer B" (Study Hub askCompare /
// attachVote). The server keeps which model wrote which; the names are revealed only after the vote.
import { useState } from "react";
import type { SourceRef } from "../lib/api";
import { Md } from "../module/context";
import { tutorApi, type Vote } from "./api";

export interface CompareItem {
  id: number; kind: "compare"; a: string; b: string; side: "A" | "B" | null; streaming: boolean;
  sources?: SourceRef[]; compareId?: string; error?: string;
}

const VOTES: [Vote, string][] = [["A", "A"], ["B", "B"], ["both", "Both"], ["neither", "Neither"]];

function VoteBox({ compareId, onVoted }: { compareId: string; onVoted?: () => void }) {
  const [vote, setVote] = useState<Vote | null>(null);
  const [reveal, setReveal] = useState("");
  const cast = async (v: Vote) => {
    setVote(v);
    try {
      const r = await tutorApi.vote(compareId, v);
      setReveal(`A was ${r.a_name}, B was ${r.b_name}. Vote saved: see Models for the scores.`);
      onVoted?.();
    } catch { setReveal("The vote could not be saved."); }
  };
  return (
    <div className="tt-vote noread" role="group" aria-label="Which answer helped more?">
      <span className="tt-vq">Which helped more?</span>
      {VOTES.map(([v, label]) => (
        <button key={v} type="button" data-vote={v} disabled={vote !== null} aria-pressed={vote === v} onClick={() => cast(v)}>{label}</button>
      ))}
      <p className="tt-reveal" role="status">{reveal}</p>
    </div>
  );
}

export function CompareView({ item, onVoted }: { item: CompareItem; onVoted?: () => void }) {
  const answers: ["A" | "B", string][] = [["A", item.a], ["B", item.b]];
  return (
    <>
      {answers.map(([side, text]) => (item.side === side || text) ? (
        <div key={side} className="tt-msg bot" data-side={side}>
          <p className="tt-ab">Answer {side}</p>
          <div className="tt-body">{text ? <Md text={text} citations={item.sources?.length ?? 0} /> : <p className="small mute">Writing…</p>}</div>
        </div>
      ) : null)}
      {item.error && <p className="tt-stopped" role="alert">{item.error}</p>}
      {!item.streaming && !item.error && item.compareId && <VoteBox compareId={item.compareId} onVoted={onVoted} />}
    </>
  );
}
