// @ts-nocheck
/* Ported from the Study Hub (tools/forge/recipes.mjs) into Learn Anything's kit. Environment-neutral: no node:
   imports. Changes from the original: imports (diagram kit, art name lookup from ./art.js, speech from ./speak.js);
   fillRecipe accepts o.findArt to override the picture lookup. The recipes themselves are verbatim. */
/* Scene recipes (docs/VIDEO_SWARM.md "v3: recipes"). A recipe is a designed, tested scene: the layout, the pictures'
   places, the arrows, what appears in which beat and every calculation are fixed in code. The director model only
   chooses a recipe and fills short slots (names, numbers, picture names, a formula) and the spoken lines, so a small
   model spends its context on WHAT to teach, not on drawing. Every recipe is tested with the longest text each slot
   allows (tools/forge/test.mjs "recipes"), so a filled recipe can never overlap or run off the frame.
   Spoken lines sit next to the part they talk about ("say_*" fields, and "say" inside list items); they are read
   in the order of recipe.order while that part appears. They may use placeholders such as {new}, which code fills
   with the computed number. */
import D from './diagram.js';
import { findArt } from './art.js';
import { speakable, speakIssues } from './speak.js';

/* ---------- slot types ---------- */
const text = (max, desc, o = {}) => ({ t: 'text', max, desc, ...o });
const num = (desc, o = {}) => ({ t: 'num', desc, ...o });
const pic = (desc, def) => ({ t: 'pic', desc, def });
const tex = (desc, o = {}) => ({ t: 'tex', max: 90, desc, ...o });
const say = (desc, o = {}) => ({ t: 'say', desc, ...o });
const list = (item, min, max, desc) => ({ t: 'list', item, min, max, desc });
const pick = (values, desc) => ({ t: 'pick', values, desc });

/* ---------- small builders ---------- */
const E = (id, type, at, w, h, o = {}) => ({ id, type, at, w, h, ...o });
const ART = (id, name, at, w, h, label, o = {}) => E(id, 'art', at, w, h, { art: name, style: '3d', label, ...o });
const AR = (id, from, to, label = '', o = {}) => ({ id, from, to, label, ...o });
const B = (say_, show = [], hl = [], o = {}) => ({ say: say_, show, hl, ...o });
const f = (x, d = 3) => D.fmt(x, d).replace('−', '-');
const N = (s) => Number(String(s).replace('−', '-'));
const canvas = (elements, arrows, beats) => ({ kind: 'canvas', elements, arrows, beats });

/* =====================================================================================================
   THE RECIPES. family: story | process | numbers | graphs | structure | check
   moves (the teaching move a recipe suits): question, picture, mechanism, example, numbers, notation, mistake,
   compare, summary
   ===================================================================================================== */
export const RECIPES = [];
const R = (r) => { RECIPES.push(r); return r; };

/* ----------------------------------------------- story ----------------------------------------------- */
R({ id: 'agent-loop', family: 'story', moves: ['picture', 'mechanism'],
  use: 'Something acts on a world and gets feedback that changes what it does next (an agent and its environment, a learner and a teacher, a model being trained).',
  slots: { agent_pic: pic('picture of the one who acts', 'robot'), agent: text(16, 'who acts, e.g. "robot vacuum"'),
    world_pic: pic('picture of the world it acts on', 'house'), world: text(16, 'what it acts on, e.g. "the room"'),
    action: text(20, 'what goes from the actor to the world, e.g. "moves left"'), state: text(20, 'what comes back, e.g. "new position"'),
    reward_pic: pic('picture of the feedback signal', 'star'), reward: text(14, 'the feedback, e.g. "+1 for dust"'),
    lesson: text(58, 'one short line under the picture: what the loop achieves'),
    say_agent: say('introduce the one who acts and what it wants'), say_world: say('introduce the world'),
    say_action: say('it acts: what it does to the world'), say_feedback: say('what comes back: the new situation and the feedback'),
    say_lesson: say('why the loop matters: how the feedback changes the next action') },
  order: ['say_agent', 'say_world', 'say_action', 'say_feedback', 'say_lesson'],
  build: (s) => canvas([
    ART('agent', s.agent_pic, [0, 0], 2, 3, s.agent), ART('world', s.world_pic, [6, 0], 2, 3, s.world),
    ART('rew', s.reward_pic, [6, 3], 1, 1, ''), E('rewt', 'text', [3, 3], 2, 1, { label: s.reward, tone: 'green' }),
    E('lesson', 'text', [0, 4], 8, 1, { label: s.lesson, tone: 'teal' })],
  [AR('act', 'agent', 'world', s.action, { bend: 2 }), AR('see', 'world', 'agent', s.state, { bend: 2 })],
  [B(s.say_agent, ['agent'], ['agent']), B(s.say_world, ['world'], ['world']), B(s.say_action, ['act'], ['act'], { token: 'act' }),
    B(s.say_feedback, ['see', 'rew', 'rewt'], ['see', 'rewt'], { token: 'see', move: [{ id: 'rew', to: [1, 3] }] }), B(s.say_lesson, ['lesson'], ['lesson', 'agent'])]) });

R({ id: 'analogy', family: 'story', moves: ['picture'],
  use: 'Explain a new idea through something everyday: two or three matching pairs between the everyday thing and the ML idea.',
  slots: { life_pic: pic('picture of the everyday thing', 'cook'), life: text(18, 'the everyday thing, e.g. "tasting a soup"'),
    ml_pic: pic('picture of the ML idea', 'robot'), ml: text(18, 'the ML idea, e.g. "training a model"'),
    pairs: list({ life: text(22, 'a part of the everyday thing'), ml: text(22, 'the matching ML part'), say: say('say how these two match') }, 2, 3, 'matching parts, in teaching order'),
    say_intro: say('set up the comparison: the everyday thing and the idea it explains'), say_end: say('where the analogy stops working, or what it shows best') },
  order: ['say_intro', 'pairs[].say', 'say_end'],
  build: (s) => {
    const n = s.pairs.length, els = [ART('life', s.life_pic, [0, 0], 2, 2, s.life), ART('ml', s.ml_pic, [6, 0], 2, 2, s.ml)], arrows = [], beats = [B(s.say_intro, ['life', 'ml'], ['life', 'ml'])];
    const rows = n === 2 ? [2, 3] : [2, 3, 4];
    s.pairs.forEach((p, i) => {
      els.push(E('l' + i, 'box', [0, rows[i]], 3, 1, { label: p.life, tone: 'gold' }), E('m' + i, 'box', [5, rows[i]], 3, 1, { label: p.ml, tone: 'teal' }));
      arrows.push(AR('p' + i, 'l' + i, 'm' + i, '', { dashed: true }));
      beats.push(B(p.say, ['l' + i, 'm' + i, 'p' + i], ['l' + i, 'm' + i], { token: 'p' + i }));
    });
    els.push(E('eq', 'icon', [3, 0], 2, 2, { icon: 'swap', label: 'is like', tone: 'accent' }));
    beats[0].show.push('eq');
    beats.push(B(s.say_end, [], ['life', 'ml']));
    return canvas(els, arrows, beats);
  } });

R({ id: 'problem-hook', family: 'story', moves: ['question'],
  use: 'Open with the problem the idea solves: a character faces a choice or puzzle, with two or three possible answers to think about (do not give the answer).',
  slots: { who_pic: pic('picture of who has the problem', 'thinking-face'), who: text(16, 'who, e.g. "a gambler"'),
    question: text(64, 'the problem as a short question shown on screen'),
    options: list({ pic: pic('picture of this option', 'red-question-mark'), label: text(18, 'a possible answer'), say: say('say what this option would mean') }, 2, 3, 'possible answers'),
    say_who: say('introduce who has the problem and the situation'), say_question: say('ask the question in spoken words'), say_end: say('say what the section will show, without answering yet') },
  order: ['say_who', 'say_question', 'options[].say', 'say_end'],
  build: (s) => {
    const n = s.options.length, cols = n === 2 ? [2, 5] : [1, 3.5, 6].map(Math.round), els = [ART('who', s.who_pic, [0, 0], 2, 2, s.who), E('q', 'box', [2, 0], 6, 2, { label: s.question, icon: 'question', tone: 'accent' })];
    const beats = [B(s.say_who, ['who'], ['who']), B(s.say_question, ['q'], ['q'])];
    const at = n === 2 ? [[1, 2], [5, 2]] : [[0, 2], [3, 2], [6, 2]];
    s.options.forEach((o, i) => { els.push(ART('o' + i, o.pic, at[i], 2, 3, o.label)); beats.push(B(o.say, ['o' + i], ['o' + i])); });
    void cols;
    beats.push(B(s.say_end, [], ['q']));
    return canvas(els, [], beats);
  } });

R({ id: 'myth-fact', family: 'story', moves: ['mistake'],
  use: 'A common mistake about the idea next to what is actually true, and why (a misconception scene).',
  slots: { pic: pic('picture for the topic', 'thinking-face'), myth: text(60, 'the mistaken belief, short'), fact: text(60, 'what is true instead, short'),
    why: text(70, 'the reason in one short line'), say_myth: say('state the mistaken belief as something students often think'),
    say_fact: say('say what is actually true'), say_why: say('explain why, with the section\'s example if it has one') },
  order: ['say_myth', 'say_fact', 'say_why'],
  build: (s) => canvas([ART('pic', s.pic, [0, 1], 2, 2, ''), E('myth', 'box', [2, 0], 6, 2, { label: s.myth, icon: 'cross', tone: 'red' }),
    E('fact', 'box', [2, 2], 6, 2, { label: s.fact, icon: 'check', tone: 'green' }), E('why', 'text', [0, 4], 8, 1, { label: s.why, tone: 'teal' })], [],
  [B(s.say_myth, ['pic', 'myth'], ['myth']), B(s.say_fact, ['fact'], ['fact']), B(s.say_why, ['why'], ['why', 'fact'])]) });

R({ id: 'before-after', family: 'story', moves: ['picture', 'mechanism'],
  use: 'Something changes: how it looks before, the operation applied, how it looks after (scaling data, projecting with PCA, training a model, filtering).',
  slots: { before_pic: pic('picture of the before state', 'package'), before: text(20, 'the before state'), before_sub: text(30, 'one detail of the before state'),
    op_icon: pick(['process', 'update', 'sort', 'split', 'merge', 'sliders', 'tool', 'clean', 'focus', 'layers', 'move', 'shuffle'], 'icon for the operation'),
    op: text(22, 'the operation, e.g. "subtract the mean"'), after_pic: pic('picture of the after state', 'sparkles'), after: text(20, 'the after state'),
    after_sub: text(30, 'one detail of the after state'), gain: text(60, 'what is better afterwards, short'),
    say_before: say('describe the before state'), say_op: say('describe the operation'), say_after: say('describe the after state'), say_gain: say('why it helps') },
  order: ['say_before', 'say_op', 'say_after', 'say_gain'],
  build: (s) => canvas([E('bz', 'zone', [0, 0], 3, 4, { label: 'before' }), ART('before', s.before_pic, [0, 1], 3, 2, s.before), E('bs', 'text', [0, 3], 3, 1, { label: s.before_sub, tone: 'mute' }),
    E('op', 'box', [3, 1], 2, 2, { label: s.op, icon: s.op_icon, tone: 'accent' }),
    E('az', 'zone', [5, 0], 3, 4, { label: 'after' }), ART('after', s.after_pic, [5, 1], 3, 2, s.after), E('as', 'text', [5, 3], 3, 1, { label: s.after_sub, tone: 'mute' }),
    E('gain', 'text', [0, 4], 8, 1, { label: s.gain, tone: 'teal' })],
  [AR('in', 'before', 'op'), AR('out', 'op', 'after')],
  [B(s.say_before, ['bz', 'before', 'bs'], ['before']), B(s.say_op, ['op', 'in'], ['op'], { token: 'in' }), B(s.say_after, ['az', 'after', 'as', 'out'], ['after'], { token: 'out' }), B(s.say_gain, ['gain'], ['gain'])]) });

R({ id: 'inside-parts', family: 'story', moves: ['mechanism'],
  use: 'Open up one thing to show the two or three parts inside it and how they pass information (inside an agent, a classifier, a neural network layer).',
  slots: { outer_pic: pic('picture of the whole thing', 'robot'), outer: text(18, 'the whole thing'), zone: text(24, 'name for what is inside, e.g. "inside the agent"'),
    parts: list({ icon: pick(['brain', 'chip', 'gauge', 'map', 'target', 'calculator', 'book', 'search', 'sliders', 'layers', 'choice', 'graph', 'data', 'idea', 'key'], 'icon'), label: text(18, 'name of the part'), sub: text(26, 'what it does, short'), say: say('what this part does') }, 2, 3, 'the parts, in the order information flows'),
    link: text(60, 'one short line on what passes between the parts, e.g. "each part hands its result to the next"'), say_outer: say('introduce the whole thing'), say_end: say('how the parts work together') },
  order: ['say_outer', 'parts[].say', 'say_end'],
  build: (s) => {
    const n = s.parts.length, els = [ART('outer', s.outer_pic, [0, 0], 2, 1, ''), E('ot', 'text', [2, 0], 3, 1, { label: s.outer, tone: 'ink' }), E('in', 'zone', [0, 1], 8, 4, { label: s.zone })], arrows = [], beats = [B(s.say_outer, ['outer', 'ot', 'in'], ['outer'])];
    const cols = n === 2 ? [1, 5] : [0, 3, 6];
    s.parts.forEach((p, i) => {
      els.push(E('p' + i, 'box', [cols[i], 2], 2, 2, { label: p.label, sub: p.sub, icon: p.icon, tone: ['teal', 'gold', 'plum'][i] }));
      if (i) arrows.push(AR('l' + i, 'p' + (i - 1), 'p' + i));
      beats.push(B(p.say, ['p' + i].concat(i ? ['l' + i] : []), ['p' + i], i ? { token: 'l' + i } : {}));
    });
    els.push(E('lk', 'text', [0, 4], 8, 1, { label: s.link, tone: 'mute' }));
    beats.push(B(s.say_end, ['lk'], ['in']));
    return canvas(els, arrows, beats);
  } });

/* ---------------------------------------------- process ---------------------------------------------- */
R({ id: 'pipeline', family: 'process', moves: ['mechanism', 'picture'],
  use: 'Three or four stages in order, with the thing being processed moving from stage to stage (data → features → model → prediction; image → layers → class).',
  slots: { carrier_pic: pic('picture of the thing that travels through the stages', 'page-facing-up'), carrier: text(12, 'name of the travelling thing'),
    stages: list({ pic: pic('picture of the stage', 'gear'), label: text(16, 'stage name'), sub: text(28, 'what happens there, short'), say: say('what happens at this stage') }, 3, 4, 'stages in order'),
    result: text(60, 'one short line: what comes out at the end'), say_intro: say('introduce the thing that travels and where it goes'), say_end: say('what comes out and why it matters') },
  order: ['say_intro', 'stages[].say', 'say_end'],
  build: (s) => {
    const n = s.stages.length, cols = n === 3 ? [0, 3, 6] : [0, 2, 4, 6], els = [], arrows = [], beats = [];
    s.stages.forEach((st, i) => { els.push(ART('s' + i, st.pic, [cols[i], 0], 2, 3, st.label, { sub: st.sub })); if (i) arrows.push(AR('a' + i, 's' + (i - 1), 's' + i)); });
    els.push(ART('c', s.carrier_pic, [cols[0], 3], 1, 1, ''), E('ct', 'text', [cols[0] + 1, 3], 1, 1, { label: s.carrier, tone: 'accent' }), E('res', 'text', [0, 4], 8, 1, { label: s.result, tone: 'teal' }));
    // the carrier label sits next to the carrier at the start and travels with it
    beats.push(B(s.say_intro, ['c', 'ct'], ['c']));
    s.stages.forEach((st, i) => beats.push(B(st.say, ['s' + i].concat(i ? ['a' + i] : []), ['s' + i], { ...(i ? { token: 'a' + i } : {}), move: [{ id: 'c', to: [cols[i], 3] }, { id: 'ct', to: [cols[i] + 1, 3] }] })));
    beats.push(B(s.say_end, ['res'], ['res']));
    return canvas(els, arrows, beats);
  } });

R({ id: 'cycle', family: 'process', moves: ['mechanism'],
  use: 'Steps that repeat in a loop until a stopping rule is met (k-means assign/update, training epochs, policy iteration, EM).',
  slots: { steps: list({ icon: pick(['target', 'update', 'search', 'calculator', 'move', 'sort', 'graph', 'choice', 'action', 'observe', 'data', 'split', 'merge', 'gauge'], 'icon'), label: text(18, 'step name'), sub: text(26, 'what it does, short'), say: say('what happens in this step') }, 3, 4, 'the steps in order'),
    stop: text(34, 'the stopping rule, short, e.g. "until nothing changes"'), say_intro: say('say what the loop is for'), say_stop: say('when the loop stops and what you have then') },
  order: ['say_intro', 'steps[].say', 'say_stop'],
  build: (s) => {
    const n = s.steps.length, at = n === 3 ? [[3, 0], [5, 3], [1, 3]] : [[1, 0], [5, 0], [5, 3], [1, 3]];
    const els = s.steps.map((st, i) => E('s' + i, 'box', at[i], 2, 2, { label: st.label, sub: st.sub, icon: st.icon, tone: ['teal', 'gold', 'plum', 'slate'][i] }));
    els.push(E('stop', 'box', n === 3 ? [5, 0] : [3, 2], n === 3 ? 3 : 2, 1, { label: s.stop, icon: 'loop', tone: 'accent' }));
    const arrows = s.steps.map((_, i) => AR('a' + i, 's' + i, 's' + ((i + 1) % n), '', { bend: n === 3 ? 0 : 0 }));
    const beats = [B(s.say_intro, ['s0'], [])];
    s.steps.forEach((st, i) => beats.push(B(st.say, ['s' + i].concat(i ? ['a' + (i - 1)] : []), ['s' + i], i ? { token: 'a' + (i - 1) } : {})));
    beats.push(B(s.say_stop, ['stop', 'a' + (n - 1)], ['stop'], { token: 'a' + (n - 1) }));
    return canvas(els, arrows, beats);
  } });

R({ id: 'black-box', family: 'process', moves: ['picture', 'mechanism'],
  use: 'Inputs go into a model or function and an output comes out (a classifier, a regression model, a policy).',
  slots: { inputs: list({ pic: pic('picture of the input', 'page-facing-up'), label: text(16, 'the input') }, 1, 3, 'inputs'),
    model: text(18, 'the model or function'), model_sub: text(28, 'what it does inside, short'), out_pic: pic('picture of the output', 'label'), out: text(18, 'the output'),
    formula: tex('optional: the model as a formula in LaTeX, e.g. \\hat{y} = w x + b (leave empty if none)', { opt: true }),
    say_in: say('what goes in'), say_model: say('what the model does with it'), say_out: say('what comes out'), say_formula: say('read the formula in words, or say how it is used', { opt: true }) },
  order: ['say_in', 'say_model', 'say_out', 'say_formula'],
  build: (s) => {
    const n = s.inputs.length, rows = n === 1 ? [1] : n === 2 ? [0, 2] : [0, 1.5, 3].map(Math.round);
    const ats = n === 3 ? [[0, 0], [0, 1.6], [0, 3.2]].map(([c, r]) => [c, Math.round(r)]) : rows.map((r) => [0, r]);
    const els = s.inputs.map((x, i) => ART('i' + i, x.pic, n === 3 ? [0, [0, 1, 2][i] * 1 + [0, 1, 2][i] * 0 + i] : ats[i], 2, n === 3 ? 1 : 2, x.label));
    if (n === 3) els.forEach((e, i) => { e.at = [0, [0, 2, 4][i] > 3 ? 3 : [0, 1, 3][i]]; e.h = 1; });
    els.push(E('m', 'box', [3, 1], 2, 2, { label: s.model, sub: s.model_sub, icon: 'chip', tone: 'accent' }), ART('o', s.out_pic, [6, 1], 2, 2, s.out));
    if (s.formula) els.push(E('f', 'formula', [2, 3], 4, 2, { tex: s.formula }));
    const arrows = s.inputs.map((_, i) => AR('ai' + i, 'i' + i, 'm')).concat([AR('ao', 'm', 'o')]);
    const beats = [B(s.say_in, s.inputs.map((_, i) => 'i' + i), s.inputs.map((_, i) => 'i' + i)), B(s.say_model, ['m', ...s.inputs.map((_, i) => 'ai' + i)], ['m'], { token: 'ai0' }),
      B(s.say_out, ['o', 'ao'], ['o'], { token: 'ao' })];
    if (s.formula && s.say_formula) beats.push(B(s.say_formula, ['f'], ['f']));
    return canvas(els, arrows, beats);
  } });

R({ id: 'choice-split', family: 'process', moves: ['mechanism', 'compare'],
  use: 'A decision with two branches and how often each is taken (epsilon-greedy explore or exploit, a classifier threshold, accept or reject).',
  slots: { who_pic: pic('picture of who decides', 'robot'), who: text(14, 'who decides'), question: text(30, 'the decision, short'),
    a_pic: pic('picture of branch A', 'trophy'), a: text(18, 'branch A'), a_when: text(20, 'how often or when A, e.g. "90% of the time"'),
    b_pic: pic('picture of branch B', 'game-die'), b: text(18, 'branch B'), b_when: text(20, 'how often or when B'),
    say_who: say('who decides and what about'), say_question: say('the decision they face'), say_a: say('branch A and when it is taken'), say_b: say('branch B and when it is taken'), say_why: say('why both branches are needed') },
  order: ['say_who', 'say_question', 'say_a', 'say_b', 'say_why'],
  build: (s) => canvas([ART('who', s.who_pic, [0, 1], 2, 2, s.who), E('q', 'box', [2, 1], 2, 2, { label: s.question, icon: 'choice', tone: 'accent' }),
    ART('a', s.a_pic, [5, 0], 3, 2, s.a), ART('b', s.b_pic, [5, 3], 3, 2, s.b)],
  [AR('wq', 'who', 'q'), AR('qa', 'q', 'a', s.a_when, { tone: 'green' }), AR('qb', 'q', 'b', s.b_when, { tone: 'plum' })],
  [B(s.say_who, ['who'], ['who']), B(s.say_question, ['q', 'wq'], ['q'], { token: 'wq' }), B(s.say_a, ['a', 'qa'], ['a', 'qa'], { token: 'qa' }),
    B(s.say_b, ['b', 'qb'], ['b', 'qb'], { token: 'qb' }), B(s.say_why, [], ['a', 'b'])]) });

/* ---------------------------------------------- numbers ---------------------------------------------- */
R({ id: 'nudge-update', family: 'numbers', moves: ['numbers', 'mechanism'],
  use: 'An estimate moves part of the way towards a new value: new = old + step × (target − old) (incremental mean, Q-learning, learning rate, k-means centre update).',
  slots: { thing: text(20, 'what is estimated, e.g. "value of arm A"'), old: num('the old estimate'), target: num('the new information, e.g. the reward just seen'),
    rate: num('the step size between 0 and 1 (1 over N for a running mean, alpha for Q-learning)'), rate_name: text(10, 'name of the step size as text, e.g. "α" or "1/N"'),
    formula: tex('the update rule in LaTeX, e.g. Q \\leftarrow Q + \\alpha (r - Q)'),
    say_old: say('the current estimate and its value'), say_target: say('the new information arrives'), say_gap: say('the gap between them: use {gap}'),
    say_new: say('move only part of the way: use {step} and {new}'), say_rule: say('read the rule in words') },
  order: ['say_old', 'say_target', 'say_gap', 'say_new', 'say_rule'],
  check: (s) => (N(s.rate) > 0 && N(s.rate) <= 1 ? [] : ['rate must be between 0 and 1']),
  calc: (s) => { const gap = N(s.target) - N(s.old), step = N(s.rate) * gap; return { gap, step, new: N(s.old) + step }; },
  build: (s, v) => canvas([E('th', 'text', [0, 0], 8, 1, { label: s.thing, tone: 'ink' }),
    E('old', 'number', [0, 1], 2, 2, { label: s.old, sub: 'old estimate', tone: 'slate' }), E('new', 'number', [3, 1], 2, 2, { label: f(v.new), sub: 'new estimate', tone: 'green' }),
    E('tg', 'number', [6, 1], 2, 2, { label: s.target, sub: 'new information', tone: 'gold' }), E('rule', 'formula', [1, 3], 6, 2, { tex: s.formula })],
  [AR('pull', 'tg', 'new', `gap ${f(N(s.target))} − ${f(N(s.old))} = ${f(v.gap)}`, { dashed: true }), AR('mv', 'old', 'new', `step ${s.rate_name} × gap = ${f(v.step)}`)],
  [B(s.say_old, ['th', 'old'], ['old']), B(s.say_target, ['tg'], ['tg']), B(s.say_gap, ['pull'], ['pull'], { token: 'pull' }), B(s.say_new, ['mv', 'new'], ['new', 'mv'], { token: 'mv' }), B(s.say_rule, ['rule'], ['rule'])]) });

R({ id: 'running-mean', family: 'numbers', moves: ['numbers', 'example'],
  use: 'Values arrive one at a time and the average is updated after each one (sample-average action values, a running mean of rewards, the mean of a cluster).',
  slots: { pic: pic('picture of where the values come from', 'slot-machine'), source: text(18, 'where they come from'), unit: text(8, 'what each value is, e.g. "reward"'),
    values: list({ v: num('the value') }, 3, 5, 'the values in the order they arrive'),
    say_intro: say('where the values come from and what we want to know'), say_each: say('what happens when a value arrives (said once, for the first value): use {first}'),
    say_more: say('as more values arrive the average settles: use {final} and {n}'), say_why: say('why keeping an average is useful here') },
  order: ['say_intro', 'say_each', 'say_more', 'say_why'],
  calc: (s) => { const xs = s.values.map((x) => N(x.v)); const means = xs.map((_, i) => xs.slice(0, i + 1).reduce((a, b) => a + b, 0) / (i + 1)); return { first: xs[0], final: means[means.length - 1], n: xs.length, means }; },
  build: (s, v) => {
    const xs = s.values.map((x) => N(x.v)), n = xs.length, c0 = n <= 3 ? 3 : 2;
    const els = [ART('src', s.pic, [0, 0], 2, 2, s.source), E('vz', 'zone', [c0, 0], Math.min(8 - c0, n + 1), 2, { label: s.unit + 's so far' })];
    xs.forEach((x, i) => els.push(E('v' + i, 'number', [c0 + i, 0], 1, 2, { label: f(x), sub: '#' + (i + 1), tone: 'gold' })));
    const steps = [null, f(v.means[0]), f(v.means[n - 1]), null];
    els.push(E('mean', 'number', [2, 3], 2, 2, { label: f(v.means[0]), sub: 'average so far', tone: 'green', steps }),
      E('sum', 'text', [4, 3], 4, 2, { label: `(${xs.map((x) => f(x)).join(' + ')}) ÷ ${n} = ${f(v.means[n - 1])}`, tone: 'mute' }));
    const beats = [B(s.say_intro, ['src', 'vz'], ['src']), B(s.say_each, ['v0', 'mean', 'in'], ['v0', 'mean'], { token: 'in' }),
      B(s.say_more, xs.slice(1).map((_, i) => 'v' + (i + 1)).concat(['sum']), ['mean', 'sum'], { token: 'in' }), B(s.say_why, [], ['mean'])];
    return canvas(els, [AR('in', 'vz', 'mean', 'average')], beats);
  } });

R({ id: 'discounted-return', family: 'numbers', moves: ['numbers', 'example'],
  use: 'Rewards over future time steps added up with a discount factor gamma, so later rewards count less (the return G).',
  slots: { rewards: list({ label: text(8, 'time step label, e.g. "t+1"'), r: num('the reward') }, 3, 5, 'the rewards in time order'), gamma: num('the discount factor, between 0 and 1'),
    say_intro: say('what the rewards are'), say_discount: say('what gamma does to later rewards'), say_total: say('the discounted total: use {G}') },
  order: ['say_intro', 'say_discount', 'say_total'],
  check: (s) => (N(s.gamma) >= 0 && N(s.gamma) <= 1 ? [] : ['gamma must be between 0 and 1']),
  calc: (s) => ({ G: s.rewards.reduce((a, x, k) => a + N(x.r) * N(s.gamma) ** k, 0) }),
  build: (s) => {
    const steps = s.rewards.map((x, i) => ({ id: 'r' + i, label: x.label, value: x.r }));
    return { kind: 'timeline', steps, gamma: s.gamma, total: true, totalLabel: 'return G', beats: [B(s.say_intro, steps.map((x) => x.id), steps.map((x) => x.id).slice(0, 1)), B(s.say_discount, [], steps.map((x) => x.id).slice(1)), B(s.say_total, ['total'], ['total'])] };
  } });

R({ id: 'worked-calc', family: 'numbers', moves: ['numbers', 'example'],
  use: 'A worked calculation in 2 to 4 lines, each with the numbers put in; code checks every result (a probability, a distance, a prediction, a mean).',
  slots: { lines: list({ left: text(18, 'what this line works out, e.g. "P(spam)"'), expr: text(40, 'the arithmetic with numbers, using + − × ÷ ( ) ^ and sqrt( ), exp( ), ln( ), e.g. "30 ÷ 100"'), say: say('say this line in words, with its result: use {r1}, {r2}… for the results of lines 1, 2…') }, 2, 4, 'lines in order'),
    say_end: say('what the result means') },
  order: ['lines[].say', 'say_end'],
  check: (s) => s.lines.map((l, i) => (Number.isFinite(D.evalExpr(l.expr)) ? null : `line ${i + 1}: "${l.expr}" is not arithmetic code can compute (use numbers and + − × ÷ ( ) ^ sqrt( ) exp( ) ln( ))`)).filter(Boolean),
  calc: (s) => { const o = {}; s.lines.forEach((l, i) => { o['r' + (i + 1)] = D.evalExpr(l.expr); }); return o; },
  build: (s, v) => {
    const lines = s.lines.map((l, i) => ({ id: 'l' + i, left: l.left, expr: l.expr, result: f(v['r' + (i + 1)], 4) }));
    return { kind: 'calc', lines, beats: s.lines.map((l, i) => B(l.say, ['l' + i], ['l' + i])).concat([B(s.say_end, [], ['l' + (s.lines.length - 1)])]) };
  } });

R({ id: 'weighted-sum', family: 'numbers', moves: ['numbers', 'mechanism'],
  use: 'A neuron or linear model: inputs times weights, plus a bias, then an activation (perceptron, logistic regression, one neuron).',
  slots: { inputs: list({ name: text(10, 'input name, e.g. "x1"'), x: num('input value'), w: num('its weight') }, 2, 3, 'inputs'), bias: num('the bias b'),
    act: pick(['step', 'sigmoid', 'relu', 'none'], 'the activation'), out: text(14, 'what the output means, e.g. "spam?"'),
    say_inputs: say('the inputs and their weights'), say_sum: say('multiply and add, plus the bias: use {z}'), say_act: say('the activation turns z into the output: use {y}'), say_meaning: say('what the output means') },
  order: ['say_inputs', 'say_sum', 'say_act', 'say_meaning'],
  calc: (s) => { const z = s.inputs.reduce((a, i) => a + N(i.x) * N(i.w), 0) + N(s.bias); const y = s.act === 'step' ? (z >= 0 ? 1 : 0) : s.act === 'sigmoid' ? 1 / (1 + Math.exp(-z)) : s.act === 'relu' ? Math.max(0, z) : z; return { z, y }; },
  build: (s, v) => {
    const n = s.inputs.length, rows = n === 2 ? [0, 2] : [0, 1, 2];
    const els = s.inputs.map((x, i) => E('i' + i, 'box', [0, rows[i]], 2, n === 2 ? 2 : 1, { label: `${x.name} = ${x.x}`, sub: `weight ${x.w}`, tone: 'teal' }));
    els.push(E('sum', 'circle', [3, 1], 1, 1, { label: 'Σ', tone: 'accent' }), E('z', 'text', [2, 3], 4, 1, { label: `z = ${s.inputs.map((x, i) => `${i ? (N(x.w) < 0 ? '− ' : '+ ') : (N(x.w) < 0 ? '−' : '')}${f(Math.abs(N(x.w)))}×${x.x}`).join(' ')} ${N(s.bias) < 0 ? '−' : '+'} ${f(Math.abs(N(s.bias)))} = ${f(v.z)}`, tone: 'mute' }),
      E('act', 'box', [4, 1], 2, 1, { label: s.act === 'none' ? 'no activation' : s.act, icon: 'activity', tone: 'plum' }), E('y', 'number', [6, 0], 2, 3, { label: f(v.y), sub: s.out, tone: 'green' }));
    const arrows = s.inputs.map((x, i) => AR('w' + i, 'i' + i, 'sum', 'w = ' + x.w)).concat([AR('sa', 'sum', 'act'), AR('ay', 'act', 'y')]);
    return canvas(els, arrows, [B(s.say_inputs, s.inputs.map((_, i) => 'i' + i), s.inputs.map((_, i) => 'i' + i)), B(s.say_sum, ['sum', 'z', ...s.inputs.map((_, i) => 'w' + i)], ['z'], { token: 'w0' }),
      B(s.say_act, ['act', 'sa', 'ay', 'y'], ['act', 'y'], { token: 'ay' }), B(s.say_meaning, [], ['y'])]);
  } });

R({ id: 'bayes-update', family: 'numbers', moves: ['numbers', 'mechanism'],
  use: 'Bayes\' rule with two hypotheses: prior times likelihood, then normalise to get the posterior (spam or not, disease test, which class).',
  slots: { evidence: text(28, 'the evidence seen, e.g. "the word free"'), ev_pic: pic('picture of the evidence', 'envelope'),
    h: list({ pic: pic('picture of the hypothesis', 'red-question-mark'), name: text(14, 'hypothesis name'), prior: num('prior probability'), like: num('probability of the evidence if this is true') }, 2, 2, 'the two hypotheses'),
    say_prior: say('the priors before seeing the evidence'), say_evidence: say('the evidence and how likely it is under each'), say_multiply: say('multiply prior by likelihood: use {u1} and {u2}'),
    say_post: say('divide by the total so they add to one: use {p1} and {p2}'), say_meaning: say('what changed and why') },
  order: ['say_prior', 'say_evidence', 'say_multiply', 'say_post', 'say_meaning'],
  check: (s) => (s.h.every((x) => N(x.prior) >= 0 && N(x.prior) <= 1 && N(x.like) >= 0 && N(x.like) <= 1) ? [] : ['probabilities must be between 0 and 1']),
  calc: (s) => { const u1 = N(s.h[0].prior) * N(s.h[0].like), u2 = N(s.h[1].prior) * N(s.h[1].like), t = u1 + u2 || 1; return { u1, u2, total: u1 + u2, p1: u1 / t, p2: u2 / t }; },
  build: (s, v) => {
    const [a, b] = s.h;
    return canvas([ART('ha', a.pic, [0, 0], 2, 2, a.name), ART('hb', b.pic, [0, 3], 2, 2, b.name),
      E('pa', 'number', [2, 0], 2, 2, { label: a.prior, sub: 'belief', tone: 'slate', steps: [null, null, f(v.u1), f(v.p1, 3)] }),
      E('pb', 'number', [2, 3], 2, 2, { label: b.prior, sub: 'belief', tone: 'slate', steps: [null, null, f(v.u2), f(v.p2, 3)] }),
      ART('ev', s.ev_pic, [4, 1], 1, 2, ''), E('evt', 'text', [5, 1], 3, 1, { label: 'evidence: ' + s.evidence, tone: 'gold' }),
      E('la', 'text', [4, 0], 4, 1, { label: `likelihood ${a.like}`, tone: 'mute' }), E('lb', 'text', [4, 3], 4, 1, { label: `likelihood ${b.like}`, tone: 'mute' }),
      E('norm', 'text', [5, 2], 3, 1, { label: `÷ ${f(v.total, 4)} so they add to 1`, tone: 'accent' }), E('post', 'text', [4, 4], 4, 1, { label: 'now: posterior', tone: 'green' })], [],
    [B(s.say_prior, ['ha', 'hb', 'pa', 'pb'], ['pa', 'pb']), B(s.say_evidence, ['ev', 'evt', 'la', 'lb'], ['evt', 'la', 'lb']), B(s.say_multiply, [], ['pa', 'pb']), B(s.say_post, ['norm', 'post'], ['norm', 'pa', 'pb']), B(s.say_meaning, [], ['post'])]);
  } });

R({ id: 'count-to-prob', family: 'numbers', moves: ['numbers', 'example'],
  use: 'Turn counts into probabilities by dividing by the total (class priors, word frequencies for Naive Bayes, how often a reward happened).',
  slots: { what: text(26, 'what is counted, e.g. "emails in the training set"'), pic: pic('picture of what is counted', 'envelope'),
    items: list({ name: text(14, 'category'), count: num('its count') }, 2, 4, 'the categories and their counts'),
    say_counts: say('what was counted and the counts'), say_total: say('add them up: use {total}'), say_divide: say('divide each count by the total: use {p1} for the first'), say_check: say('the probabilities add up to one, and what they mean') },
  order: ['say_counts', 'say_total', 'say_divide', 'say_check'],
  calc: (s) => { const t = s.items.reduce((a, x) => a + N(x.count), 0) || 1; const o = { total: t }; s.items.forEach((x, i) => { o['p' + (i + 1)] = N(x.count) / t; }); return o; },
  build: (s, v) => {
    const rows = s.items.map((x, i) => ({ id: 'r' + i, cells: [x.name, f(N(x.count)), `${f(N(x.count))} ÷ ${f(v.total)}`, f(v['p' + (i + 1)], 3)] }));
    return { kind: 'table', columns: [s.what.slice(0, 26), 'count', 'divide', 'probability'], rows,
      beats: [B(s.say_counts, rows.map((r) => r.id), rows.map((r) => r.id + '.2')), B(s.say_total, [], rows.map((r) => r.id + '.2')), B(s.say_divide, [], rows.map((r) => r.id + '.3')), B(s.say_check, [], rows.map((r) => r.id + '.4'))] };
  } });

R({ id: 'bandit-arms', family: 'numbers', moves: ['example', 'mechanism'],
  use: 'Several options (slot machines, adverts, treatments) with estimated values: the greedy choice takes the best estimate, exploration tries another.',
  slots: { pic: pic('picture of one option', 'slot-machine'), arms: list({ name: text(10, 'option name'), q: num('its current estimated value') }, 2, 4, 'the options'),
    explore: num('index (1, 2, …) of the option tried when exploring'), say_arms: say('the options and their estimates'), say_greedy: say('the greedy choice takes the highest estimate: use {best}'),
    say_explore: say('exploring tries another option instead'), say_why: say('why trying others matters') },
  order: ['say_arms', 'say_greedy', 'say_explore', 'say_why'],
  check: (s) => (Number.isInteger(N(s.explore)) && N(s.explore) >= 1 && N(s.explore) <= s.arms.length ? [] : ['explore must be the number of one of the options (1, 2, …)']),
  calc: (s) => { let bi = 0; s.arms.forEach((a, i) => { if (N(a.q) > N(s.arms[bi].q)) bi = i; }); return { best: N(s.arms[bi].q), bi }; },
  build: (s, v) => {
    const n = s.arms.length, cols = n === 2 ? [1, 5] : n === 3 ? [0, 3, 6] : [0, 2, 4, 6], els = [], e = N(s.explore) - 1;
    s.arms.forEach((a, i) => { els.push(ART('m' + i, s.pic, [cols[i], 0], 2, 2, a.name), E('q' + i, 'number', [cols[i], 2], 2, 1, { label: a.q, sub: 'estimate', tone: 'gold' })); });
    els.push(E('g', 'box', [cols[v.bi], 3], 2, 1, { label: 'greedy pick', icon: 'trophy', tone: 'green' }));
    if (e !== v.bi) els.push(E('x', 'box', [cols[e], 3], 2, 1, { label: 'explore', icon: 'dice', tone: 'plum' }));
    return canvas(els, [], [B(s.say_arms, s.arms.flatMap((_, i) => ['m' + i, 'q' + i]), s.arms.map((_, i) => 'q' + i)), B(s.say_greedy, ['g'], ['m' + v.bi, 'q' + v.bi, 'g']),
      B(s.say_explore, e !== v.bi ? ['x'] : [], ['m' + e].concat(e !== v.bi ? ['x'] : [])), B(s.say_why, [], s.arms.map((_, i) => 'm' + i))]);
  } });

R({ id: 'confusion-matrix', family: 'numbers', moves: ['numbers', 'example'],
  use: 'Results of a classifier as a 2 × 2 confusion matrix, then accuracy (and precision or recall) computed from it.',
  slots: { pos: text(12, 'the positive class name'), neg: text(12, 'the negative class name'), tp: num('true positives'), fn: num('false negatives'), fp: num('false positives'), tn: num('true negatives'),
    say_layout: say('rows are the true class, columns the prediction'), say_right: say('the diagonal is what the classifier got right'), say_wrong: say('the off-diagonal cells are its mistakes'), say_acc: say('accuracy is right over total: use {acc}, and precision {prec}') },
  order: ['say_layout', 'say_right', 'say_wrong', 'say_acc'],
  calc: (s) => { const tp = N(s.tp), fn = N(s.fn), fp = N(s.fp), tn = N(s.tn), t = tp + fn + fp + tn || 1; return { acc: (tp + tn) / t, prec: tp / ((tp + fp) || 1), rec: tp / ((tp + fn) || 1), total: t }; },
  build: (s) => ({ kind: 'heatmap', rows: ['true ' + s.pos, 'true ' + s.neg], cols: ['predicted ' + s.pos, 'predicted ' + s.neg], values: [[s.tp, s.fn], [s.fp, s.tn]], rowTitle: 'true class', colTitle: 'prediction',
    beats: [B(s.say_layout, ['r1', 'r2', 'c1', 'c2'], []), B(s.say_right, [], ['1-1', '2-2']), B(s.say_wrong, [], ['1-2', '2-1']), B(s.say_acc, [], ['1-1', '2-2'])] }) });

/* ---------------------------------------------- graphs ---------------------------------------------- */
const CURVES = Object.assign(Object.create(null), {
  sigmoid: { fn: '1/(1+exp(-x))', x: [-6, 6], y: 'probability' }, bowl: { fn: 'x^2', x: [-3, 3], y: 'loss' }, gaussian: { fn: 'exp(-x^2/2)', x: [-3.5, 3.5], y: 'how common' },
  decay: { fn: 'exp(-0.5*x)', x: [0, 8], y: 'value' }, growth: { fn: '1-exp(-0.5*x)', x: [0, 8], y: 'value' }, line: { fn: '0.5*x+1', x: [0, 8], y: 'y' },
  relu: { fn: 'relu(x)', x: [-4, 4], y: 'output' }, tanh: { fn: 'tanh(x)', x: [-4, 4], y: 'output' }, log: { fn: 'log(x)', x: [0.2, 8], y: 'value' },
  'u-shape': { fn: '(x-4)^2/4+1', x: [0, 8], y: 'error' } });
R({ id: 'curve-walk', family: 'graphs', moves: ['picture', 'mechanism'],
  use: 'A curve whose shape is the point (sigmoid, loss bowl, decaying exploration, error that falls then rises); a marker walks along it as the voice explains.',
  slots: { curve: pick(Object.keys(CURVES), 'the shape'), xlabel: text(22, 'x axis label'), ylabel: text(22, 'y axis label'), name: text(18, 'name of the curve'),
    stops: list({ at: pick(['left', 'middle-left', 'middle', 'middle-right', 'right'], 'where the marker is'), say: say('what the curve shows at this point') }, 2, 4, 'marker positions in order'),
    say_intro: say('what is plotted against what') },
  order: ['say_intro', 'stops[].say'],
  build: (s) => {
    const c = CURVES[s.curve] || CURVES.sigmoid, [x0, x1] = c.x, pos = { left: 0.08, 'middle-left': 0.3, middle: 0.5, 'middle-right': 0.7, right: 0.92 };
    const at = (p) => f(x0 + (x1 - x0) * (pos[p] ?? 0.5), 2);
    return { kind: 'plot', ticks: false, x: { min: String(x0), max: String(x1), label: s.xlabel }, y: { label: s.ylabel }, curves: [{ id: 'c', fn: c.fn, label: s.name }], marker: { curve: 'c', x: at(s.stops[0].at), label: '' },
      beats: [B(s.say_intro, ['c'], ['c'], { at: at(s.stops[0].at) })].concat(s.stops.map((st, i) => B(st.say, i ? [] : ['marker'], ['marker'], { at: at(st.at) }))) };
  } });

R({ id: 'gradient-descent', family: 'graphs', moves: ['mechanism', 'numbers'],
  use: 'Gradient descent on a loss curve: start somewhere, step against the slope with a learning rate, the loss falls step by step.',
  slots: { start: num('starting value of the parameter, between -3 and 3'), lr: num('learning rate, e.g. 0.3'), param: text(12, 'parameter name, e.g. "w"'),
    say_curve: say('the loss curve and where we start'), say_slope: say('the slope says which way is downhill'), say_steps: say('each step moves against the slope by learning rate times slope: use {x1} and {x2}'), say_end: say('it settles at the bottom, and what a too large learning rate would do') },
  order: ['say_curve', 'say_slope', 'say_steps', 'say_end'],
  check: (s) => (Math.abs(N(s.start)) <= 3 && N(s.lr) > 0 && N(s.lr) < 1 ? [] : ['start must be between -3 and 3 and the learning rate between 0 and 1']),
  calc: (s) => { let x = N(s.start); const xs = [x]; for (let k = 0; k < 4; k++) { x = x - N(s.lr) * 2 * x; xs.push(x); } return { x0: xs[0], x1: xs[1], x2: xs[2], x3: xs[3], xs }; },
  build: (s, v) => ({ kind: 'plot', x: { min: '-3.2', max: '3.2', label: s.param }, y: { label: 'loss' }, curves: [{ id: 'c', fn: 'x^2', label: 'loss' }], marker: { curve: 'c', x: f(v.xs[0], 3), label: '' },
    beats: [B(s.say_curve, ['c', 'marker'], ['marker'], { at: f(v.xs[0], 3) }), B(s.say_slope, [], ['marker'], { at: f(v.xs[0], 3) }), B(s.say_steps, [], ['marker'], { at: f(v.xs[2], 3) }), B(s.say_end, [], ['c'], { at: f(v.xs[4], 3) })] }) });

R({ id: 'bell-curve', family: 'graphs', moves: ['picture', 'numbers'],
  use: 'A normal (Gaussian) distribution: the mean in the middle, the spread set by the standard deviation, most values within one standard deviation.',
  slots: { what: text(22, 'what is measured, e.g. "height in cm"'), mean: num('the mean'), sd: num('the standard deviation (positive)'),
    say_shape: say('the bell shape and what it describes'), say_mean: say('the mean in the middle: use {mean}'), say_spread: say('one standard deviation either side: from {lo} to {hi}'), say_use: say('how this is used in the section') },
  order: ['say_shape', 'say_mean', 'say_spread', 'say_use'],
  check: (s) => (N(s.sd) > 0 ? [] : ['the standard deviation must be positive']),
  calc: (s) => ({ mean: N(s.mean), lo: N(s.mean) - N(s.sd), hi: N(s.mean) + N(s.sd) }),
  build: (s, v) => { const m = N(s.mean), sd = N(s.sd); return { kind: 'plot', x: { min: f(m - 3.5 * sd), max: f(m + 3.5 * sd), label: s.what }, y: { label: 'how common' },
    curves: [{ id: 'c', fn: `exp(-((x-${m})^2)/(2*${sd}^2))`, label: '' }], lines: [{ id: 'mu', x: f(m), label: 'mean' }], shade: { curve: 'c', from: f(v.lo), to: f(v.hi), label: '±1 sd' },
    beats: [B(s.say_shape, ['c'], ['c']), B(s.say_mean, ['mu'], ['mu']), B(s.say_spread, ['shade'], ['shade']), B(s.say_use, [], ['c'])] }; } });

/* generated example data (illustrative, never narrated as page facts) */
function rng(seed) { let x = seed >>> 0 || 1; return () => { x ^= x << 13; x >>>= 0; x ^= x >> 17; x ^= x << 5; x >>>= 0; return x / 4294967296; }; }
const gauss = (r) => Math.sqrt(-2 * Math.log(r() + 1e-9)) * Math.cos(2 * Math.PI * r());
function blobs(k, per, seed) {
  const r = rng(seed), C = [[2, 2.2], [7.5, 7], [7, 2], [2.5, 7.5]].slice(0, k), pts = [];
  C.forEach((c, g) => { for (let i = 0; i < per; i++) pts.push({ x: f(c[0] + gauss(r) * 0.9, 2), y: f(c[1] + gauss(r) * 0.9, 2), g }); });
  return pts;
}
R({ id: 'kmeans-run', family: 'graphs', moves: ['example', 'mechanism'],
  use: 'k-means on example points: start centres, assign each point to the nearest centre, move centres to the mean, repeat until stable (illustrative points drawn by code).',
  slots: { k: pick(['2', '3'], 'number of clusters'), xlabel: text(16, 'x axis label'), ylabel: text(14, 'y axis label'),
    say_points: say('the points and the starting centres'), say_assign: say('each point joins its nearest centre'), say_update: say('each centre moves to the mean of its points'), say_repeat: say('repeat until nothing changes, and what the clusters mean') },
  order: ['say_points', 'say_assign', 'say_update', 'say_repeat'],
  build: (s) => { const k = Number(s.k) || 2, pts = blobs(k, 10, 11 + k); const init = [[1, 8.5], [9, 1], [5, 9]].slice(0, k).map((p) => p.map(String));
    return { kind: 'scatter', points: pts.map((p) => ({ x: p.x, y: p.y })), kmeans: { init }, xLabel: s.xlabel, yLabel: s.ylabel,
      beats: [B(s.say_points, ['centroids'], [], { iter: 0 }), B(s.say_assign, [], [], { iter: 1 }), B(s.say_update, [], ['centroids'], { iter: 2 }), B(s.say_repeat, [], [], { iter: 4 })] }; } });

R({ id: 'line-fit', family: 'graphs', moves: ['example', 'mechanism'],
  use: 'Linear regression: example points and the straight line that fits them best (least squares computed by code), then a prediction from the line.',
  slots: { xlabel: text(16, 'x axis label, e.g. "house size"'), ylabel: text(14, 'y axis label, e.g. "price"'), trend: pick(['rising', 'falling'], 'the trend'),
    say_points: say('the data points and what they show'), say_line: say('the best straight line through them: slope {m}, intercept {c}'), say_predict: say('use the line to predict y for a new x'), say_error: say('the line misses some points: what the error measures') },
  order: ['say_points', 'say_line', 'say_predict', 'say_error'],
  calc: (s) => { const pts = linePts(s.trend); const n = pts.length, mx = pts.reduce((a, p) => a + p[0], 0) / n, my = pts.reduce((a, p) => a + p[1], 0) / n;
    const m = pts.reduce((a, p) => a + (p[0] - mx) * (p[1] - my), 0) / pts.reduce((a, p) => a + (p[0] - mx) ** 2, 0); return { m: Math.round(m * 100) / 100, c: Math.round((my - m * mx) * 100) / 100, pts }; },
  build: (s, v) => ({ kind: 'scatter', points: v.pts.map((p) => ({ x: String(p[0]), y: String(p[1]) })), line: { m: String(v.m), c: String(v.c) }, xLabel: s.xlabel, yLabel: s.ylabel,
    beats: [B(s.say_points, [], []), B(s.say_line, ['line'], ['line']), B(s.say_predict, [], ['line']), B(s.say_error, [], [])] }) });
function linePts(trend) { const r = rng(5), out = []; for (let i = 0; i < 9; i++) { const x = 1 + i; const y = trend === 'falling' ? 9 - 0.8 * x + gauss(r) * 0.6 : 1 + 0.8 * x + gauss(r) * 0.6; out.push([x, Math.round(y * 10) / 10]); } return out; }

R({ id: 'pca-3d', family: 'graphs', moves: ['picture', 'mechanism'],
  use: 'PCA in 3-D: a cloud of points, the first principal component along the direction of most spread, the second at right angles (illustrative cloud, axes computed by code).',
  slots: { x: text(10, 'x axis name'), y: text(10, 'y axis name'), z: text(10, 'z axis name'),
    say_cloud: say('the cloud of points and how it is spread'), say_pc1: say('the first component points along the most spread'), say_pc2: say('the second is at right angles and catches the next most'), say_use: say('keep the top components to describe the data with fewer numbers') },
  order: ['say_cloud', 'say_pc1', 'say_pc2', 'say_use'],
  build: (s) => { const { pts, pcs } = pcaCloud(); return { kind: 'space3d', axes: { x: s.x, y: s.y, z: s.z }, points: pts.map((p) => ({ x: f(p[0], 2), y: f(p[1], 2), z: f(p[2], 2), g: '0' })),
    vectors: [{ id: 'pc1', to: pcs[0].map((x) => f(x * 2.2, 2)), label: 'PC1' }, { id: 'pc2', to: pcs[1].map((x) => f(x * 1.2, 2)), label: 'PC2' }],
    beats: [B(s.say_cloud, ['points'], ['points'], { view: 'turn' }), B(s.say_pc1, ['pc1'], ['pc1'], { view: 'front' }), B(s.say_pc2, ['pc2'], ['pc2'], { view: 'side' }), B(s.say_use, [], ['pc1'], { view: 'turn' })] }; } });
function pcaCloud() {
  const r = rng(9), pts = [];
  for (let i = 0; i < 60; i++) { const a = gauss(r) * 1.3, b = gauss(r) * 0.5, c = gauss(r) * 0.15; pts.push([a * 0.8 + b * 0.3, a * 0.5 - b * 0.7, a * 0.3 + b * 0.4 + c]); }
  const m = [0, 1, 2].map((j) => pts.reduce((a, p) => a + p[j], 0) / pts.length), X = pts.map((p) => p.map((x, j) => x - m[j]));
  const C = [0, 1, 2].map((i) => [0, 1, 2].map((j) => X.reduce((a, p) => a + p[i] * p[j], 0) / X.length));
  const power = (M, skip) => { let v = [1, 0.5, 0.2]; for (let t = 0; t < 80; t++) { let w = M.map((row) => row.reduce((a, x, j) => a + x * v[j], 0)); if (skip) { const d = w.reduce((a, x, j) => a + x * skip[j], 0); w = w.map((x, j) => x - d * skip[j]); } const nn = Math.hypot(...w) || 1; v = w.map((x) => x / nn); } return v; };
  const p1 = power(C), p2 = power(C, p1);
  return { pts: X, pcs: [p1, p2] };
}

R({ id: 'descent-3d', family: 'graphs', moves: ['picture', 'mechanism'],
  use: 'A loss surface in 3-D (a bowl) with the path gradient descent takes down to the lowest point.',
  slots: { w1: text(10, 'first parameter name'), w2: text(10, 'second parameter name'),
    say_surface: say('the surface: height is the loss for each pair of parameter values'), say_start: say('we start high up the bowl'), say_path: say('each step goes downhill, against the gradient'), say_bottom: say('the bottom is the best parameters') },
  order: ['say_surface', 'say_start', 'say_path', 'say_bottom'],
  build: (s) => { const path_ = []; let x = 1.8, y = -1.6; for (let k = 0; k < 7; k++) { path_.push({ x: f(x, 2), y: f(y, 2), z: f((x * x + 2 * y * y) / 3 + 0.05, 2), g: '1' }); x -= 0.3 * 2 * x / 1.5; y -= 0.3 * 4 * y / 1.5; }
    return { kind: 'space3d', axes: { x: s.w1, y: s.w2, z: 'loss' }, surface: { fn: '(x^2+2*y^2)/3', range: ['-2', '2'], label: 'loss' }, points: path_,
      vectors: [{ id: 'down', from: [path_[0].x, path_[0].y, path_[0].z], to: [path_[1].x, path_[1].y, path_[1].z], label: 'step' }],
      beats: [B(s.say_surface, ['surface'], ['surface'], { view: 'turn' }), B(s.say_start, ['points'], ['points'], { view: 'front' }), B(s.say_path, ['down'], ['down'], { view: 'side' }), B(s.say_bottom, [], ['points'], { view: 'turn' })] }; } });

/* --------------------------------------------- structure --------------------------------------------- */
R({ id: 'compare-two', family: 'structure', moves: ['compare'],
  use: 'Two things side by side with a picture each, compared on two or three aspects (supervised vs unsupervised, explore vs exploit, k-means vs GMM).',
  slots: { a_pic: pic('picture of A', 'red-apple'), a: text(16, 'thing A'), b_pic: pic('picture of B', 'pear'), b: text(16, 'thing B'),
    rows: list({ aspect: text(14, 'the aspect, e.g. "needs labels"'), a: text(28, 'A on this aspect'), b: text(28, 'B on this aspect'), say: say('compare A and B on this aspect') }, 2, 3, 'aspects'),
    say_intro: say('what the two things are'), say_end: say('when to use which') },
  order: ['say_intro', 'rows[].say', 'say_end'],
  build: (s) => {
    const els = [ART('a', s.a_pic, [2, 0], 3, 1, s.a), ART('b', s.b_pic, [5, 0], 3, 1, s.b)], beats = [B(s.say_intro, ['a', 'b'], ['a', 'b'])];
    const rows = s.rows.length === 2 ? [[1, 2], [3, 2]] : [[1, 1], [2, 1], [3, 1]];
    s.rows.forEach((r, i) => { const [y, h] = rows[i]; els.push(E('k' + i, 'text', [0, y], 2, h, { label: r.aspect, tone: 'mute' }), E('x' + i, 'box', [2, y], 3, h, { label: r.a, tone: 'teal' }), E('y' + i, 'box', [5, y], 3, h, { label: r.b, tone: 'gold' })); beats.push(B(r.say, ['k' + i, 'x' + i, 'y' + i], ['x' + i, 'y' + i])); });
    beats.push(B(s.say_end, [], ['a', 'b']));
    return canvas(els, [], beats);
  } });

R({ id: 'table-read', family: 'structure', moves: ['example', 'numbers'],
  use: 'A small table of the section\'s data read row by row (a dataset, a Q-table, counts, before/after values).',
  slots: { columns: list({ name: text(16, 'column heading') }, 2, 4, 'the column headings'), rows: list({ cells: list({ v: text(18, 'cell') }, 2, 4, 'cells, one per column'), say: say('read this row and what it shows') }, 2, 5, 'the rows'),
    say_intro: say('what the table holds'), say_end: say('the pattern in the table') },
  order: ['say_intro', 'rows[].say', 'say_end'],
  check: (s) => (s.rows.every((r) => r.cells.length === s.columns.length) ? [] : ['every row needs one cell per column']),
  build: (s) => { const rows = s.rows.map((r, i) => ({ id: 'r' + i, cells: r.cells.map((c) => c.v) }));
    return { kind: 'table', columns: s.columns.map((c) => c.name), rows, beats: [B(s.say_intro, [], [])].concat(s.rows.map((r, i) => B(r.say, ['r' + i], ['r' + i]))).concat([B(s.say_end, [], [])]) }; } });

R({ id: 'q-table', family: 'structure', moves: ['example', 'numbers'],
  use: 'A table of values for each state and action (a Q-table), coloured by size; the best action in each state is picked out (the greedy policy).',
  slots: { states: list({ name: text(10, 'state name') }, 2, 4, 'states (rows)'), actions: list({ name: text(10, 'action name') }, 2, 3, 'actions (columns)'),
    values: list({ row: list({ v: num('value') }, 2, 3, 'one value per action') }, 2, 4, 'one row per state'),
    say_layout: say('rows are states, columns are actions, each cell is the value of that action there'), say_best: say('in each state the greedy policy takes the largest value'), say_use: say('how the table is learned or used') },
  order: ['say_layout', 'say_best', 'say_use'],
  check: (s) => (s.values.length === s.states.length && s.values.every((r) => r.row.length === s.actions.length) ? [] : ['values must have one row per state and one value per action']),
  build: (s) => { const best = s.values.map((r, i) => { let j = 0; r.row.forEach((x, k) => { if (N(x.v) > N(r.row[j].v)) j = k; }); return `${i + 1}-${j + 1}`; });
    return { kind: 'heatmap', rows: s.states.map((x) => x.name), cols: s.actions.map((x) => x.name), values: s.values.map((r) => r.row.map((x) => x.v)), rowTitle: 'state', colTitle: 'action',
      beats: [B(s.say_layout, s.states.map((_, i) => 'r' + (i + 1)), []), B(s.say_best, [], best), B(s.say_use, [], best)] }; } });

R({ id: 'hierarchy', family: 'structure', moves: ['picture', 'compare'],
  use: 'A family tree of ideas: one topic splitting into kinds, and kinds into examples (types of machine learning, RL methods, kinds of clustering).',
  slots: { root: text(20, 'the topic at the top'), kinds: list({ name: text(18, 'a kind'), examples: list({ name: text(16, 'an example of this kind') }, 0, 2, 'examples'), say: say('this kind and its examples') }, 2, 3, 'the kinds'),
    say_root: say('the topic that splits'), say_end: say('how to tell the kinds apart') },
  order: ['say_root', 'kinds[].say', 'say_end'],
  build: (s) => { const nodes = [{ id: 'root', label: s.root, parent: '' }], beats = [B(s.say_root, ['root'], ['root'])];
    s.kinds.forEach((k, i) => { nodes.push({ id: 'k' + i, label: k.name, parent: 'root' }); const ex = k.examples.map((e, j) => { nodes.push({ id: `e${i}${j}`, label: e.name, parent: 'k' + i }); return `e${i}${j}`; }); beats.push(B(k.say, ['k' + i, ...ex], ['k' + i])); });
    beats.push(B(s.say_end, [], ['root']));
    return { kind: 'tree', nodes, beats }; } });

R({ id: 'equation-parts', family: 'structure', moves: ['notation'],
  use: 'An equation term by term, each term with what it means underneath, revealed one term at a time (only after the idea has been explained in words).',
  slots: { terms: list({ sym: text(8, 'the term as written, e.g. "P(A|B)" or "="'), meaning: text(18, 'what it means in words (empty for = + ×)'), say: say('say the term and what it means; the terms\' lines together make one sentence', { opt: true, part: true }) }, 3, 5, 'terms left to right; operators like = + × are their own terms with an empty say'),
    say_end: say('read the whole equation as a sentence') },
  order: ['terms[].say', 'say_end'],
  check: (s) => (s.terms.filter((t) => t.say).length >= 2 ? [] : ['at least two terms need a spoken line']),
  build: (s) => { const terms = s.terms.map((t, i) => ({ id: 't' + i, text: t.sym, label: t.meaning })), beats = []; let pend = [];
    s.terms.forEach((t, i) => { pend.push('t' + i); if (t.say) { beats.push(B(t.say, pend, ['t' + i])); pend = []; } });
    if (pend.length && beats.length) beats[beats.length - 1].show.push(...pend);
    beats.push(B(s.say_end, [], terms.map((t) => t.id)));
    return { kind: 'equation', terms, beats }; } });

R({ id: 'words-to-symbols', family: 'structure', moves: ['notation'],
  use: 'Translate plain words into the symbols the section uses, one pair at a time, then show the formula built from them.',
  slots: { pairs: list({ words: text(30, 'the idea in plain words'), sym: tex('its symbol in LaTeX, e.g. \\gamma or Q(s,a)', { max: 30 }), say: say('say the words and the symbol name') }, 2, 4, 'pairs'),
    formula: tex('the formula that uses these symbols, in LaTeX'), say_formula: say('read the formula in words') },
  order: ['pairs[].say', 'say_formula'],
  build: (s) => { const n = s.pairs.length, els = [], arrows = [], beats = []; const rows = n === 2 ? [0, 1] : n === 3 ? [0, 1, 2] : [0, 1, 2, 3];
    s.pairs.forEach((p, i) => { els.push(E('w' + i, 'box', [0, rows[i]], 4, 1, { label: p.words, tone: 'gold' }), E('s' + i, 'formula', [5, rows[i]], 2, 1, { tex: p.sym })); arrows.push(AR('a' + i, 'w' + i, 's' + i)); beats.push(B(p.say, ['w' + i, 's' + i, 'a' + i], ['s' + i], { token: 'a' + i })); });
    els.push(E('f', 'formula', [0, n === 4 ? 4 : 3], 8, n === 4 ? 1 : 2, { tex: s.formula })); beats.push(B(s.say_formula, ['f'], ['f']));
    return canvas(els, arrows, beats); } });

R({ id: 'formula-callouts', family: 'structure', moves: ['notation'],
  use: 'One formula on top, then two or three callouts underneath, each explaining one part in plain words.',
  slots: { formula: tex('the formula in LaTeX'), parts: list({ icon: pick(['target', 'reward', 'time', 'gauge', 'sum', 'divide', 'plus', 'minus', 'equal', 'percent', 'balance', 'up', 'down', 'idea', 'key', 'loop', 'data'], 'icon'), part: text(14, 'the part, e.g. "γ"'), means: text(40, 'what it means'), say: say('explain this part') }, 2, 3, 'callouts'),
    say_formula: say('introduce the formula and what it computes'), say_end: say('read the whole formula as a sentence') },
  order: ['say_formula', 'parts[].say', 'say_end'],
  build: (s) => { const n = s.parts.length, cols = n === 2 ? [1, 4] : [0, 3, 6].map((c) => (c === 6 ? 5 : c)), w = n === 2 ? 3 : (n === 3 ? 3 : 3);
    const at = n === 2 ? [[0, 2], [4, 2]] : [[0, 2], [3, 2], [6, 2]], ww = n === 2 ? 4 : [3, 3, 2];
    const els = [E('f', 'formula', [1, 0], 6, 2, { tex: s.formula })], beats = [B(s.say_formula, ['f'], ['f'])], arrows = [];
    s.parts.forEach((p, i) => { els.push(E('p' + i, 'box', at[i], Array.isArray(ww) ? ww[i] : ww, 3, { label: p.part, sub: p.means, icon: p.icon, tone: ['teal', 'gold', 'plum'][i] })); arrows.push(AR('a' + i, 'p' + i, 'f', '', { dashed: true })); beats.push(B(p.say, ['p' + i, 'a' + i], ['p' + i])); });
    void cols; void w;
    beats.push(B(s.say_end, [], ['f']));
    return canvas(els, arrows, beats); } });

R({ id: 'grid-path', family: 'structure', moves: ['example', 'picture'],
  use: 'A 3 × 3 grid world: start bottom left, goal top right, a pit beside the goal; the agent walks the safe path one cell per beat (a maze, a robot in a room).',
  slots: { goal: text(8, 'goal label, e.g. "+10"'), pit: text(8, 'pit label, e.g. "-10"'),
    say_world: say('the grid, the start, the goal and the danger'), say_up: say('the first step: up, away from the start'), say_top: say('up again, to the top row'),
    say_along: say('along the top, keeping away from the pit'), say_goal: say('it reaches the goal, and what it learns from the rewards') },
  order: ['say_world', 'say_up', 'say_top', 'say_along', 'say_goal'],
  build: (s) => ({ kind: 'grid', rows: 3, cols: 3, cells: [{ r: 0, c: 2, type: 'goal', label: s.goal }, { r: 1, c: 2, type: 'pit', label: s.pit }, { r: 2, c: 0, type: 'start', label: 'S' }], agent: [2, 0],
    beats: [B(s.say_world, ['0-2', '1-2'], ['0-2', '1-2']), B(s.say_up, [], [], { agent: [1, 0] }), B(s.say_top, [], [], { agent: [0, 0] }), B(s.say_along, [], ['1-2'], { agent: [0, 1] }), B(s.say_goal, [], ['0-2'], { agent: [0, 2] })] }) });

R({ id: 'network-pass', family: 'structure', moves: ['mechanism', 'picture'],
  use: 'A neural network drawn as layers; a forward pass lights one layer per beat from input to output.',
  slots: { layers: list({ name: text(14, 'layer name'), n: pick(['1', '2', '3', '4', '5', '6', '7', '8'], 'number of nodes drawn'), say: say('what this layer does') }, 3, 4, 'layers from input to output') },
  order: ['layers[].say'],
  build: (s) => ({ kind: 'network', layers: s.layers.map((l, i) => ({ id: 'L' + i, label: l.name, n: Number(l.n) || 3 })),
    beats: s.layers.map((l, i) => B(l.say, i ? ['L' + i, `L${i}:in`] : ['L0'], [], { active: 'L' + i })) }) });

R({ id: 'spectrum', family: 'structure', moves: ['compare', 'mechanism'],
  use: 'A setting that can be turned from low to high, with what happens at each end and a sensible middle (gamma near 0 or 1, epsilon, learning rate, k, model complexity).',
  slots: { name: text(14, 'the setting, e.g. "gamma"'), low: text(8, 'the low end value, e.g. "0"'), high: text(8, 'the high end value, e.g. "1"'),
    low_pic: pic('picture for the low end', 'snail'), low_means: text(30, 'what happens at the low end'), high_pic: pic('picture for the high end', 'rocket'), high_means: text(30, 'what happens at the high end'),
    mid: text(30, 'a sensible middle, e.g. "0.9: plans ahead"'),
    say_intro: say('what the setting controls'), say_low: say('turned low: what happens'), say_high: say('turned high: what happens'), say_mid: say('a good middle and why') },
  order: ['say_intro', 'say_low', 'say_high', 'say_mid'],
  build: (s) => canvas([E('nm', 'text', [0, 0], 8, 1, { label: s.name, tone: 'accent' }), E('lo', 'text', [0, 2], 1, 1, { label: s.low, tone: 'mute' }), E('hi', 'text', [7, 2], 1, 1, { label: s.high, tone: 'mute' }),
    E('tr', 'zone', [1, 2], 6, 1, { label: '' }), E('knob', 'icon', [3, 2], 2, 1, { icon: 'sliders', tone: 'accent' }), ART('lp', s.low_pic, [0, 3], 2, 1, ''), E('lm', 'text', [2, 3], 2, 2, { label: s.low_means, tone: 'teal' }),
    ART('hp', s.high_pic, [6, 3], 2, 1, ''), E('hm', 'text', [4, 3], 2, 2, { label: s.high_means, tone: 'plum' }), E('md', 'text', [2, 1], 4, 1, { label: s.mid, tone: 'green' })], [],
  [B(s.say_intro, ['nm', 'lo', 'hi', 'tr', 'knob'], ['knob']), B(s.say_low, ['lp', 'lm'], ['lm'], { move: [{ id: 'knob', to: [1, 2] }] }), B(s.say_high, ['hp', 'hm'], ['hm'], { move: [{ id: 'knob', to: [5, 2] }] }),
    B(s.say_mid, ['md'], ['md'], { move: [{ id: 'knob', to: [4, 2] }] })]) });

R({ id: 'key-point', family: 'check', moves: ['summary', 'picture'],
  use: 'One important idea on its own: a picture, a short headline and two spoken sentences (use when nothing else fits).',
  slots: { pic: pic('picture for the idea', 'light-bulb'), headline: text(44, 'the idea in a few words'), detail: text(60, 'one supporting detail, short (may be empty)', { opt: true }),
    say_main: say('state the idea clearly'), say_detail: say('add the detail or an example') },
  order: ['say_main', 'say_detail'],
  build: (s) => canvas([ART('pic', s.pic, [0, 0], 3, 4, ''), E('hd', 'box', [3, 0], 5, 2, { label: s.headline, icon: 'idea', tone: 'accent' }), E('dt', 'text', [3, 2], 5, 2, { label: s.detail, tone: 'teal' })], [],
    [B(s.say_main, ['pic', 'hd'], ['hd']), B(s.say_detail, ['dt'], ['dt'])]) });

R({ id: 'check-question', family: 'check', moves: ['summary', 'question'],
  use: 'Ask the student a question to answer in their head, with two or three options; the answer is NOT given (retrieval practice).',
  slots: { question: text(70, 'the question, short'), options: list({ label: text(26, 'an option') }, 2, 3, 'options'),
    say_question: say('ask the question'), say_think: say('ask the student to pause and decide, without giving the answer') },
  order: ['say_question', 'say_think'],
  build: (s) => { const n = s.options.length, at = n === 2 ? [[1, 2], [5, 2]] : [[0, 2], [3, 2], [6, 2]], w = n === 2 ? 3 : 2;
    const els = [E('q', 'box', [1, 0], 6, 2, { label: s.question, icon: 'question', tone: 'accent' })];
    s.options.forEach((o, i) => els.push(E('o' + i, 'box', at[i], w, 2, { label: `${'ABC'[i]}. ${o.label}`, tone: 'slate' })));
    els.push(E('th', 'icon', [3, 4], 2, 1, { icon: 'hourglass', tone: 'mute' }));
    return canvas(els, [], [B(s.say_question, ['q', ...s.options.map((_, i) => 'o' + i)], ['q']), B(s.say_think, ['th'], s.options.map((_, i) => 'o' + i))]); } });

/* null prototype: RECIPE["__proto__"], RECIPE["constructor"], RECIPE["toString"] are simply unknown recipes */
export const RECIPE = Object.assign(Object.create(null), Object.fromEntries(RECIPES.map((r) => [r.id, r])));
export const RECIPE_IDS = RECIPES.map((r) => r.id);
export const FAMILIES = ['story', 'process', 'numbers', 'graphs', 'structure', 'check'];

/* ---------- JSON schema for a recipe's slots (llama.cpp turns it into a grammar) ---------- */
function slotSchema(sl) {
  switch (sl.t) {
    case 'text': return { type: 'string', maxLength: sl.max };
    case 'num': return { type: 'string', pattern: '^-?[0-9]{1,6}(\\.[0-9]{1,4})?$' };
    case 'pic': return { type: 'string', maxLength: 40 };
    case 'tex': return { type: 'string', maxLength: sl.max };
    case 'say': return { type: 'string', maxLength: 260 };
    case 'pick': return { enum: sl.values };
    case 'list': return { type: 'array', minItems: sl.min, maxItems: sl.max, items: objSchema(sl.item) };
    default: return {};
  }
}
function objSchema(slots) { const keys = Object.keys(slots); return { type: 'object', additionalProperties: false, required: keys, properties: Object.fromEntries(keys.map((k) => [k, slotSchema(slots[k])])) }; }
export function recipeSchema(id) { const r = RECIPE[id]; return r ? objSchema(r.slots) : null; }

/* ---------- the recipe card the model reads ---------- */
function slotLine(k, sl, ind = '') {
  const kind = { text: `text, at most ${sl.max} characters`, num: 'a number', pic: 'a picture name (an everyday noun, e.g. robot, coin, house)', tex: 'LaTeX maths', say: 'SPOKEN sentence(s)', pick: 'one of: ' + (sl.values || []).join(', '), list: `a list of ${sl.min}–${sl.max} items, each:` }[sl.t];
  const head = `${ind}- ${k} (${kind})${sl.opt ? ' [may be empty]' : ''}: ${sl.desc || ''}`;
  if (sl.t !== 'list') return head;
  return [head, ...Object.entries(sl.item).map(([k2, s2]) => slotLine(k2, s2, ind + '    '))].join('\n');
}
export function recipeCard(id) {
  const r = RECIPE[id];
  if (!r) return '';
  const ph = r.calc ? 'Placeholders in spoken lines ({like_this}) are replaced by numbers the code computes, so the arithmetic is always right.' : '';
  return [`Recipe "${r.id}": ${r.use}`, 'Fields:', ...Object.entries(r.slots).map(([k, s]) => slotLine(k, s)),
    `Spoken lines are read in this order, each while its part of the picture appears: ${r.order.join(' → ')}.`, ph].filter(Boolean).join('\n');
}
export function catalogue(ids = RECIPE_IDS) {
  return FAMILIES.map((fam) => { const rs = RECIPES.filter((r) => r.family === fam && ids.includes(r.id)); return rs.length ? `${fam.toUpperCase()}\n` + rs.map((r) => `- ${r.id} [${r.moves.join(', ')}]: ${r.use}`).join('\n') : ''; }).filter(Boolean).join('\n');
}

/* ---------- fill a recipe: slots → diagram spec ---------- */
const PH = /\{([A-Za-z][A-Za-z0-9]{0,8})\}/g;
function each(slots, val, fn, where = '') {
  for (const [k, sl] of Object.entries(slots)) {
    const v = val ? val[k] : undefined, w = where ? `${where}.${k}` : k;
    if (sl.t === 'list') { (Array.isArray(v) ? v : []).forEach((it, i) => each(sl.item, it, fn, `${w}[${i + 1}]`)); continue; }
    fn(sl, v, w, val, k);
  }
}
/* → {spec, issues, values, says: [{where, text}]} — issues are for the model (repair), never layout problems */
export function fillRecipe(id, raw, o = {}) {
  const r = RECIPE[id], issues = [];
  if (!r) return { spec: null, issues: [`unknown recipe "${id}"`] };
  if (!raw || typeof raw !== 'object') return { spec: null, issues: ['not a JSON object'] };
  const s = JSON.parse(JSON.stringify(raw));
  // structure and types (the grammar enforces most of this; checked again for the stub and hand-written examples)
  const shape = (slots, v, where) => {
    for (const [k, sl] of Object.entries(slots)) {
      const w = where ? `${where}.${k}` : k, x = v[k];
      if (sl.t === 'list') {
        if (!Array.isArray(x)) { issues.push(`${w} must be a list`); v[k] = []; continue; }
        if (x.length < sl.min || x.length > sl.max) issues.push(`${w} needs ${sl.min} to ${sl.max} items (has ${x.length})`);
        v[k] = x.slice(0, sl.max).map((it) => (it && typeof it === 'object' ? it : {}));
        v[k].forEach((it, i) => shape(sl.item, it, `${w}[${i + 1}]`));
        continue;
      }
      if (x === undefined || x === null) { if (!sl.opt && sl.t !== 'tex') issues.push(`${w} is missing`); v[k] = ''; continue; }
      v[k] = typeof x === 'number' ? String(x) : String(x);
      if (sl.t === 'text' && v[k].length > sl.max) { issues.push(`${w} is too long (${v[k].length} characters, at most ${sl.max})`); v[k] = v[k].slice(0, sl.max); }
      if (sl.t === 'text' && !sl.opt && !v[k].trim() && !/meaning|say/.test(k)) issues.push(`${w} is empty`);
      if (sl.t === 'num' && !/^-?\d{1,6}(\.\d{1,4})?$/.test(v[k].trim())) { issues.push(`${w} must be a plain number like 0.5 (got "${v[k].slice(0, 12)}")`); v[k] = '0'; }
      if (sl.t === 'pick' && !sl.values.includes(v[k])) { issues.push(`${w} must be one of ${sl.values.join(', ')}`); v[k] = sl.values[0]; }
      if (sl.t === 'pic') { const a = (o.findArt || findArt)(v[k], '3d'); v[k] = a.miss ? sl.def : a.name; }
      if (sl.t === 'say' && !sl.opt && !v[k].trim()) issues.push(`${w} is empty: write the spoken sentence`);
    }
  };
  shape(r.slots, s, '');
  if (r.check) issues.push(...r.check(s));
  const values = r.calc ? safe(() => r.calc(s), {}) : {};
  const names = Object.keys(values).filter((k) => typeof values[k] === 'number');
  // spoken lines: placeholders → numbers, then the speech checks
  const says = [];
  each(r.slots, s, (sl, v, where, obj, key) => {
    if (sl.t !== 'say' || !v || !String(v).trim()) return;
    let t = String(v).trim();
    t = t.replace(PH, (m, n) => { if (names.includes(n)) return spokenNum(values[n]); issues.push(`${where}: {${n}} is not a placeholder of this recipe${names.length ? ' (use ' + names.map((x) => '{' + x + '}').join(', ') + ')' : ''}`); return n; });
    issues.push(...speakIssues(t, where, { part: !!sl.part }));
    if (t.split(/\s+/).length > 45) issues.push(`${where} is too long (keep it to one or two sentences)`);
    obj[key] = speakable(t, { part: !!sl.part });
    says.push({ where, text: obj[key] });
  });
  let spec = null;
  try { spec = r.build(s, values); } catch (e) { issues.push('could not build the scene: ' + String(e && e.message || e).slice(0, 80)); }
  const inputs = []; each(r.slots, s, (sl, v) => { if (sl.t === 'num' && v !== '') inputs.push(f(N(v), 4)); });
  if (spec) { spec._recipe = id; spec._inputs = inputs; spec._calc = names.map((n) => spokenNum(values[n])).concat(Object.values(values).filter(Array.isArray).flat().filter(Number.isFinite).map((x) => f(x, 3))); }
  return { spec, issues: [...new Set(issues)], values, says, slots: s };
}
const safe = (fn, d) => { try { return fn(); } catch { return d; } };
export function spokenNum(x) {
  if (typeof x !== 'number' || !Number.isFinite(x)) return String(x);
  const a = Math.abs(x);
  if (a === 0) return '0';
  if (a < 1) return String(Number(x.toPrecision(3)));   // three significant figures: 0.0095, not 0.01
  return f(x, a >= 100 ? 0 : a >= 10 ? 1 : 2);
}

/* ---------- worst-case fill for the layout tests: every text at its maximum length ---------- */
export function worstCase(id, mode = 'max') {
  const r = RECIPE[id];
  if (!r) return null;
  const W = (n) => { const base = 'Wide Mmmm wording '; let s = ''; while (s.length < n) s += base; return s.slice(0, n).trim().padEnd(Math.min(n, 1), 'W'); };
  const val = (sl, k) => {
    switch (sl.t) {
      case 'text': return k === 'expr' ? (mode === 'max' ? '(12.5 × 3 + 4) ÷ 2 − 0.75 × 2' : '1 + 1') : mode === 'max' ? W(sl.max) : 'ab';
      case 'num': return /rate|lr|gamma|prior|like/.test(k) ? '0.5' : k === 'explore' ? '1' : k === 'start' ? '2' : k === 'sd' ? '2' : '3';
      case 'pic': return sl.def;
      case 'tex': return mode === 'max' ? (sl.max < 60 ? 'Q(s_t, a_t) + \\gamma^{k}' : 'Q(s,a) \\leftarrow Q(s,a) + \\alpha \\left(r + \\gamma \\max_{b} Q(s_2,b) - Q(s,a)\\right)') : 'x';
      case 'say': return 'This is a spoken sentence about the scene.';
      case 'pick': return sl.values[mode === 'max' ? sl.values.length - 1 : 0];
      case 'list': return Array.from({ length: mode === 'max' ? sl.max : sl.min }, () => Object.fromEntries(Object.entries(sl.item).map(([k2, s2]) => [k2, val(s2, k2)])));
      default: return '';
    }
  };
  const out = Object.fromEntries(Object.entries(r.slots).map(([k, sl]) => [k, val(sl, k)]));
  if (id === 'table-read') { const nc = out.columns.length; out.rows.forEach((row) => { row.cells = row.cells.slice(0, nc); while (row.cells.length < nc) row.cells.push({ v: 'x' }); }); }
  if (id === 'q-table') { out.values = out.states.map(() => ({ row: out.actions.map((_, j) => ({ v: String(j + 1) })) })); }
  if (id === 'equation-parts') out.terms.forEach((t, i) => { t.say = i % 2 ? '' : t.say; });
  return out;
}
