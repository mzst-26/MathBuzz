// @ts-nocheck
/* Ported from the Study Hub (tools/forge/speak.mjs), verbatim apart from this header. The Python twin is
   backend/learnanything/orchestrator/speak.py; both are tested against web/src/kit/speak-cases.json. */
/* Spoken narration (docs/VIDEO_SWARM.md "v3"). The voice (Kokoro) reads letters, not maths: "|A|" came out as
   noise and "1/N" as "one slash N". Two parts:
   - speakIssues(say): what is wrong with a sentence the director wrote (symbols, fragments), sent back for repair;
   - speakable(text): the last line of defence before the voice, turning any maths left into the words a lecturer
     would say ("epsilon", "Q of a", "one over N", "the number of actions"). */

const GREEK = { α: 'alpha', β: 'beta', γ: 'gamma', δ: 'delta', ε: 'epsilon', ϵ: 'epsilon', ζ: 'zeta', η: 'eta', θ: 'theta', κ: 'kappa', λ: 'lambda', μ: 'mu',
  ν: 'nu', ξ: 'xi', π: 'pi', ρ: 'rho', σ: 'sigma', τ: 'tau', φ: 'phi', ϕ: 'phi', χ: 'chi', ψ: 'psi', ω: 'omega', Γ: 'gamma', Δ: 'delta', Θ: 'theta', Λ: 'lambda',
  Π: 'pi', Σ: 'sigma', Φ: 'phi', Ψ: 'psi', Ω: 'omega' };
const NAMED = { A: 'actions', S: 'states', D: 'data points', X: 'points', K: 'clusters', C: 'classes' };
const OPS = [[/≈/g, ' is about '], [/≤/g, ' is at most '], [/≥/g, ' is at least '], [/≠/g, ' is not '], [/±/g, ' plus or minus '], [/×|·|∙/g, ' times '], [/÷/g, ' divided by '],
  [/−|–(?=\s*\d)/g, ' minus '], [/←|⟵|:=/g, ' becomes '], [/→|⟶|⇒/g, ' gives '], [/∈/g, ' in '], [/∉/g, ' not in '], [/∞/g, ' infinity '], [/∝/g, ' is proportional to '],
  [/∑|∑/g, ' the sum of '], [/∏/g, ' the product of '], [/√/g, ' the square root of '], [/∇/g, ' the gradient of '], [/∂/g, ' partial '], [/∀/g, ' for every '], [/∃/g, ' there is '],
  [/≡/g, ' is the same as '], [/°/g, ' degrees '], [/…/g, '. ']];
const SUP = { '²': ' squared', '³': ' cubed', 'ᵀ': ' transpose', '⁻¹': ' inverse', 'ⁿ': ' to the n', '⁰': ' to the 0', '¹': '' };
const num = (s) => s;

/* the text a speaker reads aloud */
export function speakable(text, o = {}) {
  let t = String(text || '');
  if (!t.trim()) return '';
  t = t.replace(/⁻¹/g, SUP['⁻¹']).replace(/[²³ᵀⁿ⁰¹]/g, (c) => SUP[c]);
  t = t.normalize('NFKC');                                                    // 𝒜 → A, ₁ → 1, ﬁ → fi
  t = t.replace(/^\s*(\(?\d{1,2}[.)]\)?|[•▪◦\-*])\s+(?=[A-Za-z])/gm, '');   // list markers ("5).", "•")
  t = t.replace(/(^|[\s(])\d{1,2}\)\.?\s+(?=[A-Z])/g, '$1');                  // "…, 5). If" → "…, If"
  t = t.replace(/\b(arg)\s*(max|min)\b/gi, 'arg $2');
  t = t.replace(/‖\s*([^‖]{1,40})\s*‖/g, 'the length of $1');
  t = t.replace(/\b(the\s+)?\|\s*[A-Za-z]\s*\|\s+(?=[a-z])/g, 'the ');                       // "any of the |A| actions" → "any of the actions"
  t = t.replace(/\|\s*([A-Za-z])\s*\|/g, (m, v) => 'the number of ' + (NAMED[v] || v));
  t = t.replace(/\|\s*([^|]{1,40}?)\s*\|/g, (m, v) => (/[A-Za-z]\(/.test(v) || /\s(given)\s/.test(v) ? m : 'the size of ' + v));
  t = t.replace(/([A-Za-z0-9)])([A-Z]\()/g, '$1 $2');
  t = t.replace(/([\u0370-\u03ff])\s*\(/g, '$1 times (');
  t = t.replace(/\b([A-Za-z])\s*\(\s*([^()|]{1,24}?)\s*\|\s*([^()]{1,24}?)\s*\)/g, '$1 of $2 given $3');   // P(A|B)
  t = t.replace(/\b([A-Za-z])\s*\(\s*([^()]{1,24}?)\s*\)/g, (m, f, a) => (/^[a-z]{2,}$/.test(a) && a.length > 2 && !/^(x|t|a|s|k|i|n)$/.test(a) && /\s/.test(m.slice(1, 2)) ? m : f + ' of ' + a.replace(/,\s*/g, ' and ')));
  t = t.replace(/\b(\d+|[A-Za-z])\s*\/\s*(\d+|[A-Za-z]|\([^)]{1,20}\))(?![\w/])/g, (m, a, b) => `${num(a)} over ${b.replace(/[()]/g, '')}`);
  t = t.replace(/([A-Za-z0-9])_\{([^}]{1,20})\}/g, '$1 $2').replace(/([A-Za-z0-9])_\(([^)]{1,20})\)/g, '$1 $2').replace(/([A-Za-z])_([A-Za-z0-9]+)/g, '$1 $2');
  t = t.replace(/\^\{?2\}?/g, ' squared').replace(/\^\{?3\}?/g, ' cubed').replace(/\^\{?([^}\s]{1,12})\}?/g, ' to the power $1');
  t = t.replace(/[\u0370-\u03ff]/g, (c) => ' ' + (GREEK[c] || '') + ' ').replace(/ -(?=[A-Za-z])/g, '-');
  for (const [re, w] of OPS) t = t.replace(re, w);
  t = t.replace(/(\S)\s*=\s*(\S)/g, '$1 equals $2').replace(/\s=\s/g, ' equals ');
  t = t.replace(/(\w|\))\s*\+\s*(?=[\w(])/g, '$1 plus ').replace(/(\w|\))\s+-\s+(?=[\w(])/g, '$1 minus ').replace(/(\w)\s*\*\s*(?=\w)/g, '$1 times ');
  t = t.replace(/(^|[\s(,:])-(?=\d)/g, '$1minus ');
  t = t.replace(/(\d),(\d{3})\b/g, '$1$2').replace(/\s*\/\s*/g, ' over ');
  t = t.replace(/[[\]{}<>|_^~`#\\$@]/g, ' ').replace(/\(\s*\)/g, ' ');
  t = t.replace(/\(\s*([^()]*)\s*\)/g, ', $1,').replace(/,\s*,/g, ',').replace(/,\s*([.?!])/g, '$1');
  t = t.replace(/\s+([,.;:?!])/g, '$1').replace(/([,.;:?!])(?=[A-Za-z])/g, '$1 ').replace(/\s{2,}/g, ' ').trim();
  t = t.replace(/^[,.;:\s]+/, '').replace(/[,;:\s]+$/, '');
  if (o.part) return t;   // a piece of one sentence (an equation read term by term): no capital, no full stop
  if (t && /^[a-z]/.test(t)) t = t[0].toUpperCase() + t.slice(1);
  if (t && !/[.?!]$/.test(t)) t += '.';
  return t;
}

/* problems with one spoken sentence written by the director (empty = fine) */
const ALLOWED = /^[A-Za-z0-9\s.,;:!?'’"“”()%\-éèàâêîôûçñüöä]*$/;
const FN_END = /\b(the|an|of|and|or|its|their|than|whose|very|into)$/;
export function speakIssues(say, where = 'a spoken line', o = {}) {
  const s = String(say || '').trim(), out = [];
  if (!s) return [`${where} is empty`];
  if (!ALLOWED.test(s)) {
    const bad = [...new Set([...s].filter((c) => !ALLOWED.test(c)))].slice(0, 5).join(' ');
    out.push(`${where} has symbols the voice cannot read (${bad}): write maths as spoken words, e.g. "epsilon", "Q of a", "one over N", "the number of actions", "equals", "plus"`);
  }
  if (/\b[A-Za-z]\s*\(\s*\w+\s*\)/.test(s) && /[A-Z]\(/.test(s)) out.push(`${where}: write "Q of a", not "Q(a)"`);
  if (o.part) return out;   // a piece of one sentence spread over several beats (an equation read term by term)
  if (!/^["“(]?[A-Z0-9]/.test(s)) out.push(`${where} must start with a capital letter (a full sentence)`);
  if (!/[.?!]["”)]?$/.test(s)) out.push(`${where} must end with a full stop or a question mark`);
  for (const sent of s.split(/(?<=[.?!])\s+/)) {
    const w = sent.replace(/[.?!"”)]+$/, '').trim();
    if (!w) continue;
    if (w.split(/\s+/).length < 3) out.push(`${where}: "${w}" is not a sentence (write a full sentence)`);
    else if (FN_END.test(w)) out.push(`${where}: "${w.slice(-30)}" breaks off (finish the sentence)`);
  }
  return out;
}
