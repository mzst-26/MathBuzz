// The sources of a course or section as citations, each with a label that says how far to trust it.
import type { ResearchSource } from "./api";
import { trustLabel } from "./api";
import "./research.css";

/** Only an https address is made a link, so a stored address can never run a script. */
function safeHref(url: string): string | null {
  try { const u = new URL(url); return u.protocol === "https:" ? u.href : null; } catch { return null; }
}

export function SourcesList({ sources, title = "Sources" }: { sources: ResearchSource[]; title?: string }) {
  if (!sources.length) return null;
  return (
    <section className="rs-sources" aria-label={title}>
      <h4>{title}</h4>
      <ol>
        {sources.map((s) => {
          const href = safeHref(s.url);
          return (
            <li key={s.id} data-trust={s.kind === "model" ? "model" : s.trust}>
              {href ? <a href={href} target="_blank" rel="noopener noreferrer">{s.title}</a> : <span>{s.title}</span>}
              <span className="rs-tag">{trustLabel(s)}</span>
              {s.label && s.kind !== "model" && <span className="rs-mute"> {s.label}</span>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
