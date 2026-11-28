# Graphviz guide

## Overview
Graphviz lays out diagrams automatically: you only say WHAT is connected, never WHERE things go. You never write
DOT code. You choose one template and fill its params as JSON; our code turns them into a diagram (SVG and PNG).
Use it when a picture of structure (links, order, hierarchy, flow) teaches better than words. Keep diagrams small:
5 to 15 boxes is ideal for a student, 40 is the limit. Labels are short phrases (at most 60 characters, a few
templates allow 120), with no quotes, backslashes, angle brackets, braces, #, $, | or backticks.
Every id is a short name that starts with a letter and has only letters, digits and _ (good: `co2`, `step_1`;
bad: `1st`, `step-1`, `my node`). Ids are never shown; labels are.

## Action draw
Draws one diagram from one template. Pick the template whose "Use" matches the request, then fill only the params
listed for it. Every link (edge, branch, transition, dependsOn, parent, eats) must name ids you defined in the same
JSON, or the call is refused with the list of unknown ids.
Params common to many templates: `title` (optional short heading, use "" for none), `direction` (`TB` top to
bottom, `LR` left to right; use `LR` for long chains, `TB` for trees).

## Template conceptMap
Use for a topic overview: how ideas relate. nodes: 2 to 40 `{id, label, group}`; group 0 to 5 picks a colour
(same group = same kind of thing). edges: 1 to 80 `{from, to, label}`; the label is a short verb phrase read
"from label to" (good: `{"from": "light", "to": "chloro", "label": "absorbed by"}`; bad: a whole sentence, or a
label on every edge saying "relates to"). layout: `dot` (layered, default), `neato` or `fdp` (organic, for webs
with no clear top).

## Template flowchart
Use for an algorithm or procedure. steps: 2 to 25 `{id, label, kind}` with kind `start`, `step`, `decision`, `io`
(input or output) or `end`. links: `{from, to, label}`. A decision needs two links out, labelled `yes` and `no`.
Good decision label: `n mod 2 = 0?`. Bad: a decision with one way out, or loops drawn as text instead of a link
back to an earlier step.

## Template decisionTree
Use for classification trees and identification keys. nodes: 3 to 31 `{id, label, kind}` (`question` or `leaf`).
branches: `{from, to, label}` where label is the answer (`yes`, `no`, `> 5 cm`). Each node has one parent.
Leaves hold the class or result. Bad: two branches into the same leaf; reuse a label, not an id.

## Template hierarchy
Use when each item has one parent: taxonomies, org charts, chapter outlines, family lines. items: 2 to 60
`{id, label, parent}`; the root has parent "". Colours follow depth. Good: a root "Vertebrates" with "Mammals",
"Birds" under it. Bad: an item whose parent is itself, or a parent id that is not in items.

## Template stateMachine
Use for automata, protocols and life cycles. states: `{id, label}` (label optional, the id is shown when it is
empty). start: one state id. accepting: ids drawn as double circles (may be empty). transitions: `{from, to,
symbol}`; transitions between the same two states are merged into one arrow with symbols joined by commas.
Good symbol: `0`, `1`, `coin`. Bad: a sentence as a symbol.

## Template binaryTree
Use for binary search trees and heaps. values: 1 to 31 integers, the insertion order for `bst`. kind: `bst`
(insert in order), `minHeap` (heapified, smallest on top) or `levelOrder` (the list as a complete tree).
highlight: values to colour (for "find 40", give [40]). Good: `{"values": [50, 30, 70], "kind": "bst"}`.
Bad: letters as values; only integers from -999 to 999.

## Template networkGraph
Use for graph theory and networks. nodes: `{id, label}`; edges: `{a, b, weight}`; directed: false for roads and
friendships, true for one-way links. showWeights: draw the weights. layout: `neato` (default), `circo` (a ring),
`dot` (layered). highlight: a path as a list of node ids in order, its edges are drawn bold (a shortest path,
a spanning tree walk). Bad: a highlight path that jumps between nodes with no edge.

## Template dependencyGraph
Use for prerequisites, study plans and build or task order. items: `{id, label, dependsOn}`; dependsOn lists what
must come first. Arrows point from the need to the item that needs it. Cycles are refused. highlight: ids to colour
(the target topic). direction: `LR` default.

## Template causeEffect
Use for "why did it happen": an effect with 1 to 6 categories, each with 1 to 6 short causes. Good:
`{"effect": "Outbreak of World War I", "categories": [{"name": "Alliances", "causes": ["Triple Entente"]}]}`.
Bad: one category holding every cause; group them (economic, political, social...).

## Template foodWeb
Use for food chains and webs. species: `{id, label, level}` with level 1 for producers (plants, algae), 2 for
herbivores, 3 and up for predators. eats: `{eater, eaten}`. Arrows are drawn from the eaten to the eater because
energy flows that way. Bad: swapping eater and eaten.

## Template neuralNet
Use for neural network architecture. layers: 2 to 6 `{name, units, kind}` with units 1 to 8 drawn (for 784
inputs, draw 8 and name the layer "Input (784)"). kind: `input`, `hidden`, `output`. showAllEdges: true draws
every connection (fully connected).

## Mistakes
1. Writing DOT, HTML or code anywhere: only JSON values are allowed.
2. Linking to an id that was never defined, or defining the same id twice.
3. Long labels: keep them under 60 characters; put detail in the lesson text, not in the boxes.
4. Too many boxes: more than 15 is hard to read; split into two diagrams.
5. Quotes, backslashes, angle brackets, braces, #, $, | or backticks in labels are refused.
6. Choosing flowchart for a hierarchy or hierarchy for a process: process = flowchart, one parent each = hierarchy.
