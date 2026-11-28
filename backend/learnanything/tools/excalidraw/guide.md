# Excalidraw guide

## Overview
Excalidraw is a hand drawn style whiteboard that opens in the student's browser. It is for active learning: the
student draws, moves, labels and finishes the board themselves, which makes them retrieve and explain ideas instead
of reading. You never write scene JSON or code. You pick one starter layout and fill in its words; our code lays
out the shapes and the student edits everything. The board is heavy (about 1.5 MB), so it only loads when the
student opens it: prefer Mermaid or Graphviz when the student only needs to look at a diagram.

Rules for every template:
- `prompt` is the task, written to the student in one or two sentences ("Draw the water cycle from memory").
  A board without a task is rarely useful.
- Leave gaps on purpose: empty labels ("") become empty boxes for the student to fill. A board that is already
  complete teaches less than one that asks for the missing half.
- Labels are short plain text without quotes, backslash, angle brackets, braces, #, $, backticks, | or ;.
- Ids start with a letter and use letters, digits and _ only.

## Action board
Opens one editable board. Pick the layout by the request:

| Request sounds like | Template |
|---|---|
| draw it yourself, explain it back, from memory | blankBoard |
| start me a concept map to finish | conceptSketch |
| steps to annotate | flowSketch |
| a cycle | cycleSketch |
| compare and contrast, sort into groups | vennSketch |
| label the parts | labelSketch |
| a hierarchy or classification to extend | treeSketch |
| for and against, pros and cons | compareColumns |
| put events in order, fill the dates | timelineSketch |
| why did it happen and what followed | causeEffectSketch |

## Template blankBoard
Use for free recall. Only `prompt`. Good: "Sketch how a neuron passes a signal to the next one. Label the synapse."

## Template conceptSketch
Use for a starter concept map. `boxes`: 2 to 16 `{id, label, colour}` with colour `plain`, `blue`, `green`,
`yellow`, `red` or `violet` (same colour = same kind of thing); `arrows`: 0 to 24 `{from, to, label}` naming box ids.
Give about half the links and ask for the rest in the prompt.

## Template flowSketch
Use for 2 to 8 steps in a row. The student annotates or reorders them. Good: the stages of enzyme action.

## Template cycleSketch
Use for 3 to 8 stages arranged in a ring. Ask the student to name the process on each arrow.

## Template vennSketch
Use for compare and contrast. `sets`: 2 or 3 circle titles; `items`: up to 12 loose items placed below the circles
for the student to drag into the right region. Good: plant cell and animal cell with organelles.

## Template labelSketch
Use for labelling. `centre` names the object; `labels`: 2 to 8 label boxes around it, "" for an empty box. Mix given
and empty labels.

## Template treeSketch
Use for a hierarchy. `nodes`: 2 to 15 `{id, label, parent}` with exactly one root (parent "") and every parent
listed before its children.

## Template compareColumns
Use for two sided arguments. `left` and `right` are the column titles; `leftItems` and `rightItems` up to 8 starter
points each. Ask the student to add and weigh points.

## Template timelineSketch
Use for chronology. `marks`: 2 to 10 `{date, event}` in time order; an empty event is a gap to fill.

## Template causeEffectSketch
Use for explanation. `event` in the middle, `causes` (left) and `effects` (right), 1 to 6 each; "" leaves a gap.

## Mistakes
- Using a board when the student only needs to see a diagram (use Mermaid or Graphviz, they are lighter).
- Filling every box: leave gaps the student must think to fill.
- Missing or vague prompts ("Draw something"). Say exactly what to draw and label.
- Arrows or parents that name ids not in the board.
