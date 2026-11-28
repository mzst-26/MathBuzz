# Mermaid guide

## Overview
Mermaid draws diagrams in the student's browser. It is bundled with the app, costs the server nothing and appears at
once, so prefer it to Graphviz for flowcharts, sequences, timelines and plans that are read on screen. You never
write Mermaid text. You choose one template and fill its params as JSON; our code writes the Mermaid source, quotes
every label and renders it with Mermaid's strict security level (no links, no clicks, no HTML).

Rules that hold for every template:
- Ids start with a letter and use only letters, digits and _ (good: `step1`, `co2`, `read_n`; bad: `1st`,
  `step-1`, `my step`). Ids are never shown, labels are. Words such as `end` are fine as ids because our code
  prefixes them.
- Labels are short phrases: at most 60 characters (some fields allow less or more, the schema says). They may not
  contain `"`, `\`, `<`, `>`, `{`, `}`, `#`, `$`, backticks, `|` or `;`. Write `x squared` or `x^2`, not HTML.
- Every link, message, transition or relation names ids defined in the same JSON. Unknown ids are refused with a
  list, so check them before you answer.
- Keep diagrams small enough to read on a phone: 5 to 12 boxes is ideal; the schema limits are hard caps, not goals.
- `title` is optional; use "" for none. A title is a short heading, not a sentence.

## Action diagram
Draws one diagram from one template. Pick the template whose "Use" line matches the request:

| Request sounds like | Template |
|---|---|
| steps of a method, an algorithm, if this then that | flowchart |
| who sends what to whom, in order | sequence |
| classes, inheritance, object design | classDiagram |
| states and events, automata, life cycles | stateDiagram |
| dates or periods in order | timeline |
| overview of a topic with branches | mindmap |
| a plan over days or weeks | gantt |
| database tables and their links | erDiagram |
| parts of a whole | pie |
| how an experience felt step by step | journey |
| a 2 by 2 judgement (effort and impact) | quadrant |
| a few numbers per category or a simple trend | xyChart |

If two templates could work, choose the simpler one. A diagram that needs more than the caps allow should be split
into two calls.

## Template flowchart
Use for algorithms and procedures. `steps`: 2 to 25 `{id, label, kind}` where kind is `start`, `step` (a box),
`decision` (a diamond), `io` (input or output) or `end`. `links`: `{from, to, label}`; the label is optional and
is normally `yes` or `no` after a decision. `direction`: `TD` (top down, default) or `LR` (left to right, for long
chains).
Good: a decision `n mod 2 = 0?` with two links out labelled `yes` and `no`. A loop is a link back to an earlier
step, for example `{"from": "inc", "to": "test"}`.
Bad: a decision with one way out; a step label that is a paragraph; loops written as text ("go back to 2").

## Template sequence
Use for message passing in time order. `actors`: 2 to 8 `{id, label}`. `messages`: 1 to 40 `{from, to, text,
kind}` where kind is `sync` (solid arrow, a call or request), `async` (open arrow, fire and forget) or `reply`
(dashed arrow back). `autonumber`: true numbers the messages, useful for protocols.
Good: TCP handshake with `SYN`, `SYN-ACK`, `ACK`; a hormone signalling chain with gland, blood, target cell.
Bad: a message from an actor that is not in `actors`; using a sequence for a plain list of steps (use flowchart).

## Template classDiagram
Use for object oriented design. `classes`: 1 to 12 `{name, attributes, methods}`. Names are ids (`BankAccount`).
Attributes and methods are short strings in UML style: `+balance: float`, `-owner: str`, `+deposit(amount) bool`.
They may use letters, digits, spaces and `_ + - ~ : , ( ) [ ] * .` only. `relations`: `{from, to, kind, label}`
with kind `inherits` (from is the subclass), `composition` (from owns to, to dies with it), `aggregation`,
`association`, `dependency` or `realization` (from implements the interface to).
Good: `{"from": "Circle", "to": "Shape", "kind": "inherits"}`. Bad: `{"from": "Shape", "to": "Circle", "kind":
"inherits"}` (backwards), generic angle brackets `List<int>` (write `List~int~`).

## Template stateDiagram
Use for automata and life cycles. `states`: 2 to 15 `{id, label}`; the label is shown, the id is shown when the
label is "". `start`: the first state id (an arrow from the start dot). `ends`: state ids with an arrow to the end
dot, may be empty for cycles. `transitions`: `{from, to, label}` with the event or input symbol as the label.
Good: a DFA with symbols `0` and `1`; mitosis phases; a traffic light cycle with no ends.
Bad: a transition label that is a sentence; a start id that is not a state.

## Template timeline
Use for chronology. `events`: 1 to 30 `{period, items}`. The period is a short label such as `1066`, `1914 to
1918` or `Bronze Age`; items are 1 to 4 short events in that period. Put periods in time order: the diagram does
not sort them.
Good: `{"period": "1945", "items": ["ENIAC runs", "von Neumann report"]}`.
Bad: one period holding ten events (split by year), or a period text that is a sentence.

## Template mindmap
Use for a topic overview. `root`: the central idea. `nodes`: 1 to 40 `{id, label, parent}`; parent "" puts the node
on the root, otherwise it names an earlier node. At most 3 levels below the root. List each parent before its
children.
Good: root `Photosynthesis` with `Inputs`, `Outputs` and `Where` under it and the inputs under `Inputs`.
Bad: a parent that comes after its child; 40 nodes on the first level (group them).

## Template gantt
Use for plans over time. `startDate`: `YYYY-MM-DD`, the day the first tasks start. `tasks`: 1 to 30 `{id, name,
section, days, after}`; days is 1 to 60; `after` is "" (starts on startDate) or the id of an earlier task (starts
when it ends). `section` groups bars under a heading such as `Week 1`; tasks with the same section should be next to
each other.
Good: notes, then flashcards after notes, then past papers after flashcards. Bad: `after` naming a later task or
itself.

## Template erDiagram
Use for data modelling. `entities`: 1 to 10 `{name, attributes}` where attributes are `{name, type, key}` with key
`PK`, `FK` or "". Types are one word (`int`, `string`, `date`). `relations`: `{from, to, fromCard, toCard, label}`
with cardinalities `one`, `zeroOrOne`, `many` (zero or more) or `oneOrMany`. The label is a verb (`makes`, `has`).
Good: Student one to many Enrolment, Course one to many Enrolment. Bad: a many to many line without a link entity
when teaching normalisation.

## Template pie
Use for parts of a whole. `slices`: 2 to 8 `{label, value}` with positive values (they do not need to add to 100;
Mermaid shows each share). `showData`: true prints the values in the legend.
Good: composition of dry air. Bad: values that are not parts of one whole (temperatures by month: use xyChart).

## Template journey
Use for experiences. `sections`: 1 to 6 `{name, steps}`; each step is `{task, score, actors}` with score 1 (very
bad) to 5 (very good) and up to 3 actor names.
Good: the steps of ordering food online with honest scores. Bad: scores outside 1 to 5 or a journey with one step.

## Template quadrant
Use for 2 by 2 judgements. `xLow`, `xHigh`, `yLow`, `yHigh` name the axis ends. `quadrants`: exactly 4 labels in
the order top right, top left, bottom left, bottom right. `points`: 1 to 15 `{label, x, y}` with x and y from 0 to
1 (0.5 is the middle).
Good: effort and impact of revision methods. Bad: quadrant labels in reading order (top left first), which puts
them in the wrong corners.

## Template xyChart
Use for a few numbers per category. `xLabels`: 2 to 20 category labels. `series`: 1 to 3 `{kind, values}` with kind
`bar` or `line`; every series has exactly one value per label. `yLabel`: the unit.
Good: rainfall per month as bars. Bad: a scientific function plot (use a plot or JSXGraph); series lengths that do
not match the labels.

## Mistakes
- Links that name ids not defined in the same JSON (the most common refusal). Check every from, to, start, ends,
  parent and after.
- Forbidden characters in labels: quotes, backslash, angle brackets, braces, #, $, backticks, | and ;.
- Long sentences as labels. A diagram is read at a glance: 2 to 6 words per box.
- Picking a template by its name instead of its use: a sequence of steps without actors is a flowchart.
- Too many boxes. If a diagram would need more than about 15 boxes, make two diagrams.
- Writing Mermaid code in a label. Labels are plain text and are shown exactly as written.
