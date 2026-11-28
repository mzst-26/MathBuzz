// "What do you want to learn?": Learn Anything's own CreateForm, scoped to maths.
// ModuleGrid is the one module list on the home: Maths fundamentals pinned first, then every maths module.
import { useEffect, useState } from "react";
import type { ModuleCard, SystemInfo } from "../lib/api";
import { docsApi, mapi } from "../module/client";
import { CreateForm } from "../module/create/CreateForm";
import { paths } from "../module/router";
import { SystemLine } from "../module/Home";
import { useLang } from "./i18n";

const MATHS_EXAMPLES = [
  "Completing the square, from scratch",
  "Differentiation rules for a first-year calculus module",
  "Matrices and determinants, with worked examples",
] as const;

export const FUNDAMENTALS_ID = "fundamentals";

export function TopicBox({ title, showTitle = true }: { title: string; showTitle?: boolean }) {
  const [sys, setSys] = useState<SystemInfo | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let alive = true;
    docsApi.system().then((s) => alive && setSys(s)).catch(() => alive && setFailed(true));
    return () => { alive = false; };
  }, []);
  return (
    <section className="mb-topic" aria-label={title}>
      {showTitle && <h2>{title}</h2>}
      <CreateForm sys={sys} subject="maths" examples={MATHS_EXAMPLES} />
      {failed && <SystemLine sys={null} failed />}
    </section>
  );
}

/** One card per module. Progress shows when the module list reports units for it. */
export function ModuleGrid() {
  const { t } = useLang();
  const [cards, setCards] = useState<ModuleCard[]>([]);
  useEffect(() => {
    let alive = true;
    mapi.list().then((c) => alive && setCards(c)).catch(() => undefined);
    return () => { alive = false; };
  }, []);
  const fundamentals = cards.find((c) => c.id === FUNDAMENTALS_ID);
  const others = cards.filter((c) => c.id !== FUNDAMENTALS_ID);
  return (
    <section className="mb-modules" aria-labelledby="mb-modules-title">
      <h2 id="mb-modules-title" className="mb-h2">{t("yourModules")}</h2>
      <ul className="mb-modgrid">
        <ModuleCardItem href={paths.dashboard(FUNDAMENTALS_ID)} title={t("fundTitle")} sub={t("fundSub")} card={fundamentals} unitsLabel={t("unitsDone")} />
        {others.map((c) => (
          <ModuleCardItem key={c.id} href={paths.dashboard(c.id)} title={c.title} sub={c.subtitle} card={c} unitsLabel={t("unitsDone")} />
        ))}
      </ul>
    </section>
  );
}

function ModuleCardItem({ href, title, sub, card, unitsLabel }: { href: string; title: string; sub: string; card?: ModuleCard; unitsLabel: string }) {
  const total = card?.units_total ?? 0;
  const done = card?.units_studied ?? 0;
  const pct = total > 0 ? Math.min(100, Math.round((done / total) * 100)) : null;
  return (
    <li>
      <a className="mb-modcard" href={href}>
        <b>{title}</b>
        {sub && <span className="mb-modsub">{sub}</span>}
        {pct !== null && (
          <span className="mb-modprog">
            <span className="mb-mastery" aria-hidden="true"><i style={{ width: `${pct}%` }} /></span>
            <small>{done} / {total} {unitsLabel}</small>
          </span>
        )}
      </a>
    </li>
  );
}
