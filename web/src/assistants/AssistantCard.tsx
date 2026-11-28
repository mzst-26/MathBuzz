//The description card of one assistant: what it does differently, its workflow, its tools and its quick actions.
import { useId } from "react";
import type { AssistantCardData } from "./api";
import { minutesText, modelLine, rolesText } from "./text";
import "./assistants.css";

export function AssistantCard({ card, role, compact = false }: {
  card: AssistantCardData; role?: string; compact?: boolean;
}) {
  const id = useId();
  return (
    <section className={`as-card${compact ? " compact" : ""}`} aria-labelledby={`${id}-h`} data-assistant={card.id}>
      <header className="as-chead">
        <h4 id={`${id}-h`}>{card.title}</h4>
        {role && <span className="as-role">{role}</span>}
      </header>
      <p className="as-sum">{card.summary}</p>
      {card.model && (
        <p className="as-model" data-trained={card.trained ? "yes" : "no"}>
          {modelLine(card)}
          {rolesText(card.modelRoles) && <small> · handles {rolesText(card.modelRoles)}</small>}
        </p>
      )}
      {card.differences.length > 0 && (
        <>
          <h5>What it does differently</h5>
          <ul className="as-diff">{card.differences.map((d) => <li key={d}>{d}</li>)}</ul>
        </>
      )}
      {!compact && card.workflow.length > 0 && (
        <>
          <h5>How a study session goes</h5>
          <ol className="as-flow">
            {card.workflow.map((s) => (
              <li key={s.step}><span>{s.label}</span>{s.minutes > 0 && <small>{minutesText(s.minutes)}</small>}</li>
            ))}
          </ol>
        </>
      )}
      {card.checks.length > 0 && (
        <>
          <h5>Checks</h5>
          <ul className="as-tags">{card.checks.map((k) => <li key={k}>{k}</li>)}</ul>
        </>
      )}
      {(card.visuals ?? []).length > 0 && (
        <>
          <h5>Visuals</h5>
          <ul className="as-tags">{(card.visuals ?? []).map((k) => <li key={k}>{k}</li>)}</ul>
        </>
      )}
      {!compact && card.tools.length > 0 && (
        <>
          <h5>Tools it can use</h5>
          <ul className="as-tags">{card.tools.map((t) => <li key={t.id}>{t.name}</li>)}</ul>
        </>
      )}
      {!compact && card.quick_actions.length > 0 && (
        <>
          <h5>Quick actions in the tutor</h5>
          <ul className="as-tags as-chips">{card.quick_actions.map((q) => <li key={q}>{q}</li>)}</ul>
        </>
      )}
    </section>
  );
}
