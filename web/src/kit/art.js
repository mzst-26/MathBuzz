// @ts-nocheck
/* Pictures and formulas for scenes. Ported from the Study Hub (tools/forge/assets.mjs: findArt, enrichSpec).
   Pictures: Microsoft Fluent Emoji (MIT, assets/LICENSE-fluent-emoji.txt), node trees in assets/art-flat.json and
   assets/art-3d.json. Those files are large (5 MB together), so they are imported lazily, only when a scene with a
   picture is shown; looking a name up needs only assets/art-names.json (25 kB).
   Formulas: the Study Hub typeset TeX with MathJax in Node. Learn Anything renders TeX with KaTeX in the browser
   instead (trust: false, maxSize), inside the SVG through a <foreignObject> placeholder that SceneView fills; here we
   only estimate the formula's size so the layout code can reserve a box for it. */
import NAMES from './assets/art-names.json' with { type: 'json' };

const FLAT = new Set(NAMES.flat), D3 = new Set(NAMES['3d']);
const words = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().split(' ').filter(Boolean);

/* name → {key: 'flat:x' | '3d:x', name} or {miss, near: [names]} (same rules as the Study Hub's findArt) */
export function findArt(name, style) {
  const n = words(name).join('-');
  if (!n) return { miss: true, near: [] };
  const pick = (key) => ({ key: (style === '3d' && D3.has(key) ? '3d:' : 'flat:') + key, name: key });
  if (FLAT.has(n) || D3.has(n)) return pick(n);
  const want = new Set(words(name));
  const scored = NAMES.flat.map((k) => { const w = k.split('-'); const hit = w.filter((x) => want.has(x) || [...want].some((y) => y.length > 3 && x.startsWith(y))).length; return [k, hit / (w.length + 0.5)]; })
    .filter((x) => x[1] > 0).sort((a, b) => b[1] - a[1] || a[0].length - b[0].length);
  if (scored.length && (scored[0][1] >= 0.6 || scored[0][0].split('-').filter((x) => want.has(x)).length >= want.size)) return pick(scored[0][0]);
  return { miss: true, near: scored.slice(0, 5).map((x) => x[0]) };
}
export const artNames = () => NAMES.flat.slice();

/* lazy picture library: Promise<{flat, '3d'}> */
let LIB = null;
export function loadArt() {
  return LIB || (LIB = Promise.all([import('./assets/art-flat.json'), import('./assets/art-3d.json')])
    .then(([a, b]) => ({ flat: (a.default || a).art || {}, '3d': (b.default || b).art || {} }))
    .catch(() => ({ flat: {}, '3d': {} })));
}
export const specHasArt = (spec) => !!(spec && Array.isArray(spec.elements) && spec.elements.some((e) => e && e.type === 'art'));

/* ---------- formulas: size estimate for KaTeX ---------- */
/* Commands a scene formula may never use. Exported to Python (web/scripts/export-recipes.mjs → recipes.json "tex"),
   so the server rejects exactly what the kit rejects. */
export const TEX_BAD = /\\(href|url|class|style|cssId|html|htmlClass|htmlId|htmlStyle|htmlData|require|unicode|def|gdef|edef|newcommand|renewcommand|let|input|include|mmlToken|data|includegraphics)\b/;
/* Commands that take a size: a negative size pulls glyphs over each other (a formula can be made to read as another),
   a huge one pushes it off its box. Sizes must be positive and at most TEX_MAX_EM. {name: number of braced size
   arguments; 0 = one bare or braced size right after the command}. */
export const TEX_SIZED = { kern: 0, mkern: 0, hskip: 0, mskip: 0, hspace: 1, vspace: 1, raisebox: 1, rule: 2, above: 1 };
export const TEX_MAX_EM = 20;
export const TEX_UNITS = { em: 1, ex: 0.431, mu: 1 / 18, pt: 0.1, pc: 1.2, px: 0.0625, bp: 0.1004, dd: 0.107, cc: 1.284, in: 7.227, cm: 2.845, mm: 0.2845, sp: 1 / 655360 };
const hasOwn = (o, k) => o != null && Object.prototype.hasOwnProperty.call(o, k);
/* the first problem with a size in the TeX, or '' (same algorithm as recipes.py tex_size_issue) */
export function texSizeIssue(t) {
  const re = new RegExp('\\\\(' + Object.keys(TEX_SIZED).join('|') + ')(?![A-Za-z])', 'g');
  let m;
  while ((m = re.exec(t))) {
    const cmd = m[1], dims = [];
    let i = m.index + m[0].length;
    const sp = () => { while (i < t.length && /\s/.test(t[i])) i++; };
    const group = () => { let d = 0; const s = i; for (; i < t.length; i++) { if (t[i] === '{') d++; else if (t[i] === '}' && --d === 0) { i++; return t.slice(s + 1, i - 1); } } return null; };
    sp(); if (t[i] === '*') { i++; sp(); }
    if (t[i] === '[') { const j = t.indexOf(']', i); if (j < 0) return `\\${cmd}: unclosed [`; dims.push(t.slice(i + 1, j)); i = j + 1; sp(); }
    const n = TEX_SIZED[cmd];
    if (n) {
      for (let k = 0; k < n; k++) { sp(); if (t[i] !== '{') return `\\${cmd}: write its size in braces`; const g = group(); if (g === null) return `\\${cmd}: unbalanced braces`; dims.push(g); }
    } else if (t[i] === '{') { const g = group(); if (g === null) return `\\${cmd}: unbalanced braces`; dims.push(g); }
    else { const b = /^[-+\s]*[\d.]+\s*[A-Za-z]{2}(\s*(plus|minus)\s*[-+]?\s*[\d.]+\s*[A-Za-z]{2,4})*/.exec(t.slice(i)); if (!b) return `\\${cmd}: needs a size like 1em`; dims.push(b[0]); i += b[0].length; }
    for (const d of dims) {
      if (/[-−]/.test(d)) return `\\${cmd}: negative sizes are not allowed`;
      const parts = [...d.matchAll(/(\d*\.?\d+)\s*([A-Za-z]{2,4})/g)];
      if (!parts.length) return `\\${cmd}: needs a size like 1em`;
      for (const [, v, u] of parts) {
        if (u === 'plus' || u === 'minu') continue;
        if (!hasOwn(TEX_UNITS, u)) return `\\${cmd}: unknown unit "${u}"`;
        if (Number(v) * TEX_UNITS[u] > TEX_MAX_EM) return `\\${cmd}: size too large (at most ${TEX_MAX_EM}em)`;
      }
    }
  }
  return '';
}
/* TeX → visible width estimate in em: commands count as one glyph, \frac takes the wider part */
function texWidth(t) {
  t = t.replace(/\\(left|right|big|Big|bigg|Bigg)\b/g, '').replace(/\\(mathrm|mathbf|mathit|text|operatorname)\s*\{([^}]*)\}/g, '$2');
  let w = 0;
  const frac = /\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}/g;
  t = t.replace(frac, (m, a, b) => { w += Math.max(texWidth(a), texWidth(b)) + 0.3; return ''; });
  t = t.replace(/\\(sum|prod|int)\b/g, () => { w += 1.1; return ''; });
  t = t.replace(/\\(leftarrow|rightarrow|Leftarrow|Rightarrow|leftrightarrow|to|gets|approx|leq|geq|neq|cdot|times|pm|in)\b/g, () => { w += 1.0; return ''; });
  t = t.replace(/\\(max|min|arg|log|ln|exp|sin|cos|tan)\b/g, (m, f) => { w += f.length * 0.5 + 0.2; return ''; });
  t = t.replace(/\\[A-Za-z]+/g, () => { w += 0.62; return ''; });
  t = t.replace(/[_^]\s*\{([^{}]*)\}/g, (m, a) => { w += texWidth(a) * 0.7; return ''; });
  t = t.replace(/[_^]\s*(\S)/g, () => { w += 0.45; return ''; });
  for (const ch of t.replace(/[{}\s\\]/g, '')) w += /[=+\-<>]/.test(ch) ? 0.95 : /[()[\],.;:|]/.test(ch) ? 0.4 : /[A-Z]/.test(ch) ? 0.72 : 0.56;
  return w;
}
/* TeX → {w, h, vb, n: [], katex: true} at 16 px type, or {error} (same interface as the Study Hub's texRender) */
export function texBox(tex) {
  const t = String(tex || '').trim();
  if (!t || t.length > 200) return { error: 'empty or too long' };
  if (TEX_BAD.test(t)) return { error: 'that command is not allowed' };
  const sz = texSizeIssue(t);
  if (sz) return { error: sz };
  let depth = 0;
  for (const ch of t) { if (ch === '{') depth++; else if (ch === '}' && --depth < 0) break; }
  if (depth !== 0) return { error: 'unbalanced braces' };
  const em = 16, tall = /\\[dt]?frac|\\sum|\\prod|\\int|\\sqrt|\\binom|\\begin/.test(t);
  const w = Math.max(1, texWidth(t)) * em + 8, h = (tall ? 2.6 : 1.5) * em;
  return { w, h, ex: 8, vb: [0, 0, w, h], n: [], katex: true };
}

/* Attach the pictures (spec._art, from a loaded library) and formula boxes (spec._tex) a spec uses. → issues.
   lib = the result of loadArt(), or null to skip pictures (they then show as a placeholder circle). */
export function enrichSpec(spec, lib) {
  const issues = [];
  if (!spec || typeof spec !== 'object') return issues;
  // null-prototype maps: a formula or picture named "__proto__" or "constructor" is just a key
  const _art = Object.create(null), _tex = Object.create(null), bad = [];
  const els = Array.isArray(spec.elements) ? spec.elements : [];
  for (const e of els) {
    if (!e || typeof e !== 'object') continue;
    if (e.type === 'art') {
      const r = findArt(e.art, e.style);
      if (r.miss) { issues.push(`picture "${String(e.art || '').slice(0, 30)}" is not in the library${r.near.length ? ' (close: ' + r.near.join(', ') + ')' : ''}`); continue; }
      e.art = r.name;
      if (!lib) continue;
      const [st, key] = r.key.split(':');
      if (hasOwn(lib, st) && hasOwn(lib[st], key)) _art[r.key] = lib[st][key];
      if (e.style === '3d' && st !== '3d' && hasOwn(lib.flat, key)) _art['flat:' + key] = lib.flat[key];
    }
    if (e.type === 'formula') {
      const tex = String(e.tex || e.label || '').trim().slice(0, 160);
      const r = texBox(tex);
      if (r.error) { issues.push(`formula "${tex.slice(0, 40)}": ${r.error}`); bad.push(tex); } else _tex[tex] = r;
    }
  }
  if (Object.keys(_art).length) spec._art = _art; else delete spec._art;
  if (Object.keys(_tex).length) spec._tex = _tex; else delete spec._tex;
  // formulas the kit refused: diagram.js draws a neutral placeholder for them, never the raw TeX
  if (bad.length) spec._texBad = bad; else delete spec._texBad;
  return issues;
}
