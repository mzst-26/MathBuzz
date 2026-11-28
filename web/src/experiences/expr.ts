// A tiny, safe maths parser for the function explorer: numbers, x, slider names, + - * / ^, brackets,
// sin cos tan exp log sqrt abs, pi and e. No eval; anything else is a parse error.
type Node = (v: Record<string, number>) => number;

const FN: Record<string, (x: number) => number> = {
  sin: Math.sin, cos: Math.cos, tan: Math.tan, exp: Math.exp, log: Math.log, sqrt: Math.sqrt, abs: Math.abs,
};

export function compile(src: string): Node {
  const toks = src.match(/\d+\.?\d*|\.\d+|[a-z_]+|[-+*/^()]/g) ?? [];
  if (toks.join("") !== src.replace(/\s+/g, "")) throw new Error("Unexpected character");
  let i = 0;
  const peek = () => toks[i];
  const take = (t?: string) => {
    const x = toks[i++];
    if (t && x !== t) throw new Error(`Expected ${t}`);
    return x;
  };
  function sum(): Node {
    let l = product();
    while (peek() === "+" || peek() === "-") {
      const op = take(); const r = product(); const a = l;
      l = op === "+" ? (v) => a(v) + r(v) : (v) => a(v) - r(v);
    }
    return l;
  }
  function product(): Node {
    let l = power();
    while (peek() === "*" || peek() === "/" || (peek() && /^[a-z(\d.]/.test(peek()!))) {
      // implicit multiplication: 2x, 3sin(x), 2(x+1)
      const op = peek() === "*" || peek() === "/" ? take() : "*";
      const r = power(); const a = l;
      l = op === "*" ? (v) => a(v) * r(v) : (v) => a(v) / r(v);
    }
    return l;
  }
  function power(): Node {
    const b = unary();
    if (peek() === "^") { take(); const e = power(); return (v) => Math.pow(b(v), e(v)); }
    return b;
  }
  function unary(): Node {
    if (peek() === "-") { take(); const u = unary(); return (v) => -u(v); }
    if (peek() === "+") { take(); return unary(); }
    return atom();
  }
  function atom(): Node {
    const t = take();
    if (t === undefined) throw new Error("Unexpected end");
    if (t === "(") { const s = sum(); take(")"); return s; }
    if (/^[\d.]/.test(t)) { const n = Number(t); return () => n; }
    if (t === "pi") return () => Math.PI;
    if (t === "e") return () => Math.E;
    if (FN[t]) { take("("); const s = sum(); take(")"); const f = FN[t]; return (v) => f(s(v)); }
    if (/^[a-z]$/.test(t)) return (v) => { if (!(t in v)) throw new Error(`Unknown ${t}`); return v[t]; };
    throw new Error(`Unknown ${t}`);
  }
  const root = sum();
  if (i < toks.length) throw new Error("Unexpected text");
  return root;
}
