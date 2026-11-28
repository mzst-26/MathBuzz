// @ts-nocheck
//JSON schemas and the one line guide per kind for the director (split out of diagram.js, the Study Hub port; code unchanged)
import { ICON_NAMES } from './core.js';
/* ---------- JSON schemas for the director (llama.cpp turns them into a grammar) ---------- */
const S = { str: n => ({ type: 'string', maxLength: n }), id: { type: 'string', pattern: '^[a-z][a-z0-9_]{0,15}$' }, num: { type: 'string', maxLength: 10 } };
const beat = extra => ({ type: 'array', minItems: 2, maxItems: 7, items: { type: 'object', additionalProperties: false, required: ['say', 'show', 'hl'].concat(Object.keys(extra).filter(k => extra[k].req)),
  properties: Object.assign({ say: { type: 'string', minLength: 15, maxLength: 320 }, show: { type: 'array', maxItems: 8, items: { type: 'string', maxLength: 24 } }, hl: { type: 'array', maxItems: 4, items: { type: 'string', maxLength: 24 } } },
    Object.fromEntries(Object.entries(extra).map(([k, v]) => [k, v.s]))) } });
const obj = (req, props) => ({ type: 'object', additionalProperties: false, required: req, properties: props });
const ICON_ENUM = { enum: ICON_NAMES.length ? ICON_NAMES : ['robot'] };
const SCHEMAS = {
  canvas: obj(['kind', 'elements', 'arrows', 'beats'], { kind: { const: 'canvas' },
    elements: { type: 'array', minItems: 2, maxItems: 14, items: obj(['id', 'type', 'at', 'label'], { id: S.id, type: { enum: ['art', 'icon', 'box', 'circle', 'zone', 'text', 'number', 'formula'] },
      art: { type: 'string', maxLength: 40 }, style: { enum: ['3d', 'flat'] }, tex: { type: 'string', maxLength: 140 },
      at: { type: 'array', minItems: 2, maxItems: 2, items: { type: 'integer', minimum: 0, maximum: 7 } }, w: { type: 'integer', minimum: 1, maximum: 8 }, h: { type: 'integer', minimum: 1, maximum: 5 },
      icon: ICON_ENUM, label: S.str(44), sub: S.str(50), tone: { enum: ['ink', 'accent', 'teal', 'slate', 'green', 'red', 'gold', 'plum', 'mute'] } }) },
    arrows: { type: 'array', maxItems: 10, items: obj(['id', 'from', 'to', 'label'], { id: S.id, from: S.id, to: S.id, label: S.str(36), dashed: { type: 'boolean' }, bend: { type: 'integer', minimum: -3, maximum: 3 } }) },
    beats: beat({ token: { s: S.id }, move: { s: { type: 'array', maxItems: 3, items: obj(['id', 'to'], { id: S.id, to: { type: 'array', minItems: 2, maxItems: 2, items: { type: 'integer', minimum: 0, maximum: 7 } } }) } } }) }),
  plot: obj(['kind', 'x', 'curves', 'beats'], { kind: { const: 'plot' }, x: obj(['min', 'max', 'label'], { min: S.num, max: S.num, label: S.str(24) }), y: obj(['label'], { min: S.num, max: S.num, label: S.str(20) }),
    curves: { type: 'array', minItems: 1, maxItems: 3, items: obj(['id', 'fn', 'label'], { id: S.id, fn: S.str(80), label: S.str(24), tone: { enum: ['teal', 'accent', 'slate', 'plum', 'gold'] }, dashed: { type: 'boolean' } }) },
    points: { type: 'array', maxItems: 12, items: obj(['x', 'y'], { id: S.id, x: S.num, y: S.num, label: S.str(18) }) },
    lines: { type: 'array', maxItems: 3, items: obj(['id', 'label'], { id: S.id, x: S.num, y: S.num, label: S.str(20) }) },
    shade: obj(['curve', 'from', 'to'], { curve: S.id, from: S.num, to: S.num, label: S.str(20) }), marker: obj(['curve', 'x'], { curve: S.id, x: S.num, label: S.str(24) }),
    beats: beat({ at: { s: S.num } }) }),
  heatmap: obj(['kind', 'rows', 'cols', 'values', 'beats'], { kind: { const: 'heatmap' }, rows: { type: 'array', minItems: 1, maxItems: 6, items: S.str(18) }, cols: { type: 'array', minItems: 1, maxItems: 6, items: S.str(18) },
    values: { type: 'array', minItems: 1, maxItems: 6, items: { type: 'array', minItems: 1, maxItems: 6, items: S.num } }, rowTitle: S.str(20), colTitle: S.str(24), beats: beat({}) }),
  network: obj(['kind', 'layers', 'beats'], { kind: { const: 'network' }, layers: { type: 'array', minItems: 2, maxItems: 5, items: obj(['id', 'label', 'n'], { id: S.id, label: S.str(24), n: { type: 'integer', minimum: 1, maximum: 8 }, sub: S.str(20) }) },
    beats: beat({ active: { s: S.id } }) }),
  space3d: obj(['kind', 'axes', 'beats'], { kind: { const: 'space3d' }, axes: obj(['x', 'y', 'z'], { x: S.str(12), y: S.str(12), z: S.str(12) }),
    points: { type: 'array', maxItems: 40, items: obj(['x', 'y', 'z'], { x: S.num, y: S.num, z: S.num, g: { type: 'integer', minimum: 0, maximum: 4 } }) },
    vectors: { type: 'array', maxItems: 4, items: obj(['id', 'to', 'label'], { id: S.id, to: { type: 'array', minItems: 3, maxItems: 3, items: S.num }, from: { type: 'array', minItems: 3, maxItems: 3, items: S.num }, label: S.str(20) }) },
    surface: obj(['fn', 'range', 'label'], { fn: S.str(80), range: { type: 'array', minItems: 2, maxItems: 2, items: S.num }, label: S.str(30) }),
    plane: obj(['normal', 'd', 'label'], { normal: { type: 'array', minItems: 3, maxItems: 3, items: S.num }, d: S.num, label: S.str(24) }),
    beats: beat({ view: { s: { enum: ['front', 'side', 'top', 'turn'] } } }) }),
  flow: obj(['kind', 'layout', 'nodes', 'edges', 'beats'], { kind: { const: 'flow' }, layout: { enum: ['loop', 'row', 'col', 'grid'] },
    nodes: { type: 'array', minItems: 2, maxItems: 6, items: obj(['id', 'label'], { id: S.id, label: S.str(32), sub: S.str(48), icon: ICON_ENUM, at: { type: 'array', minItems: 2, maxItems: 2, items: { type: 'integer', minimum: 0, maximum: 3 } } }) },
    edges: { type: 'array', maxItems: 8, items: obj(['id', 'from', 'to', 'label'], { id: S.id, from: S.id, to: S.id, label: S.str(36) }) },
    groups: { type: 'array', maxItems: 2, items: obj(['id', 'label', 'nodes'], { id: S.id, label: S.str(28), nodes: { type: 'array', maxItems: 4, items: S.id } }) },
    beats: beat({ token: { s: S.id } }) }),
  table: obj(['kind', 'columns', 'rows', 'beats'], { kind: { const: 'table' }, columns: { type: 'array', minItems: 2, maxItems: 5, items: S.str(24) },
    rows: { type: 'array', minItems: 1, maxItems: 7, items: obj(['id', 'cells'], { id: S.id, cells: { type: 'array', minItems: 1, maxItems: 5, items: S.str(40) } }) }, beats: beat({}) }),
  compare: obj(['kind', 'columns', 'rows', 'beats'], { kind: { const: 'compare' }, columns: { type: 'array', minItems: 3, maxItems: 4, items: S.str(24) },
    rows: { type: 'array', minItems: 2, maxItems: 5, items: obj(['id', 'label', 'cells'], { id: S.id, label: S.str(20), cells: { type: 'array', minItems: 2, maxItems: 3, items: S.str(60) } }) }, beats: beat({}) }),
  grid: obj(['kind', 'rows', 'cols', 'cells', 'agent', 'beats'], { kind: { const: 'grid' }, rows: { type: 'integer', minimum: 2, maximum: 6 }, cols: { type: 'integer', minimum: 2, maximum: 6 },
    cells: { type: 'array', maxItems: 8, items: obj(['r', 'c', 'type', 'label'], { r: { type: 'integer', minimum: 0, maximum: 5 }, c: { type: 'integer', minimum: 0, maximum: 5 }, type: { enum: ['goal', 'pit', 'wall', 'start'] }, label: S.str(5) }) },
    agent: { type: 'array', minItems: 2, maxItems: 2, items: { type: 'integer', minimum: 0, maximum: 5 } },
    beats: beat({ agent: { s: { type: 'array', minItems: 2, maxItems: 2, items: { type: 'integer', minimum: 0, maximum: 5 } } },
      values: { s: { type: 'array', maxItems: 8, items: obj(['cell', 'v'], { cell: { type: 'string', pattern: '^[0-5]-[0-5]$' }, v: S.num }) } },
      arrows: { s: { type: 'array', maxItems: 8, items: obj(['cell', 'dir'], { cell: { type: 'string', pattern: '^[0-5]-[0-5]$' }, dir: { enum: ['up', 'down', 'left', 'right'] } }) } } }) }),
  timeline: obj(['kind', 'steps', 'total', 'beats'], { kind: { const: 'timeline' }, steps: { type: 'array', minItems: 2, maxItems: 8, items: obj(['id', 'label', 'value'], { id: S.id, label: S.str(8), value: S.num, note: S.str(28) }) },
    gamma: S.num, total: { type: 'boolean' }, totalLabel: S.str(14), axis: S.str(12), beats: beat({}) }),
  bars: obj(['kind', 'bars', 'beats'], { kind: { const: 'bars' }, bars: { type: 'array', minItems: 2, maxItems: 6, items: obj(['id', 'label', 'value'], { id: S.id, label: S.str(24), value: S.num }) }, unit: S.str(20), beats: beat({ pick: { s: S.id } }) }),
  scatter: obj(['kind', 'points', 'beats'], { kind: { const: 'scatter' }, ellipses: { type: 'array', maxItems: 3, items: obj(['id', 'cx', 'cy', 'sx', 'sy'], { id: S.id, cx: S.num, cy: S.num, sx: S.num, sy: S.num, rho: S.num, label: S.str(20) }) }, points: { type: 'array', minItems: 3, maxItems: 30, items: obj(['x', 'y'], { x: S.num, y: S.num, g: { type: 'integer', minimum: 0, maximum: 4 } }) },
    xLabel: S.str(24), yLabel: S.str(12), kmeans: obj(['init'], { init: { type: 'array', minItems: 2, maxItems: 4, items: { type: 'array', minItems: 2, maxItems: 2, items: S.num } } }),
    line: obj(['m', 'c'], { m: S.num, c: S.num }), beats: beat({ iter: { s: { type: 'integer', minimum: 0, maximum: 8 } } }) }),
  calc: obj(['kind', 'lines', 'beats'], { kind: { const: 'calc' }, lines: { type: 'array', minItems: 1, maxItems: 5, items: obj(['id', 'left', 'expr', 'result'], { id: S.id, left: S.str(24), expr: S.str(56), result: S.num }) }, beats: beat({}) }),
  tree: obj(['kind', 'nodes', 'beats'], { kind: { const: 'tree' }, nodes: { type: 'array', minItems: 2, maxItems: 12, items: obj(['id', 'label', 'parent'], { id: S.id, label: S.str(28), parent: { type: 'string', maxLength: 16 }, edge: S.str(20), icon: ICON_ENUM }) }, beats: beat({}) }),
  equation: obj(['kind', 'terms', 'beats'], { kind: { const: 'equation' }, terms: { type: 'array', minItems: 2, maxItems: 7, items: obj(['id', 'text', 'label'], { id: S.id, text: S.str(24), label: S.str(44) }) }, full: S.str(90), beats: beat({}) })
};
const schema = kind => SCHEMAS[kind] || null;

/* one line per kind for the director's prompt: what it is for and the ids beats can use */
const GUIDE = {
  plot: 'a graph of y = f(x) that code computes from your formula (fn uses x, numbers, + - * / ^, exp, log, sqrt, abs, sigmoid, relu, tanh, sin, cos): a loss curve, the sigmoid, a Gaussian bump, a straight line. Add points, reference lines (x or y), a shaded area under a curve, and a marker on a curve that moves to x = beat.at in each beat (gradient descent stepping downhill, a threshold sliding). ids: curve ids, point ids, line ids, "marker", "shade".',
  heatmap: 'a grid of numbers coloured by size: a confusion matrix, a Q-table, a covariance matrix, a probability table. rows/cols are labels, values the numbers (as strings). ids: cell "i-j" (row i, column j, from 1), rows "r1"…, columns "c1"….',
  network: 'a neural network drawn as layers of circles joined by weights (n = nodes in each layer, ≤ 8); beat.active = a layer id lights that layer and the weights into it, so a forward pass moves left to right one layer per beat. ids: layer ids, "<layer>:in" for the weights into a layer.',
  space3d: 'a real 3-D scene the student can watch turn: points (x,y,z) in up to 5 groups, arrows from the origin (vectors, e.g. principal components or a weight vector), a surface z = f(x, y) from your formula (a loss landscape, a bowl, a Gaussian hill), a plane (normal and d: normal·p = d). beat.view: front, side, top or turn (slow rotation). ids: "points", vector ids, "surface", "plane".',
  canvas: 'a free illustration, designed by you, on a grid of 8 columns × 5 rows (at=[col,row], w/h = cells spanned). Elements: "art" (a colourful picture from a library of 1,500 Fluent Emoji: give art = its name, e.g. robot, chicken, red-apple, coin, money-bag, bomb, trophy, books, laptop, bar-chart, light-bulb, brain, magnifying-glass-tilted-left, test-tube, globe-with-meridians, house, deciduous-tree, game-die, slot-machine, bullseye, chequered-flag, man-student, thinking-face; style "3d" for the soft 3-D look, "flat" for flat colour), "formula" (tex = LaTeX maths, typeset properly, e.g. G_t = \\sum_k \\gamma^k R_{t+k+1}), "icon" (a simple line icon: one of the icon names, with a short label), "box" and "circle" (a labelled shape, optionally with an icon), "zone" (a dashed background area that groups things, drawn behind), "text" (a short caption), "number" or "math" (a big value or formula). "arrows" join elements and say what flows from one to the other; dashed for "later" or "feedback", bend −3…3 to curve. beat.move slides an element to another cell (an agent walking, a point moving); beat.token sends a dot along an arrow. Lay elements out left to right in the order things happen, never two in the same cell, and leave space between them. ids: element and arrow ids. ICONS: ' + ICON_NAMES.join(', ') + '.',
  flow: 'boxes (each may have an icon) joined by labelled arrows: a process, a loop or who sends what to whom. layout "loop" for a cycle (2 nodes: first on top, second below; arrows go down the right and back up the left), "row" for a left-to-right pipeline, "grid" with node.at=[col,row] for anything else. groups draw a dashed frame round nodes that belong together (e.g. the parts inside one thing). beat.token = an edge id sends a dot along that arrow while it is spoken. ids: node ids, edge ids, group ids.',
  table: 'a table that a student reads row by row (counts, probabilities, a Q-table, before/after values). ids: row ids; a cell is "rowid.N" (N = column number from 1).',
  compare: 'a comparison matrix: columns[0] is the row-label heading, the other columns are the things compared (2–3), each row is one aspect (given, goal, example…). ids: row ids, cells "rowid.N".',
  grid: 'a grid world: cells with goal / pit / wall / start; the agent moves one cell per beat (beat.agent=[row,col]); beat.values writes numbers in cells (cell "r-c"); beat.arrows draws the policy. ids: cells "r-c".',
  timeline: 'rewards along time steps, left to right, with a running total box (total: true); with gamma the code adds the discount weights and discounted values itself. ids: step ids, "total".',
  bars: 'bars comparing a few values (e.g. average payout of each slot machine); beat.pick = a bar id marks the best one. ids: bar ids.',
  scatter: 'points in 2-D; with kmeans.init the code runs k-means and beat.iter = n shows the centroids and colours after n updates; line {m,c} draws y = m·x + c. ids: "centroids", "line".',
  calc: 'a worked calculation, one line per step: left side, the arithmetic with the numbers put in, the result. The code checks every result. ids: line ids.',
  tree: 'a hierarchy or a decision/backup tree drawn top-down (node.parent = id of the node above, "" for the root). ids: node ids.',
  equation: 'one equation in a line, every term with a short label of what it means underneath; beats reveal and highlight terms one at a time. ids: term ids.'
};

export { S, beat, obj, ICON_ENUM, SCHEMAS, schema, GUIDE };
