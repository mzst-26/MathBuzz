//the staged code panel: highlight some lines per stage, explain them, optionally show a small figure
import { useMemo, useState, type ReactNode } from "react";
import type { Visual } from "../../lib/module";
import { displayCode } from "../../lib/codeformat";
import { CodeLines, CopyButton, WrapToggle, useWrapPref } from "../code";
import { Md } from "../md";
import { clamp, pt } from "./common";

export function CodeStages({ v, mini }: { v: Visual; mini: (child: Visual) => ReactNode }) {
  const stages = v.stages ?? [];
  const [i, setI] = useState(0);
  const [wrap, setWrap] = useWrapPref();
  const n = stages.length;
  const cur = stages[Math.min(i, Math.max(0, n - 1))];
  const go = (k: number) => setI(clamp(k, 0, Math.max(0, n - 1)));
  const hl = useMemo(() => new Set(cur?.lines ?? []), [cur]);
  const shown = useMemo(() => displayCode(v.code ?? "", v.lang), [v.code, v.lang]);
  const onKey = (e: React.KeyboardEvent) => {
    if ((e.target as HTMLElement).tagName === "INPUT") {
      return;
    }
    const targets: Record<string, number> = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: n - 1 };
    const to = targets[e.key];
    if (to === undefined) {
      return;
    }
    e.preventDefault();
    go(to);
  };
  const title = v.file || v.lang || "code";
  return (
    <div className="vcode" role="group" aria-label={`${pt(v.title)}: staged code. Use the left and right arrow keys to change stage.`} onKeyDown={onKey}>
      <div className="code" data-lang={v.lang}>
        <div className="ch">
          <b>{title}</b>
          {n ? <span className="vstage-n">Stage {i + 1} of {n}</span> : null}
          <WrapToggle wrap={wrap} onChange={setWrap} />
          <CopyButton text={shown.code} />
        </div>
        <CodeLines code={v.code ?? ""} lang={v.lang} hl={hl} dim={hl.size > 0} numbers wrap={wrap} label={`${title}, code`} />
      </div>
      {n > 1 ? (
        <div className="vstage-nav">
          <button type="button" onClick={() => go(i - 1)} disabled={i === 0} aria-label="Previous stage">◀ Previous</button>
          <span className="vdots">
            {stages.map((s, k) => (
              <button key={k} type="button" className={k === i ? "on" : undefined} aria-current={k === i ? "step" : undefined} aria-label={`Stage ${k + 1}: ${pt(s.title)}`} onClick={() => go(k)} />
            ))}
          </span>
          <button type="button" onClick={() => go(i + 1)} disabled={i >= n - 1} aria-label="Next stage">Next ▶</button>
        </div>
      ) : null}
      {cur ? (
        <div className="vstage" aria-live="polite">
          <Md as="h4" inline text={cur.title} />
          <Md text={cur.text} />
          {cur.visual ? mini(cur.visual) : null}
        </div>
      ) : null}
    </div>
  );
}
