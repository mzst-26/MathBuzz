// The unit fixture plus a demo section that uses the visual kinds the fixture does not (flow, cards, table, grid,
// process, inline visual, table block), and one writing, one planned and one failed section. Used by the preview and the tests.
import fixture from "../fixtures/unit-rl.json";
import type { Section, UnitDetail } from "../lib/module";

const extra: Section[] = [
  {
    id: "figures", nav: "More figures", kind: "connections",
    heading: "A grid world makes states, actions and rewards concrete",
    lead: "The same ideas drawn four more ways: a grid of states, the training loop as a flow chart, the algorithm as numbered steps, and a definition table.",
    source: { label: "Lab 7 · grid world", document_id: null, page: null },
    panel: {
      kind: "grid", title: "A 4 × 4 grid world",
      cells: [
        [{ text: "S", tone: "start" }, { text: "" }, { text: "" }, { text: "" }],
        [{ text: "" }, { text: "", tone: "neutral" }, { text: "" }, { text: "−1", tone: "bad" }],
        [{ text: "" }, { text: "" }, { text: "", tone: "neutral" }, { text: "" }],
        [{ text: "" }, { text: "−1", tone: "bad" }, { text: "" }, { text: "+10", tone: "goal" }],
      ],
      caption: "Start S, goal +10, two penalty squares and two walls.",
    },
    steps: [
      {
        id: "s8", level: "simple", title: "Step 8: training is a loop over episodes", concept_id: "c-qlearn", key_ideas: ["episodes", "update every step"],
        blocks: [
          { type: "md", text: "Training repeats one pattern: start an episode, act, update $Q$, and stop when the goal is reached." },
          { type: "visual", visual: {
            kind: "flow", title: "One training run", direction: "lr",
            nodes: [{ id: "a", label: "Reset to $S_0$" }, { id: "b", label: "Choose $A_t$ (ε-greedy)" }, { id: "c", label: "Observe $R_{t+1}, S_{t+1}$" }, { id: "d", label: "Update $Q(s,a)$" }, { id: "e", label: "Done?", tone: "goal" }],
            edges: [{ from: "a", to: "b" }, { from: "b", to: "c" }, { from: "c", to: "d" }, { from: "d", to: "e" }, { from: "e", to: "b", label: "no" }],
          } },
          { type: "visual", visual: {
            kind: "process", title: "Q-learning, step by step",
            steps: [
              { title: "Initialise", text: "Set $Q(s,a) = 0$ for every state and action." },
              { title: "Act", text: "In state $s$ pick $a$ with ε-greedy." },
              { title: "Learn", text: "Apply the update with the observed $r$ and $s'$." },
              { title: "Repeat", text: "Move to $s'$; start a new episode at the goal." },
            ],
          } },
        ],
      },
      {
        id: "s9", level: "building", title: "Step 9: the words, side by side", concept_id: "c-sar", key_ideas: ["policy", "value"],
        blocks: [
          { type: "visual", visual: { kind: "cards", title: "Four words to keep apart", cards: [
            { title: "Policy $\\pi$", text: "What to do in each state." }, { title: "Value $V(s)$", text: "How good a state is." },
            { title: "Action value $Q(s,a)$", text: "How good an action is, in a state." }, { title: "Model", text: "The agent's guess of how the world responds." },
          ] } },
          { type: "table", columns: ["Symbol", "Read as", "Example"], rows: [["$\\alpha$", "learning rate", "$0.1$"], ["$\\gamma$", "discount", "$0.9$"], ["$\\varepsilon$", "exploration rate", "$0.1$"]] },
          { type: "visual", visual: { kind: "table", title: "Typical settings", columns: ["", "Small", "Large"], rows: [["$\\alpha$", "slow, stable", "fast, noisy"], ["$\\gamma$", "short-sighted", "far-sighted"]] } },
        ],
      },
    ],
  },
  { id: "later", nav: "Policies", kind: "teach", heading: "Policies map states to actions", lead: "", source: null, steps: [], panel: null, status: "writing", queue_position: 0, started_at: Math.floor(Date.now() / 1000) - 12 },
  { id: "next", nav: "Value functions", kind: "teach", heading: "A value function predicts the return from a state", lead: "From returns to values.", source: null, steps: [], panel: null, status: "planned", queue_position: 4, planned_steps: ["What a value is, in plain words", "Values from one episode, by hand"] },
  { id: "broken", nav: "Model-based RL", kind: "teach", heading: "Model-based RL plans with a model", lead: "", source: null, steps: [], panel: null, status: "failed", error: "the model's draft didn't pass the checks" },
];

export function previewUnit(): UnitDetail {
  const u = structuredClone(fixture) as unknown as UnitDetail;
  if (u.page) {
    const at = u.page.sections.findIndex((s) => s.kind === "code");
    u.page.sections.splice(at < 0 ? u.page.sections.length : at, 0, ...structuredClone(extra));
  }
  return u;
}
