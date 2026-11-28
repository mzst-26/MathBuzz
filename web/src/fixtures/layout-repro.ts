//repro figures rebuilt from the user screenshots in docs/research/shots (user-cycle-overlap.png,
//user-flow-edge-labels.png, user-matlab-one-line.png), used by the layout tests and the visual check page
import type { Visual } from "../lib/module";

//five nodes where the model gave edges between non adjacent nodes, labels that repeat node names,
//two edges between the same pair and long labels
export const cycleRepro: Visual = {
  kind: "cycle",
  title: "Reinforcement Learning Taxonomies",
  caption: "A diagram showing the main categories of reinforcement learning algorithms.",
  nodes: [
    { id: "mf", label: "Model-Free" },
    { id: "mb", label: "Model-Based" },
    { id: "vb", label: "Value-Based" },
    { id: "pb", label: "Policy-Based" },
    { id: "ac", label: "Actor-Critic" },
  ],
  edges: [
    { from: "mf", to: "vb", label: "Value-Based" },
    { from: "mf", to: "pb", label: "Policy-Based" },
    { from: "mb", to: "vb", label: "Value-Based" },
    { from: "mb", to: "vb", label: "plans with a learned model of the world" },
    { from: "vb", to: "ac", label: "Actor-Critic" },
    { from: "pb", to: "ac", label: "Actor-Critic" },
    { from: "pb", to: "ac", label: "adds a critic that scores each action" },
    { from: "mf", to: "mb", label: "contrast" },
  ],
};

//a left to right flow whose edge labels are wider than the gaps between the boxes
export const flowRepro: Visual = {
  kind: "flow",
  title: "RL Taxonomies and Coursework Choices",
  caption: "A flowchart showing how RL taxonomies guide the selection of algorithms for coursework projects.",
  nodes: [
    { id: "s", label: "Start", tone: "start" },
    { id: "r", label: "Project Requirements" },
    { id: "c", label: "Choose Algorithm" },
    { id: "i", label: "Implement", tone: "goal" },
  ],
  edges: [
    { from: "s", to: "r", label: "Define" },
    { from: "r", to: "c", label: "Taxonomies Guide" },
    { from: "c", to: "i", label: "Implement" },
  ],
};

//a staged MATLAB panel whose code arrived as one line with every statement after the other
const matlabOneLine = "num_states = 5; num_actions = 3; discount_factor = 0.9; P = rand(num_states, num_actions, num_states); P = P ./ sum(P, 3); R = rand(num_states, num_actions); V = zeros(num_states, 1); for it = 1:100, V_new = max(R + discount_factor * squeeze(sum(P .* reshape(V, 1, 1, []), 3)), [], 2); V = V_new; end";

export const matlabRepro: Visual = {
  kind: "code",
  title: "MATLAB Code for MDP Implementation",
  lang: "matlab",
  code: matlabOneLine,
  stages: [
    { lines: [1, 2, 3], title: "Define MDP parameters", text: "Set the number of states, actions, and discount factor." },
    { lines: [4, 5, 6], title: "Random model", text: "Make a random transition model and reward table." },
    { lines: [7], title: "Start values", text: "Start every state value at zero." },
    { lines: [8, 9, 10, 11], title: "Value iteration", text: "Repeat the Bellman update." },
  ],
};

//the same kind of code with the two characters backslash and n instead of line breaks
export const matlabEscapedRepro: Visual = {
  kind: "code",
  title: "MATLAB with escaped newlines",
  lang: "matlab",
  file: "descent.m",
  code: "% Gradient descent\\nx = 0;\\nfor k = 1:100\\n    x = x - 0.1 * (2 * (x - 3));\\nend\\ndisp(x)",
  stages: [{ lines: [4], title: "Update", text: "One step downhill." }, { lines: [6], title: "Show", text: "Print the answer." }],
};
