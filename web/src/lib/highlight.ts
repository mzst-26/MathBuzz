// Code highlighting for unit pages. A port of the Study Hub's hub.js `hl` (keywords, strings, numbers, comments,
// MATLAB's transpose-vs-string rule) extended to more languages, with multi-line comments and strings.
// Produces tokens (never HTML from the source), so React can render them safely; `highlightHtml` escapes everything.
// Token classes match hub.css: .kw keyword, .st string, .nu number, .cm comment.

export type TokClass = "" | "kw" | "st" | "nu" | "cm";
export interface Token { c: TokClass; v: string }

interface Spec {
  line: string[];                 // line comment starters
  block?: [string, string];       // block comment
  quotes: string[];               // string delimiters
  triple?: boolean;               // python """ and '''
  multiline?: string[];           // quotes that may span lines (JS template strings)
  kw: Set<string>;
  ci?: boolean;                   // case-insensitive keywords (SQL)
  matlabQuote?: boolean;          // ' is a string only after whitespace/operator/line start (else transpose)
  hashNeedsSpace?: boolean;       // bash: # starts a comment only at the start or after whitespace
}

const words = (s: string) => new Set(s.split(/\s+/).filter(Boolean));
const JS_KW = "break case catch class const continue debugger default delete do else export extends finally for function if import in instanceof let new return super switch this throw try typeof var void while with yield async await of null undefined true false from as static get set";
const C_KW = "auto break case char const continue default do double else enum extern float for goto if int long register return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false";

const SPECS: Record<string, Spec> = {
  python: { line: ["#"], quotes: ['"', "'"], triple: true, kw: words("False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case") },
  javascript: { line: ["//"], block: ["/*", "*/"], quotes: ['"', "'", "`"], multiline: ["`"], kw: words(JS_KW) },
  typescript: { line: ["//"], block: ["/*", "*/"], quotes: ['"', "'", "`"], multiline: ["`"], kw: words(JS_KW + " interface type enum implements private public protected readonly declare namespace keyof abstract satisfies is infer never unknown any number string boolean") },
  matlab: { line: ["%"], block: ["%{", "%}"], quotes: ['"', "'"], matlabQuote: true, kw: words("function end if elseif else for while switch case otherwise return break continue try catch global persistent parfor do until classdef properties methods") },
  r: { line: ["#"], quotes: ['"', "'"], kw: words("if else repeat while function for in next break TRUE FALSE NULL Inf NaN NA return library require") },
  java: { line: ["//"], block: ["/*", "*/"], quotes: ['"', "'"], kw: words("abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long native new package private protected public return short static super switch synchronized this throw throws try void volatile while true false null var record") },
  c: { line: ["//"], block: ["/*", "*/"], quotes: ['"', "'"], kw: words(C_KW + " include define ifdef ifndef endif NULL") },
  cpp: { line: ["//"], block: ["/*", "*/"], quotes: ['"', "'"], kw: words(C_KW + " include define class public private protected namespace using template typename new delete virtual override nullptr this throw try catch auto constexpr std operator friend inline explicit") },
  sql: { line: ["--"], block: ["/*", "*/"], quotes: ["'", '"'], ci: true, kw: words("select from where and or not insert into values update set delete create table primary key foreign references join left right inner outer full on group by order having limit offset as distinct count sum avg min max null is in like between union all drop alter index view with case when then else end asc desc exists default unique") },
  bash: { line: ["#"], quotes: ['"', "'"], hashNeedsSpace: true, kw: words("if then else elif fi for while until do done case esac function in return export local echo exit source set unset readonly") },
  plain: { line: [], quotes: [], kw: new Set() },
};
const ALIAS: Record<string, string> = {
  py: "python", python3: "python", ipython: "python",
  js: "javascript", jsx: "javascript", node: "javascript", mjs: "javascript",
  ts: "typescript", tsx: "typescript",
  m: "matlab", octave: "matlab",
  "c++": "cpp", cc: "cpp", cxx: "cpp", hpp: "cpp", h: "c", csharp: "java", "c#": "java", cs: "java", kotlin: "java", go: "c", rust: "cpp", swift: "java",
  sh: "bash", shell: "bash", zsh: "bash", console: "bash",
  postgres: "sql", sqlite: "sql", mysql: "sql",
  text: "plain", none: "plain", txt: "plain",
};
export function normaliseLang(lang: string | undefined | null): string {
  const l = String(lang ?? "").trim().toLowerCase();
  if (SPECS[l]) return l;
  return ALIAS[l] ?? (l ? "plain" : "plain");
}

const IDENT = /[A-Za-z_$][A-Za-z0-9_$]*/y;
const NUM = /(0[xX][0-9a-fA-F]+|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)[jJLlfFuU]?/y;
const OPCH = /[\s(\[{,;=:+\-*/<>&|~!^]/;

type State = { kind: "none" } | { kind: "block"; close: string } | { kind: "str"; close: string };

/** Tokenise source into lines of tokens. Joining every token value of a line gives the original line back. */
export function tokenize(src: string, lang?: string): Token[][] {
  const spec = SPECS[normaliseLang(lang)];
  const lines = String(src ?? "").replace(/\r\n?/g, "\n").split("\n");
  let st: State = { kind: "none" };
  return lines.map((line) => {
    const out: Token[] = [];
    const push = (c: TokClass, v: string) => {
      if (!v) return;
      const last = out[out.length - 1];
      if (last && last.c === c) last.v += v; else out.push({ c, v });
    };
    let i = 0;
    // continue a multi-line comment or string from the previous line
    if (st.kind !== "none") {
      const close = st.close;
      const j = line.indexOf(close);
      if (j < 0) { push(st.kind === "block" ? "cm" : "st", line); return out; }
      push(st.kind === "block" ? "cm" : "st", line.slice(0, j + close.length));
      i = j + close.length;
      st = { kind: "none" };
    }
    while (i < line.length) {
      const ch = line[i];
      // block comment
      if (spec.block && line.startsWith(spec.block[0], i) && (spec.block[0] !== "%{" || line.trim() === "%{")) {
        const close = spec.block[1];
        const j = line.indexOf(close, i + spec.block[0].length);
        if (j < 0) { push("cm", line.slice(i)); st = { kind: "block", close }; break; }
        push("cm", line.slice(i, j + close.length)); i = j + close.length; continue;
      }
      // line comment
      const lc = spec.line.find((s) => line.startsWith(s, i));
      if (lc && (!spec.hashNeedsSpace || i === 0 || /\s/.test(line[i - 1]))) { push("cm", line.slice(i)); break; }
      // python triple-quoted strings
      if (spec.triple && (line.startsWith('"""', i) || line.startsWith("'''", i))) {
        const q = line.slice(i, i + 3);
        const j = line.indexOf(q, i + 3);
        if (j < 0) { push("st", line.slice(i)); st = { kind: "str", close: q }; break; }
        push("st", line.slice(i, j + 3)); i = j + 3; continue;
      }
      // strings
      if (spec.quotes.includes(ch)) {
        let isString = true;
        if (spec.matlabQuote && ch === "'") { const p = i ? line[i - 1] : " "; isString = OPCH.test(p); }
        if (isString) {
          let j = i + 1;
          while (j < line.length) {
            if (line[j] === "\\" && !spec.matlabQuote) { j += 2; continue; }
            if (line[j] === ch) { if (spec.matlabQuote && line[j + 1] === ch) { j += 2; continue; } break; }
            j++;
          }
          if (j >= line.length && spec.multiline?.includes(ch)) { push("st", line.slice(i)); st = { kind: "str", close: ch }; i = line.length; break; }
          push("st", line.slice(i, Math.min(j + 1, line.length))); i = j + 1; continue;
        }
      }
      // identifiers and keywords
      IDENT.lastIndex = i;
      const id = IDENT.exec(line);
      if (id) {
        const w = id[0];
        push(spec.kw.has(spec.ci ? w.toLowerCase() : w) ? "kw" : "", w);
        i += w.length; continue;
      }
      // numbers (not glued to an identifier, which IDENT already consumed)
      NUM.lastIndex = i;
      const nu = NUM.exec(line);
      if (nu && nu[0]) { push("nu", nu[0]); i += nu[0].length; continue; }
      push("", ch); i++;
    }
    return out;
  });
}

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string);

/** Escaped HTML with hub.css token spans, lines joined with "\n" (for a <pre>). */
export function highlightHtml(src: string, lang?: string): string {
  return tokenize(src, lang).map((line) => line.map((t) => (t.c ? `<span class="${t.c}">${esc(t.v)}</span>` : esc(t.v))).join("")).join("\n");
}
