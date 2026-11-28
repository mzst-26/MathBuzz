// Safe arithmetic expressions for generated visuals (plot series, readout templates).
// Own recursive-descent parser: no eval, no Function, no property access, no strings. Only numbers, the
// operators + - * / ^ (and **), unary minus, parentheses, a fixed function table, the constants pi and e,
// and the variables the caller declares. Compile once, evaluate many times.
//
// Conventions (keep the backend verifier in step): log = ln = natural log; log10, log2 also exist;
// ^ is right-associative and binds tighter than unary minus (-x^2 = -(x^2)); a number directly followed by a
// name or "(" multiplies ("2x", "0.5(x+1)"). Domain errors (sqrt(-1), log(0) of a negative…) give NaN;
// division by zero follows IEEE (±Infinity).

export const MAX_EXPR_LENGTH = 400;
const MAX_DEPTH = 48;

type Fn = (...a: number[]) => number;
const FUNCS: ReadonlyMap<string, { fn: Fn; min: number; max: number }> = new Map([
  ["sin", { fn: Math.sin, min: 1, max: 1 }],
  ["cos", { fn: Math.cos, min: 1, max: 1 }],
  ["tan", { fn: Math.tan, min: 1, max: 1 }],
  ["exp", { fn: Math.exp, min: 1, max: 1 }],
  ["log", { fn: Math.log, min: 1, max: 1 }],
  ["ln", { fn: Math.log, min: 1, max: 1 }],
  ["log10", { fn: Math.log10, min: 1, max: 1 }],
  ["log2", { fn: Math.log2, min: 1, max: 1 }],
  ["sqrt", { fn: Math.sqrt, min: 1, max: 1 }],
  ["abs", { fn: Math.abs, min: 1, max: 1 }],
  ["floor", { fn: Math.floor, min: 1, max: 1 }],
  ["ceil", { fn: Math.ceil, min: 1, max: 1 }],
  ["round", { fn: Math.round, min: 1, max: 1 }],
  ["pow", { fn: Math.pow, min: 2, max: 2 }],
  ["min", { fn: (...a: number[]) => Math.min(...a), min: 1, max: 16 }],
  ["max", { fn: (...a: number[]) => Math.max(...a), min: 1, max: 16 }],
  ["tanh", { fn: Math.tanh, min: 1, max: 1 }],
  ["sigmoid", { fn: (z: number) => 1 / (1 + Math.exp(-z)), min: 1, max: 1 }],
]);
const CONSTS: ReadonlyMap<string, number> = new Map([["pi", Math.PI], ["e", Math.E], ["π", Math.PI]]);

export class ExprError extends Error {}

type Node =
  | { k: "num"; v: number }
  | { k: "var"; name: string }
  | { k: "neg"; a: Node }
  | { k: "bin"; op: "+" | "-" | "*" | "/" | "^"; a: Node; b: Node }
  | { k: "call"; fn: Fn; args: Node[] };

type Tok = { t: "num"; v: number; p: number } | { t: "id"; v: string; p: number } | { t: "op"; v: string; p: number };

function lex(src: string): Tok[] {
  const out: Tok[] = [];
  let i = 0;
  while (i < src.length) {
    const c = src[i];
    if (c === " " || c === "\t" || c === "\n" || c === "\r") { i++; continue; }
    const num = /^(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?/.exec(src.slice(i));
    if (num) { out.push({ t: "num", v: parseFloat(num[0]), p: i }); i += num[0].length; continue; }
    const id = /^[A-Za-z_α-ωΑ-Ω][A-Za-z0-9_α-ωΑ-Ω]*/.exec(src.slice(i));
    if (id) { out.push({ t: "id", v: id[0], p: i }); i += id[0].length; continue; }
    if (src.startsWith("**", i)) { out.push({ t: "op", v: "^", p: i }); i += 2; continue; }
    const map: Record<string, string> = { "−": "-", "×": "*", "·": "*", "÷": "/" };
    const op = map[c] ?? c;
    if ("+-*/^(),".includes(op)) { out.push({ t: "op", v: op, p: i }); i++; continue; }
    throw new ExprError(`Unexpected character "${c}" at ${i + 1}`);
  }
  return out;
}

function parse(src: string, vars: ReadonlySet<string>): Node {
  if (typeof src !== "string") throw new ExprError("Expression must be text");
  if (src.length > MAX_EXPR_LENGTH) throw new ExprError("Expression is too long");
  const toks = lex(src);
  let i = 0;
  let depth = 0;
  const peek = () => toks[i];
  const isOp = (v: string) => { const t = toks[i]; return !!t && t.t === "op" && t.v === v; };
  const expect = (v: string) => { if (!isOp(v)) throw new ExprError(`Expected "${v}"`); i++; };
  const enter = () => { if (++depth > MAX_DEPTH) throw new ExprError("Expression is nested too deeply"); };

  function add(): Node {
    enter();
    let a = mul();
    while (isOp("+") || isOp("-")) { const op = (toks[i++] as { v: "+" | "-" }).v; a = { k: "bin", op, a, b: mul() }; }
    depth--;
    return a;
  }
  function mul(): Node {
    let a = unary();
    for (;;) {
      if (isOp("*") || isOp("/")) { const op = (toks[i++] as { v: "*" | "/" }).v; a = { k: "bin", op, a, b: unary() }; continue; }
      // implicit multiplication: number followed by a name or "(" ("2x", "0.5(x+1)")
      const prev = toks[i - 1], t = peek();
      if (prev && prev.t === "num" && t && (t.t === "id" || (t.t === "op" && t.v === "("))) { a = { k: "bin", op: "*", a, b: unary() }; continue; }
      return a;
    }
  }
  function unary(): Node {
    enter();
    let r: Node;
    if (isOp("-")) { i++; r = { k: "neg", a: unary() }; }
    else if (isOp("+")) { i++; r = unary(); }
    else r = pow();
    depth--;
    return r;
  }
  function pow(): Node {
    const base = primary();
    if (isOp("^")) { i++; return { k: "bin", op: "^", a: base, b: unary() }; }
    return base;
  }
  function primary(): Node {
    const t = peek();
    if (!t) throw new ExprError("Unexpected end of expression");
    if (t.t === "num") { i++; return { k: "num", v: t.v }; }
    if (t.t === "op" && t.v === "(") { i++; const e = add(); expect(")"); return e; }
    if (t.t === "id") {
      i++;
      if (isOp("(")) {
        const f = FUNCS.get(t.v);
        if (!f) throw new ExprError(`Unknown function "${t.v}"`);
        i++;
        const args: Node[] = [];
        if (!isOp(")")) { args.push(add()); while (isOp(",")) { i++; args.push(add()); } }
        expect(")");
        if (args.length < f.min || args.length > f.max) throw new ExprError(`${t.v} takes ${f.min === f.max ? f.min : `${f.min}–${f.max}`} argument(s)`);
        return { k: "call", fn: f.fn, args };
      }
      if (vars.has(t.v)) return { k: "var", name: t.v };
      const c = CONSTS.get(t.v);
      if (c !== undefined) return { k: "num", v: c };
      throw new ExprError(`Unknown name "${t.v}"`);
    }
    throw new ExprError(`Unexpected "${t.v}"`);
  }
  const tree = add();
  if (i < toks.length) throw new ExprError(`Unexpected "${String(toks[i].v)}"`);
  return tree;
}

function build(n: Node): (s: ReadonlyMap<string, number>) => number {
  switch (n.k) {
    case "num": { const v = n.v; return () => v; }
    case "var": { const name = n.name; return (s) => { const v = s.get(name); return typeof v === "number" ? v : NaN; }; }
    case "neg": { const a = build(n.a); return (s) => -a(s); }
    case "call": { const fn = n.fn, args = n.args.map(build); return (s) => fn(...args.map((g) => g(s))); }
    case "bin": {
      const a = build(n.a), b = build(n.b);
      switch (n.op) {
        case "+": return (s) => a(s) + b(s);
        case "-": return (s) => a(s) - b(s);
        case "*": return (s) => a(s) * b(s);
        case "/": return (s) => a(s) / b(s);
        case "^": return (s) => Math.pow(a(s), b(s));
      }
    }
  }
}

export interface Compiled {
  /** Evaluate with the given variable values. Missing or non-numeric variables give NaN. */
  (scope: Record<string, number>): number;
  readonly source: string;
}

/** Compile an expression that may use the given variable names. Throws ExprError when it is not valid. */
export function compile(src: string, vars: readonly string[] = []): Compiled {
  const allowed = new Set(vars.filter((v) => /^[A-Za-z_α-ωΑ-Ω][A-Za-z0-9_α-ωΑ-Ω]*$/.test(v)));
  const run = build(parse(src, allowed));
  const f = ((scope: Record<string, number>) => {
    const m = new Map<string, number>();
    for (const k of allowed) if (Object.prototype.hasOwnProperty.call(scope, k)) m.set(k, Number(scope[k]));
    const v = run(m);
    return typeof v === "number" ? v : NaN;
  }) as Compiled;
  Object.defineProperty(f, "source", { value: src });
  return f;
}

/** Compile, returning null instead of throwing. */
export function tryCompile(src: string, vars: readonly string[] = []): Compiled | null {
  try { return compile(src, vars); } catch { return null; }
}

/** One-shot evaluation; NaN when the expression is invalid. */
export function evaluate(src: string, scope: Record<string, number> = {}): number {
  const f = tryCompile(src, Object.keys(scope));
  return f ? f(scope) : NaN;
}

/** Format a number the Study Hub way (hub.js f): fixed decimals trimmed, real minus sign; ∞ and "undefined" for non-finite. */
export function fmt(x: number, d = 3): string {
  if (Number.isNaN(x)) return "undefined";
  if (!Number.isFinite(x)) return x > 0 ? "∞" : "−∞";
  const v = Math.abs(x) < 1e-9 ? 0 : +x.toFixed(d);
  return String(v).replace("-", "−");
}

export type TemplatePart = { text: string } | { expr: string; value: number; ok: boolean };

/** Split a readout template like "ŷ(3) = {w*3+b}" into text and evaluated parts. Invalid expressions keep their text. */
export function templateParts(tpl: string, scope: Record<string, number>): TemplatePart[] {
  const out: TemplatePart[] = [];
  const vars = Object.keys(scope);
  const re = /\{([^{}]{1,400})\}/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(tpl))) {
    if (m.index > last) out.push({ text: tpl.slice(last, m.index) });
    const f = tryCompile(m[1], vars);
    if (f) out.push({ expr: m[1], value: f(scope), ok: true });
    else out.push({ text: m[0] });
    last = m.index + m[0].length;
  }
  if (last < tpl.length) out.push({ text: tpl.slice(last) });
  return out;
}

/** Fill a readout template with formatted values. */
export function fillTemplate(tpl: string, scope: Record<string, number>, digits = 3): string {
  return templateParts(tpl, scope).map((p) => ("text" in p ? p.text : fmt(p.value, digits))).join("");
}
