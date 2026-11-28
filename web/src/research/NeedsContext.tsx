// Shown when there are neither sources nor enough knowledge: the questions the learner can answer instead of the app guessing.
import { useState } from "react";
import type { ContextAnswer } from "./api";
import "./research.css";

interface Props {
  questions: string[];
  onSubmit: (answers: ContextAnswer[]) => Promise<void> | void;
}

export function NeedsContext({ questions, onSubmit }: Props) {
  const [values, setValues] = useState<string[]>(() => questions.map(() => ""));
  const [busy, setBusy] = useState(false);
  const filled = values.some((v) => v.trim());
  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!filled) return;
    setBusy(true);
    const answers: ContextAnswer[] = [];
    questions.forEach((q, i) => { if (values[i].trim()) answers.push({ question: q, answer: values[i].trim() }); });
    try { await onSubmit(answers); } finally { setBusy(false); }
  }
  return (
    <form className="rs-ask" onSubmit={send}>
      <h3>I need a little more from you</h3>
      <p className="rs-note">I could not find reliable sources or enough solid knowledge about this, and I will not make it up.
        Answer what you can, or add your own notes to the course.</p>
      {questions.map((q, i) => (
        <label key={i} className="rs-q">
          <span>{q}</span>
          <textarea rows={3} value={values[i]} maxLength={4000}
            onChange={(e) => setValues(values.map((v, j) => (j === i ? e.target.value : v)))} />
        </label>
      ))}
      <button type="submit" disabled={!filled || busy}>{busy ? "Looking again..." : "Send and look again"}</button>
    </form>
  );
}
