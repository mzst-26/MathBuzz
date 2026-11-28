#!/usr/bin/env node
/* Regenerate web/src/kit/speak-cases.json (shared by the vitest and backend/tests/test_recipes.py). Run when speak.js changes. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { speakable, speakIssues } from '../src/kit/speak.js';
const WEB = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const curated = [
  'The update is Q(a) ← Q(a) + α(r − Q(a)).', 'Pick any of the |A| actions at random.', 'There are |S| states.', 'P(spam|free) = 0.8',
  'ε = 0.1 means we explore one time in ten.', 'The step is 1/N of the gap.', 'x^2 + y^2 = r^2', 'σ² is the variance.', 'Wᵀx + b', 'A⁻¹ undoes A.',
  'γ^k R_{t+k+1} adds up the rewards', '‖x − μ‖ is the distance.', '5). If the gap is big, step more.', '• first point here', '1,000 emails arrived.',
  'argmax over a of Q(s,a)', 'the loss ≈ 0.25 ≤ 1', 'mean ± 2 standard deviations', 'x ∈ S and y ∉ S', 'f(x, y) = x × y ÷ 2', 'gradient ∇L and partial ∂L',
  'temperature is 30°', 'and so on…', 'P(A|B) P(B)', 'the value V(s) of a state', 'a -1 and -2.5 reward', '(a + b) * c', 'R_t+1 is next', 'x_(i) is the i-th point',
  'e^{-x}', 'Σ of weights', 'the size |x + y| here', 'only 3/4 of them', 'the rate 1/(N+1)', 'it is (very) good', '', '   ', 'hello world', 'Q(s,a) is what we learn.',
  'this is π times r squared', 'the word "free" appears', '𝒜 is the action set', 'H₂O is water', 'the ﬁle is big', 'it costs 50% more', 'Use {new} here.',
  'Three short words.', 'Not a sentence', 'ends with the', 'Too short.', 'Q(a) is used.', 'Write 1/N.', 'One. Two. Three words here.', 'It uses α.', '"Quoted start works."',
  '(Brackets start) this one.', 'lowercase start here.', 'A full sentence? Yes it is right.', 'The voice reads 2 + 2 = 4.', 'Café owners compare prices.', 'Tabs\tand\nnewlines here.'];
const ex = [];
for (const f of fs.readdirSync(path.join(WEB, 'src/kit/examples/examples'))) for (const e of JSON.parse(fs.readFileSync(path.join(WEB, 'src/kit/examples/examples', f))).examples) {
  const walk = (o) => { if (!o || typeof o !== 'object') return; for (const [k, v] of Object.entries(o)) { if (typeof v === 'string' && /^say/.test(k)) ex.push(v); else walk(v); } };
  walk(e.slots);
}
const sample = ex.filter((_, i) => i % 7 === 0);
const cases = [...curated, ...sample].map((s) => ({ in: s, speakable: speakable(s), part: speakable(s, { part: true }), issues: speakIssues(s, 'line'), issues_part: speakIssues(s, 'line', { part: true }) }));
fs.writeFileSync(path.join(WEB, 'src/kit/speak-cases.json'), JSON.stringify({ _note: 'Shared test cases for web/src/kit/speak.js and backend/learnanything/orchestrator/speak.py. Expected values come from the JS (the reference). Regenerate only when speak.js changes.', cases }, null, 1) + '\n');
console.log(cases.length);
