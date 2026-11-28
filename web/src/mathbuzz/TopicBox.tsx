// "Learn any maths topic": Learn Anything's own CreateForm, scoped to maths, plus the maths modules made so far as chips.
import { useEffect, useState } from "react";
import type { ModuleCard, SystemInfo } from "../lib/api";
import { docsApi, mapi } from "../module/client";
import { CreateForm } from "../module/create/CreateForm";
import { paths } from "../module/router";
import { SystemLine } from "../module/Home";

const MATHS_EXAMPLES = [
  "Completing the square, from scratch",
  "Differentiation rules for a first-year calculus module",
  "Matrices and determinants, with worked examples",
] as const;

export function TopicBox({ title }: { title: string }) {
  const [sys, setSys] = useState<SystemInfo | null>(null);
  const [failed, setFailed] = useState(false);
  const [cards, setCards] = useState<ModuleCard[]>([]);
  useEffect(() => {
    let alive = true;
    docsApi.system().then((s) => alive && setSys(s)).catch(() => alive && setFailed(true));
    mapi.list().then((c) => alive && setCards(c)).catch(() => undefined);
    return () => { alive = false; };
  }, []);
  return (
    <section className="mb-topic" aria-label={title}>
      <h2>{title}</h2>
      <CreateForm sys={sys} subject="maths" examples={MATHS_EXAMPLES} />
      {failed && <SystemLine sys={null} failed />}
      {cards.length > 0 && (
        <ul className="mb-chips">
          {cards.map((c) => <li key={c.id}><a className="mb-chip" href={paths.dashboard(c.id)}>{c.title}</a></li>)}
        </ul>
      )}
    </section>
  );
}
