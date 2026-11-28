//every visual kind, the user repro figures, code panels, the exercise editor and the kit scenes on one page, for
//scripts/check_layout.py (dev server only). ?theme=dark|light ?preset=<id> ?only=<figure name>
import { createRoot } from "react-dom/client";
import "@fontsource-variable/newsreader";
import "@fontsource-variable/inter";
import "@fontsource/stix-two-text";
import "katex/dist/katex.min.css";
import "../styles/hub.css";
import "./unit.css";
import { VisualView } from "./visuals";
import { BlockView, CodeEditor } from "./blocks";
import { previewUnit } from "./preview-fixture";
import { cycleRepro, flowRepro, matlabEscapedRepro, matlabRepro } from "../fixtures/layout-repro";
import type { Block, Visual } from "../lib/module";

const qs = new URLSearchParams(location.search);
const root = document.documentElement;
root.style.setProperty("--f-ui", '"Inter Variable",system-ui,sans-serif');
root.style.setProperty("--f-head", '"Newsreader Variable","STIX Two Text",Georgia,serif');
root.style.setProperty("--f-body", '"Newsreader Variable","STIX Two Text",Georgia,serif');
const theme = qs.get("theme");
if (theme === "dark" || theme === "light") {
  root.setAttribute("data-theme", theme);
}
const preset = qs.get("preset");
if (preset) {
  root.setAttribute("data-preset", preset);
}

//the visuals of the preview unit (panels and inline figures), each once by kind and title
function previewVisuals(): Visual[] {
  const out: Visual[] = [];
  const seen = new Set<string>();
  const add = (v: Visual | null | undefined) => {
    if (!v) {
      return;
    }
    const key = `${v.kind}|${v.title}`;
    if (seen.has(key)) {
      return;
    }
    seen.add(key);
    out.push(v);
  };
  const page = previewUnit().page;
  for (const s of page?.sections ?? []) {
    add(s.panel);
    for (const st of s.steps) {
      for (const b of st.blocks) {
        add(b.visual);
      }
    }
  }
  return out;
}

const ring: Visual = {
  kind: "cycle", title: "Five step ring",
  nodes: [{ id: "a", label: "Collect data" }, { id: "b", label: "Clean and split" }, { id: "c", label: "Train the model" }, { id: "d", label: "Evaluate on test set" }, { id: "e", label: "Deploy and monitor" }],
  edges: [{ from: "a", to: "b" }, { from: "b", to: "c", label: "features" }, { from: "c", to: "d" }, { from: "d", to: "e", label: "good enough" }, { from: "e", to: "a", label: "new data" }],
};
const flowTb: Visual = {
  kind: "flow", title: "Edge labels on a top to bottom flow", direction: "tb",
  nodes: [{ id: "s", label: "Start" }, { id: "x", label: "Check the value" }, { id: "y", label: "Update the estimate" }, { id: "z", label: "Stop when small enough" }],
  edges: [{ from: "s", to: "x", label: "first time round" }, { from: "x", to: "y", label: "not yet, keep going" }, { from: "y", to: "x", label: "repeat" }, { from: "x", to: "z", label: "done" }],
};
const scenes = ["check-feedback", "cycle-kmeans", "analogy-soup", "grid-path", "cm-spam", "hook-bandit"];
const bank = Object.values(import.meta.glob("../kit/examples/examples/*.json", { eager: true, import: "default" }) as Record<string, { examples: { id: string; recipe: string; slots: Record<string, unknown> }[] }>).flatMap((f) => f.examples);
const sceneVisuals: Visual[] = [];
for (const id of scenes) {
  const e = bank.find((x) => x.id === id) ?? bank.find((x) => x.recipe === id);
  if (e) {
    sceneVisuals.push({ kind: "scene", title: `Scene ${e.id}`, recipe: e.recipe, slots: e.slots });
  }
}

const codeBlock: Block = {
  type: "code", lang: "matlab", title: "one_line.m",
  code: "alpha = 0.1; gamma = 0.9; epsilon = 0.2; Q = zeros(5, 3); for episode = 1:500, s = randi(5); a = randi(3); r = rand(); Q(s, a) = Q(s, a) + alpha * (r + gamma * max(Q(s, :)) - Q(s, a)); end",
  highlight: [1], notes: [{ lines: [2, 3], text: "Learning rate and discount." }],
} as unknown as Block;
const longEditor = "def choose_action(q_values, epsilon, rng):\n    # explore with probability epsilon, otherwise take the action with the largest estimated value right now\n    return rng.randrange(len(q_values)) if rng.random() < epsilon else max(range(len(q_values)), key=lambda a: q_values[a])\n";

interface Item {
  name: string;
  node: React.ReactNode;
}

const items: Item[] = [
  { name: "repro-cycle", node: <VisualView v={cycleRepro} /> },
  { name: "repro-flow", node: <VisualView v={flowRepro} /> },
  { name: "repro-matlab", node: <VisualView v={matlabRepro} /> },
  { name: "repro-matlab-escaped", node: <VisualView v={matlabEscapedRepro} /> },
  { name: "ring-five", node: <VisualView v={ring} /> },
  { name: "flow-tb", node: <VisualView v={flowTb} /> },
  { name: "code-block", node: <BlockView b={codeBlock} /> },
  { name: "editor", node: <CodeEditor id="ed1" value={longEditor} onChange={() => undefined} lang="python" label="Code editor" /> },
];
previewVisuals().forEach((v, i) => items.push({ name: `preview-${i}-${v.kind}`, node: <VisualView v={v} /> }));
sceneVisuals.forEach((v) => items.push({ name: v.title.replace("Scene ", "scene-"), node: <VisualView v={v} /> }));

const only = qs.get("only");
const shown = only ? items.filter((it) => it.name === only) : items;
//at a wide window every figure is drawn twice: full width and at the width of the sticky side panel
const wide = window.innerWidth >= 900;
const widths = wide ? [Math.min(1180, window.innerWidth - 40), 520] : [window.innerWidth - 24];

createRoot(document.getElementById("root")!).render(
  <main className="la-unit" style={{ padding: 12, background: "var(--bg)", color: "var(--ink)" }}>
    {shown.map((it) => widths.map((w) => (
      <section key={`${it.name}-${w}`} className="lc-item panel" data-check={`${it.name}@${w}`} style={{ width: w, boxSizing: "border-box", margin: "0 0 16px" }}>
        {it.node}
      </section>
    )))}
  </main>,
);
