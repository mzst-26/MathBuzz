//the visual templates laid out by css: cards, table, process steps, sequence chips, bars and grids
import type { Tone, Visual } from "../../lib/module";
import { fmt } from "../../lib/expr";
import { Md, mdHtml } from "../md";
import { Figure, cardCols, pt } from "./common";

export function Cards({ v }: { v: Visual }) {
  const cards = v.cards ?? [];
  return (
    <div className="vchips" style={{ ["--cols" as string]: cardCols(cards.length) }}>
      {cards.map((c, i) => <div className="vchip" key={i}><Md as="b" inline text={c.title} /><Md inline text={c.text} /></div>)}
    </div>
  );
}

export function MdTable({ columns, rows }: { columns?: string[]; rows?: string[][] }) {
  const cols = columns ?? [];
  const firstBold = cols.length > 0 && !cols[0].trim();
  return (
    <div className="tbl">
      <table>
        {cols.length ? <thead><tr>{cols.map((c, i) => <Md key={i} as="th" inline text={c} />)}</tr></thead> : null}
        <tbody>
          {(rows ?? []).map((r, i) => (
            <tr key={i}>{r.map((c, j) => (j === 0 && firstBold ? <td key={j}><b dangerouslySetInnerHTML={{ __html: mdHtml(c, true) }} /></td> : <Md key={j} as="td" inline text={c} />))}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Process({ v }: { v: Visual }) {
  return (
    <ol className="vproc">
      {(v.steps ?? []).map((s, i) => (
        <li key={i}><span className="vnum" aria-hidden="true">{i + 1}</span><div><Md as="b" inline text={s.title} />{s.text ? <Md text={s.text} /> : null}</div></li>
      ))}
    </ol>
  );
}

const SEQ_BG = ["var(--panel2)", "var(--lvl-m)", "var(--lvl-s)", "var(--lvl-h)", "color-mix(in srgb, var(--c4) 26%, var(--bg))", "color-mix(in srgb, var(--c3) 24%, var(--bg))"];

//smallest repeating period of the non empty group pattern, or 0 when there is none
export function groupPeriod(groups: string[]): number {
  const g = groups.filter(Boolean);
  for (let p = 2; p <= Math.floor(g.length / 2) + 1 && p < g.length; p++) {
    if (new Set(g.slice(0, p)).size !== p) {
      continue;
    }
    if (g.every((x, i) => x === g[i % p])) {
      return p;
    }
  }
  return 0;
}

export function Sequence({ v }: { v: Visual }) {
  const items = v.items ?? [];
  const groups: string[] = [];
  for (const it of items) {
    if (it.group && !groups.includes(it.group)) {
      groups.push(it.group);
    }
  }
  const period = groupPeriod(items.map((i) => i.group ?? ""));
  //with a repeating pattern (state, action, reward) the arrow goes before the last member of each round
  //(hub l07: S0 A0 then R1 S1 A1 then R2); otherwise between every item
  const arrowBefore = items.map((_, i) => i > 0 && !period);
  if (period) {
    let seen = 0;
    items.forEach((it, i) => {
      if (!it.group) {
        return;
      }
      if (seen % period === period - 1 && i > 0) {
        arrowBefore[i] = true;
      }
      seen++;
    });
  }
  return (
    <>
      <Figure label={pt(v.title)} alt={`A sequence: ${items.map((i) => pt(i.text) + (i.group ? ` (${i.group})` : "")).join(", ")}.`}>
        <div className="vseq">
          {items.map((it, i) => {
            const g = it.group ? groups.indexOf(it.group) : -1;
            return (
              <span key={i} className="vseq-i">
                {arrowBefore[i] ? <em aria-hidden="true">→</em> : null}
                <span className={`vseq-c${g < 0 ? " plain" : ""}`} style={g >= 0 ? { background: SEQ_BG[g % SEQ_BG.length] } : undefined} dangerouslySetInnerHTML={{ __html: mdHtml(it.text, true) }} />
              </span>
            );
          })}
        </div>
      </Figure>
      {groups.length > 1 ? (
        <div className="vlegend small" aria-hidden="true">{groups.map((g, i) => <span key={g}><i style={{ background: SEQ_BG[i % SEQ_BG.length] }} />{g}</span>)}</div>
      ) : null}
    </>
  );
}

export function Bars({ v, alt }: { v: Visual; alt: string }) {
  const bars = v.bars ?? [];
  const lo = Math.min(0, ...bars.map((b) => b.value));
  const hi = Math.max(0, ...bars.map((b) => b.value));
  const span = hi - lo || 1;
  const zero = (-lo / span) * 100;
  const best = bars.length > 1 ? bars.reduce((m, b, i) => (b.value > bars[m].value ? i : m), 0) : -1;
  return (
    <Figure label={pt(v.title)} alt={alt}>
      <div className="vbars">
        {bars.map((b, i) => {
          const w = (Math.abs(b.value) / span) * 100;
          const left = b.value >= 0 ? zero : zero - w;
          return (
            <div key={i} className={i === best ? "best" : undefined}>
              <span className="vb-l" dangerouslySetInnerHTML={{ __html: mdHtml(b.label, true) }} />
              <span className="t">{lo < 0 ? <b className="z" style={{ left: `${zero}%` }} /> : null}<i style={{ left: `${left}%`, width: `${Math.max(w, 0.5)}%` }} /></span>
              <span className="v">{fmt(b.value, 3)}{v.unit ? ` ${v.unit}` : ""}</span>
            </div>
          );
        })}
      </div>
    </Figure>
  );
}

const TONE_NAME: Record<string, string> = Object.assign(Object.create(null), { good: "good", bad: "bad", start: "start", goal: "goal", accent: "highlighted", neutral: "plain" });

export function Grid({ v, alt }: { v: Visual; alt: string }) {
  const rows = v.cells ?? [];
  const cols = Math.max(1, ...rows.map((r) => r.length));
  const tones = [...new Set(rows.flat().map((c) => c.tone).filter((t): t is Exclude<Tone, ""> => !!t))];
  const square = cols <= 10;
  return (
    <>
      <Figure label={pt(v.title)} alt={alt}>
        <div className={`vgrid${square ? " sq" : ""}`} style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`, maxWidth: square ? cols * 76 : undefined }}>
          {rows.flatMap((r, i) => Array.from({ length: cols }, (_, j) => {
            const c = r[j];
            return <span key={`${i}-${j}`} className={`vcell${c?.tone ? ` t-${c.tone}` : ""}`} dangerouslySetInnerHTML={{ __html: c ? mdHtml(c.text, true) : "" }} />;
          }))}
        </div>
      </Figure>
      {tones.length > 1 ? <div className="vlegend small" aria-hidden="true">{tones.map((t) => <span key={t}><i className={`vcell t-${t}`} />{TONE_NAME[t] ?? t}</span>)}</div> : null}
    </>
  );
}
