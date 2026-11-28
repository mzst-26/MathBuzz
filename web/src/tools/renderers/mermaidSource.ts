// Builds Mermaid source text from a validated spec. Every label is cleaned and quoted here, so a label can
// never become Mermaid syntax; ids get a prefix so words such as "end" are safe.
import { listOf, numberOf, safeLabel, textOf } from "./types";

type Item = Record<string, unknown>;

// A label with the separators of line based diagrams removed as well
function plain(value: unknown, max = 80): string {
  return safeLabel(value, max).replace(/[:,[\]]/g, " ").replace(/\s+/g, " ").trim();
}

// A quoted label
function quoted(value: unknown, max = 80): string {
  return `"${safeLabel(value, max)}"`;
}

// A safe id with a prefix
function nodeId(prefix: string, value: unknown): string {
  return prefix + textOf(value).replace(/[^A-Za-z0-9_]/g, "_");
}

function flowchart(spec: Item): string {
  const dir = spec.direction === "LR" ? "LR" : "TD";
  const lines = [`flowchart ${dir}`];
  for (const step of listOf(spec.nodes)) {
    const id = nodeId("n_", step.id);
    const text = quoted(step.label);
    const kind = step.kind;
    if (kind === "start" || kind === "end") {
      lines.push(`  ${id}([${text}])`);
    } else if (kind === "decision") {
      lines.push(`  ${id}{${text}}`);
    } else if (kind === "io") {
      lines.push(`  ${id}[/${text}/]`);
    } else {
      lines.push(`  ${id}[${text}]`);
    }
  }
  for (const link of listOf(spec.links)) {
    const label = safeLabel(link.label, 40);
    const middle = label ? `-->|"${label}"|` : "-->";
    lines.push(`  ${nodeId("n_", link.from)} ${middle} ${nodeId("n_", link.to)}`);
  }
  return lines.join("\n");
}

const ARROWS: Record<string, string> = { sync: "->>", async: "-)", reply: "-->>" };

function sequence(spec: Item): string {
  const lines = ["sequenceDiagram"];
  if (spec.autonumber === true) {
    lines.push("  autonumber");
  }
  for (const actor of listOf(spec.actors)) {
    lines.push(`  participant ${nodeId("a_", actor.id)} as ${plain(actor.label, 40)}`);
  }
  for (const m of listOf(spec.messages)) {
    const arrow = ARROWS[textOf(m.kind)] ?? "->>";
    lines.push(`  ${nodeId("a_", m.from)}${arrow}${nodeId("a_", m.to)}: ${safeLabel(m.text, 80)}`);
  }
  return lines.join("\n");
}

// A UML member: only the characters the backend schema allows
function member(value: unknown): string {
  return textOf(value).replace(/[^A-Za-z0-9_ +\-~:,()[\]*.]/g, " ").slice(0, 60);
}

const RELATIONS: Record<string, (a: string, b: string) => string> = {
  inherits: (a, b) => `${b} <|-- ${a}`,
  composition: (a, b) => `${a} *-- ${b}`,
  aggregation: (a, b) => `${a} o-- ${b}`,
  association: (a, b) => `${a} --> ${b}`,
  dependency: (a, b) => `${a} ..> ${b}`,
  realization: (a, b) => `${b} <|.. ${a}`,
};

function classDiagram(spec: Item): string {
  const lines = ["classDiagram"];
  for (const c of listOf(spec.classes)) {
    const name = nodeId("", c.name);
    lines.push(`  class ${name} {`);
    for (const a of listOf<string>(c.attributes)) {
      lines.push(`    ${member(a)}`);
    }
    for (const m of listOf<string>(c.methods)) {
      lines.push(`    ${member(m)}`);
    }
    lines.push("  }");
  }
  for (const r of listOf(spec.relations)) {
    const make = RELATIONS[textOf(r.kind)] ?? RELATIONS.association;
    const label = plain(r.label, 30);
    lines.push(`  ${make(nodeId("", r.from), nodeId("", r.to))}${label ? " : " + label : ""}`);
  }
  return lines.join("\n");
}

function stateDiagram(spec: Item): string {
  const lines = ["stateDiagram-v2"];
  for (const s of listOf(spec.states)) {
    const label = safeLabel(s.label, 40) || safeLabel(s.id, 40);
    lines.push(`  state "${label}" as ${nodeId("s_", s.id)}`);
  }
  lines.push(`  [*] --> ${nodeId("s_", spec.start)}`);
  for (const t of listOf(spec.transitions)) {
    const label = plain(t.label, 40);
    lines.push(`  ${nodeId("s_", t.from)} --> ${nodeId("s_", t.to)}${label ? " : " + label : ""}`);
  }
  for (const end of listOf<string>(spec.ends)) {
    lines.push(`  ${nodeId("s_", end)} --> [*]`);
  }
  return lines.join("\n");
}

function timeline(spec: Item): string {
  const lines = ["timeline"];
  for (const e of listOf(spec.events)) {
    const items = listOf<string>(e.items).map((i) => plain(i, 60));
    lines.push(`  ${plain(e.period, 30)} : ${items.join(" : ")}`);
  }
  return lines.join("\n");
}

function mindmap(spec: Item): string {
  const lines = ["mindmap", `  root((${quoted(spec.root, 40)}))`];
  const nodes = listOf(spec.nodes);
  // children are written right under their parent, with one more level of indentation
  const write = (parent: string, depth: number) => {
    for (const n of nodes) {
      if (textOf(n.parent) === parent) {
        lines.push(`${"  ".repeat(depth + 2)}${nodeId("m_", n.id)}[${quoted(n.label, 40)}]`);
        if (depth < 3) {
          write(textOf(n.id), depth + 1);
        }
      }
    }
  };
  write("", 0);
  return lines.join("\n");
}

function gantt(spec: Item): string {
  const date = /^\d{4}-\d{2}-\d{2}$/.test(textOf(spec.startDate)) ? textOf(spec.startDate) : "2026-01-01";
  const lines = ["gantt", "  dateFormat YYYY-MM-DD", "  axisFormat %d %b"];
  let section = "";
  for (const t of listOf(spec.tasks)) {
    const name = plain(t.section, 30) || "Tasks";
    if (name !== section) {
      lines.push(`  section ${name}`);
      section = name;
    }
    const days = Math.max(1, Math.min(60, Math.round(numberOf(t.days, 1))));
    const after = textOf(t.after);
    const when = after ? `after ${nodeId("t_", after)}` : date;
    lines.push(`  ${plain(t.name, 40)} :${nodeId("t_", t.id)}, ${when}, ${days}d`);
  }
  return lines.join("\n");
}

const LEFT: Record<string, string> = { one: "||", zeroOrOne: "|o", many: "}o", oneOrMany: "}|" };
const RIGHT: Record<string, string> = { one: "||", zeroOrOne: "o|", many: "o{", oneOrMany: "|{" };

function erDiagram(spec: Item): string {
  const lines = ["erDiagram"];
  for (const e of listOf(spec.entities)) {
    lines.push(`  ${nodeId("", e.name)} {`);
    for (const a of listOf(e.attributes)) {
      const key = a.key === "PK" || a.key === "FK" ? ` ${a.key}` : "";
      lines.push(`    ${nodeId("", a.type || "string")} ${nodeId("", a.name)}${key}`);
    }
    lines.push("  }");
  }
  for (const r of listOf(spec.relations)) {
    const left = LEFT[textOf(r.fromCard)] ?? "||";
    const right = RIGHT[textOf(r.toCard)] ?? "||";
    lines.push(`  ${nodeId("", r.from)} ${left}--${right} ${nodeId("", r.to)} : ${quoted(r.label, 30)}`);
  }
  return lines.join("\n");
}

function pie(spec: Item): string {
  const lines = [spec.showData === false ? "pie" : "pie showData"];
  for (const s of listOf(spec.slices)) {
    lines.push(`  ${quoted(s.label, 40)} : ${numberOf(s.value, 0)}`);
  }
  return lines.join("\n");
}

function journey(spec: Item): string {
  const lines = ["journey"];
  for (const s of listOf(spec.sections)) {
    lines.push(`  section ${plain(s.name, 30)}`);
    for (const step of listOf(s.steps)) {
      const score = Math.max(1, Math.min(5, Math.round(numberOf(step.score, 3))));
      const actors = listOf<string>(step.actors).map((a) => plain(a, 20)).filter(Boolean);
      lines.push(`    ${plain(step.task, 40)}: ${score}${actors.length ? ": " + actors.join(", ") : ""}`);
    }
  }
  return lines.join("\n");
}

function quadrant(spec: Item): string {
  const axes = (spec.axes ?? {}) as Item;
  const q = listOf<string>(spec.quadrants);
  const lines = [
    "quadrantChart",
    `  x-axis ${plain(axes.xLow, 20)} --> ${plain(axes.xHigh, 20)}`,
    `  y-axis ${plain(axes.yLow, 20)} --> ${plain(axes.yHigh, 20)}`,
  ];
  for (let i = 0; i < 4; i++) {
    lines.push(`  quadrant-${i + 1} ${plain(q[i], 30)}`);
  }
  for (const p of listOf(spec.points)) {
    const x = Math.max(0, Math.min(1, numberOf(p.x, 0.5)));
    const y = Math.max(0, Math.min(1, numberOf(p.y, 0.5)));
    lines.push(`  ${plain(p.label, 30)}: [${x}, ${y}]`);
  }
  return lines.join("\n");
}

function xyChart(spec: Item): string {
  const labels = listOf<string>(spec.xLabels).map((l) => quoted(l, 20));
  const lines = ["xychart-beta", `  x-axis [${labels.join(", ")}]`];
  const unit = safeLabel(spec.yLabel, 30);
  if (unit) {
    lines.push(`  y-axis "${unit}"`);
  }
  for (const s of listOf(spec.series)) {
    const values = listOf<number>(s.values).map((v) => numberOf(v, 0));
    lines.push(`  ${s.kind === "line" ? "line" : "bar"} [${values.join(", ")}]`);
  }
  return lines.join("\n");
}

const BUILDERS: Record<string, (spec: Item) => string> = {
  flowchart, sequence, classDiagram, stateDiagram, timeline, mindmap, gantt, erDiagram, pie, journey, quadrant, xyChart,
};

// The Mermaid source of a spec, or "" for an unknown kind
export function mermaidSource(spec: Item): string {
  const build = BUILDERS[textOf(spec.kind)];
  return build ? build(spec) : "";
}
