//visual templates for unit pages (docs/MODULE_SYSTEM.md 2 and 6). Visuals are data filled into fixed templates,
//never model written code. SVG is drawn at real pixel size with css variables only; text that may hold maths is
//rendered as HTML (KaTeX) on top of the SVG. Every figure has role img, an aria label and a longer text alternative.
//The templates live in ./visuals/ (graph: cycle and flow, simple: css laid out kinds, plot, codestages).
import { lazy, Suspense } from "react";
import type { Visual } from "../lib/module";
import { fmt } from "../lib/expr";
import { Md } from "./md";
import { pt } from "./visuals/common";
import { Cycle, Flow, describeGraph } from "./visuals/graph";
import { Bars, Cards, Grid, MdTable, Process, Sequence } from "./visuals/simple";
import { Plot } from "./visuals/plot";
import { CodeStages } from "./visuals/codestages";
import { CardsBelow } from "./visuals/common";

export { PAL, useWidth } from "./visuals/common";
export { MdTable, groupPeriod } from "./visuals/simple";
export { niceTicks } from "./visuals/plot";
export { layerNodes } from "../lib/graph";

//scenes (the kit, ported from the Study Hub) load in their own chunk, only when a page has one
const SceneVisual = lazy(() => import("./scene"));
//pictures made by a local tool (artifact visuals) load the tools view in its own chunk
const ArtifactView = lazy(() => import("../tools/ArtifactView").then((m) => ({ default: m.ArtifactView })));

export function describeVisual(v: Visual): string {
  const cards: string[] = [];
  for (const c of v.cards ?? []) {
    cards.push(`${pt(c.title)}: ${pt(c.text)}`);
  }
  switch (v.kind) {
    case "cycle":
    case "flow":
      return describeGraph(v);
    case "sequence":
      return `A sequence: ${(v.items ?? []).map((i) => pt(i.text) + (i.group ? ` (${i.group})` : "")).join(", ")}.`;
    case "plot":
      return `A plot of ${(v.series ?? []).map((s) => pt(s.label)).join(" and ")} against ${pt(v.x?.label)}${v.x ? ` from ${v.x.min} to ${v.x.max}` : ""}.`;
    case "bars":
      return `Bars: ${(v.bars ?? []).map((b) => `${pt(b.label)} ${fmt(b.value)}${v.unit ? " " + v.unit : ""}`).join(", ")}.`;
    case "grid":
      return `A grid with ${(v.cells ?? []).length} rows: ${(v.cells ?? []).map((r) => r.map((c) => pt(c.text) || "blank").join(", ")).join("; ")}.`;
    case "process":
      return `${(v.steps ?? []).length} steps: ${(v.steps ?? []).map((s, i) => `${i + 1}. ${pt(s.title)}: ${pt(s.text)}`).join(" ")}`;
    case "cards":
      return cards.join(". ");
    case "table":
      return `A table with columns ${(v.columns ?? []).map(pt).join(", ")}.`;
    case "code":
      return `Code in ${v.lang ?? "a programming language"}, shown in ${(v.stages ?? []).length} stages.`;
    case "scene":
      return `An animated picture: ${pt(v.title)}.`;
    case "artifact":
      return `A figure made with ${v.tool ?? "a tool"}: ${pt(v.title)}.`;
    default:
      return pt(v.title);
  }
}

function Body({ v }: { v: Visual }) {
  switch (v.kind) {
    case "cycle":
      return <Cycle v={v} />;
    case "flow":
      return <><Flow v={v} /><CardsBelow v={v} /></>;
    case "cards":
      return <Cards v={v} />;
    case "table":
      return <MdTable columns={v.columns} rows={v.rows} />;
    case "sequence":
      return <Sequence v={v} />;
    case "plot":
      return <Plot v={v} alt={describeVisual(v)} />;
    case "bars":
      return <Bars v={v} alt={describeVisual(v)} />;
    case "grid":
      return <Grid v={v} alt={describeVisual(v)} />;
    case "process":
      return <Process v={v} />;
    case "code":
      return <CodeStages v={v} mini={(child) => <VisualView v={child} place="mini" />} />;
    case "scene":
      return <Suspense fallback={<p className="small mute">Loading the picture…</p>}><SceneVisual v={v} /></Suspense>;
    case "artifact":
      if (!v.artifact || !v.tool) return null;
      return (
        <Suspense fallback={<p className="small mute">Loading the picture…</p>}>
          <ArtifactView block={{ kind: "artifact", tool: v.tool, action: v.action ?? "", template: v.template ?? "", params: v.toolParams ?? {}, artifact: v.artifact }}
            caption={v.caption || v.title} />
        </Suspense>
      );
    default:
      return <p className="small mute">This figure type is not supported yet.</p>;
  }
}

//a visual; panel is the sticky right hand panel (h3 title), inline a figure inside a step, mini inside a code stage
export function VisualView({ v, place = "panel" }: { v: Visual; place?: "panel" | "inline" | "mini" }) {
  if (!v || typeof v !== "object") {
    return null;
  }
  const head = place === "panel" ? <Md as="h3" inline text={v.title} /> : <Md as="h4" inline text={v.title} className="vtitle" />;
  const inner = (
    <>
      {v.title ? head : null}
      <Body v={v} />
      {v.caption ? <Md as="p" inline text={v.caption} className="small mute vcap" /> : null}
    </>
  );
  if (place === "panel") {
    return <div className={`vis vis-${v.kind}`} data-kind={v.kind}>{inner}</div>;
  }
  return <figure className={`vis vis-${v.kind} ${place === "inline" ? "mini noread" : "vmini"}`} data-kind={v.kind}>{inner}</figure>;
}
