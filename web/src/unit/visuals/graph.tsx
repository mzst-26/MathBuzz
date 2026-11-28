//cycle and flow figures, drawn from the shared layout helper (web/src/lib/graph): boxes sized to their text,
//arrowheads on box borders, merged edges and label pills placed off the boxes
import { useId, useMemo, type CSSProperties } from "react";
import type { VNode, Visual } from "../../lib/module";
import { cycleLayout, flowLayout, graphKind, isPlainLabel, pointsAttr, type EdgeGeo, type GraphLayout, type GNode, type NodeBox } from "../../lib/graph";
import { mdHtml } from "../md";
import { CardsBelow, Figure, Icon, TONE, cleanId, f1, pt, toneColour, useFigureEnv } from "./common";

interface Paint {
  node: (b: NodeBox) => string;
  edge: (e: EdgeGeo) => string;
  dashed: (e: EdgeGeo) => boolean;
  edgeBold: boolean;
}

//the text of a node or a label: plain text is drawn line by line exactly as measured; text with maths or markdown
//is handed to the renderer with the measured width
function TextBlock({ text, lines, px, lineHeight, bold, color, style, className }: {
  text: string; lines: string[]; px: number; lineHeight: number; bold: boolean; color: string; style: CSSProperties; className: string;
}) {
  const base: CSSProperties = { ...style, color, fontSize: px, lineHeight: `${lineHeight}px`, fontWeight: bold ? 700 : 500 };
  if (isPlainLabel(text)) {
    const parts = [];
    for (let i = 0; i < lines.length; i++) {
      if (i > 0) {
        //the space keeps the words apart for copy and for text readers; at the end of a line it takes no room
        if (!lines[i - 1].endsWith("-")) {
          parts.push(" ");
        }
        parts.push(<br key={`b${i}`} />);
      }
      parts.push(lines[i]);
    }
    return <span className={className} style={base}>{parts}</span>;
  }
  return <span className={className} style={{ ...base, whiteSpace: "normal" }} dangerouslySetInnerHTML={{ __html: mdHtml(text, true) }} />;
}

function GraphFigure({ g, paint, animate, iconOf }: { g: GraphLayout; paint: Paint; animate: boolean; iconOf: (id: string) => VNode["icon"] }) {
  const uid = cleanId(useId());
  const animated = animate ? g.edges : [];
  return (
    <svg width={g.width} height={g.height} aria-hidden="true" data-layout={g.kind}>
      {g.edges.map((e, i) => (
        <g key={`e${i}`} className="vedge" data-from={e.from} data-to={e.to}>
          {e.title ? <title>{e.title}</title> : null}
          <path d={e.d} fill="none" stroke={paint.edge(e)} strokeWidth={g.stroke} strokeDasharray={paint.dashed(e) ? "6 4" : undefined} strokeLinecap="round" />
          <polygon points={pointsAttr(e.head)} fill={paint.edge(e)} />
        </g>
      ))}
      {g.boxes.map((b) => {
        const kind = iconOf(b.id);
        return (
          <g key={b.id} className="vnode" data-node={b.id}>
            <rect x={f1(b.rect.x)} y={f1(b.rect.y)} width={f1(b.rect.w)} height={f1(b.rect.h)} rx={Math.min(16, b.rect.h / 3)} fill="var(--vbg)" stroke={paint.node(b)} strokeWidth={g.kind === "cycle" ? 3 : 2.5} />
            {b.icon && kind ? <Icon kind={kind} x={b.icon.x} y={b.icon.y} s={b.icon.w} color={paint.node(b)} /> : null}
          </g>
        );
      })}
      <g className="anim">
        {animated.map((e, i) => (
          <circle key={`${uid}-${i}`} r={Math.max(4, g.stroke * 1.6)} fill={paint.edge(e)}>
            <animateMotion dur="2.4s" begin={`${(i * 2.4) / Math.max(1, animated.length)}s`} repeatCount="indefinite" path={e.d} />
          </circle>
        ))}
      </g>
    </svg>
  );
}

function Overlay({ g, paint }: { g: GraphLayout; paint: Paint }) {
  return (
    <>
      {g.boxes.map((b) => (
        <TextBlock key={b.id} className="vlab vnode-t" text={b.label} lines={b.text.lines} px={b.text.px} lineHeight={b.text.lineHeight} bold color="var(--ink)"
          style={{ left: b.textRect.x, top: b.textRect.y, width: b.textRect.w, height: b.textRect.h }} />
      ))}
      {g.edges.map((e, i) => (e.labelRect && e.text ? (
        <TextBlock key={i} className="vpill" text={e.label} lines={e.text.lines} px={e.text.px} lineHeight={e.text.lineHeight} bold={paint.edgeBold} color={paint.edge(e)}
          style={{ left: e.labelRect.x, top: e.labelRect.y, width: e.labelRect.w, height: e.labelRect.h, padding: `${g.pad.y}px ${g.pad.x}px` }} />
      ) : null))}
    </>
  );
}

function nodesOf(v: Visual, max: number): GNode[] {
  const out: GNode[] = [];
  for (const n of (v.nodes ?? []).slice(0, max)) {
    out.push({ id: n.id, label: n.label, icon: n.icon || undefined });
  }
  return out;
}

export function describeGraph(v: Visual): string {
  const nodeName = (id: string) => pt(v.nodes?.find((n) => n.id === id)?.label ?? id);
  const parts: string[] = [];
  for (const e of v.edges ?? []) {
    parts.push(`${nodeName(e.from)} to ${nodeName(e.to)}${e.label ? ` (${pt(e.label)})` : ""}`);
  }
  const names: string[] = [];
  for (const n of v.nodes ?? []) {
    names.push(pt(n.label));
  }
  const cards: string[] = [];
  for (const c of v.cards ?? []) {
    cards.push(`${pt(c.title)}: ${pt(c.text)}`);
  }
  const tail = cards.length ? ` ${cards.join(". ")}.` : "";
  if (v.kind === "flow") {
    return `A flow chart. Steps: ${names.join(", ")}. Arrows: ${parts.join("; ")}.`;
  }
  if (graphKind(nodesOf(v, 6), v.edges ?? []) === "network") {
    return `A diagram of ${names.join(", ")}. Arrows: ${parts.join("; ")}.${tail}`;
  }
  return `A loop of ${names.join(", ")}. Arrows: ${parts.join("; ")}.${tail}`;
}

//a cycle whose edges really go round the loop is drawn as a ring; anything else as a layered network
export function Cycle({ v }: { v: Visual }) {
  const [ref, env] = useFigureEnv<HTMLDivElement>(520);
  const nodes = useMemo(() => nodesOf(v, 6), [v]);
  const kind = useMemo(() => graphKind(nodes, v.edges ?? []), [nodes, v.edges]);
  const g = useMemo(() => {
    const input = { nodes, edges: v.edges ?? [], width: env.width, measure: env.measure, ck: env.ck };
    return kind === "cycle" ? cycleLayout(input) : flowLayout(input);
  }, [nodes, kind, v.edges, env]);
  const colourOf = new Map<string, string>();
  (v.nodes ?? []).forEach((n, i) => colourOf.set(n.id, toneColour(n.tone, i)));
  const paint: Paint = {
    node: (b) => colourOf.get(b.id) ?? "var(--edge)",
    edge: (e) => colourOf.get(e.to) ?? "var(--mute)",
    dashed: (e) => kind === "network" && e.back,
    edgeBold: true,
  };
  const iconOf = (id: string) => v.nodes?.find((n) => n.id === id)?.icon;
  return (
    <>
      <Figure label={pt(v.title)} alt={describeGraph(v)}>
        <div ref={ref} className="vcanvas" style={{ height: g.height }} data-graph={kind}>
          <GraphFigure g={g} paint={paint} animate={kind === "cycle"} iconOf={iconOf} />
          <Overlay g={g} paint={paint} />
        </div>
      </Figure>
      <CardsBelow v={v} />
    </>
  );
}

export function Flow({ v }: { v: Visual }) {
  const [ref, env] = useFigureEnv<HTMLDivElement>(520);
  const nodes = useMemo(() => nodesOf(v, 40), [v]);
  const g = useMemo(() => flowLayout({ nodes, edges: v.edges ?? [], width: env.width, measure: env.measure, ck: env.ck, direction: v.direction }), [nodes, v.edges, v.direction, env]);
  const colourOf = new Map<string, string>();
  (v.nodes ?? []).forEach((n, i) => {
    let c = i === 0 ? "var(--teal)" : "var(--acc)";
    if (n.tone && TONE[n.tone]) {
      c = TONE[n.tone];
    }
    colourOf.set(n.id, c);
  });
  const paint: Paint = {
    node: (b) => colourOf.get(b.id) ?? "var(--acc)",
    edge: (e) => (e.back ? "var(--edge)" : "var(--mute)"),
    dashed: (e) => e.back,
    edgeBold: false,
  };
  return (
    <Figure label={pt(v.title)} alt={describeGraph(v)}>
      <div ref={ref} className="vcanvas" style={{ height: g.height }} data-graph="flow">
        <GraphFigure g={g} paint={paint} animate={false} iconOf={() => undefined} />
        <Overlay g={g} paint={paint} />
      </div>
    </Figure>
  );
}
