// Markdown + KaTeX for unit pages. All text goes through lib/markdown.renderMarkdown (sanitised).
// After rendering, every maths span gets a data-say attribute (TeX read as words) so read-aloud speaks maths properly.
import { createElement, memo } from "react";
import { renderMarkdown, repairTex } from "../lib/markdown";

// ---------------------------------------------------------------- TeX → spoken words
const GREEK = "alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho sigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Phi Psi Omega".split(" ");
const WORDS: Record<string, string> = {
  le: " is at most ", leq: " is at most ", ge: " is at least ", geq: " is at least ", neq: " is not equal to ", ne: " is not equal to ",
  approx: " is about ", sim: " distributed as ", propto: " proportional to ", equiv: " is equivalent to ",
  to: " to ", rightarrow: " to ", Rightarrow: " implies ", leftarrow: " becomes ", gets: " becomes ", mapsto: " maps to ",
  times: " times ", cdot: " times ", div: " divided by ", pm: " plus or minus ", mp: " minus or plus ",
  dots: " and so on ", ldots: " and so on ", cdots: " and so on ", infty: " infinity ", in: " in ", notin: " not in ",
  mid: " given ", partial: " partial ", nabla: " the gradient of ", forall: " for all ", exists: " there exists ",
  sum: " the sum ", prod: " the product ", int: " the integral of ", max: " max ", min: " min ", arg: " arg ",
  argmax: " arg max ", argmin: " arg min ", log: " log ", ln: " l n ", exp: " exp ", sin: " sine ", cos: " cos ", tan: " tan ",
  lim: " the limit ", prime: " prime ", circ: " composed with ", cup: " union ", cap: " intersect ", subset: " subset of ",
  langle: " ", rangle: " ", lVert: " norm ", rVert: " ", Vert: " norm ", top: " transpose ", ell: " l ", quad: " ", qquad: " ",
};
const STYLE = new Set(["mathbf", "mathrm", "mathit", "mathsf", "mathtt", "boldsymbol", "bm", "text", "textbf", "textit", "operatorname", "mathcal", "mathbb", "mathscr", "displaystyle", "mbox"]);
const ACCENT: Record<string, string> = { hat: " hat", bar: " bar", tilde: " tilde", vec: " vector", dot: " dot", overline: " bar", widehat: " hat" };

export function texToSpeech(tex: string): string {
  return speakTex(repairTex(String(tex ?? "")));
}

function speakTex(src: string): string {
    const saveS = src;
    let out = "";
    let j = 0;
    const take = (): string => {
      while (saveS[j] === " ") j++;
      if (saveS[j] === "{") {
        j++; let depth = 1; const start = j;
        while (j < saveS.length && depth) { if (saveS[j] === "{") depth++; else if (saveS[j] === "}") depth--; if (depth) j++; }
        const inner = saveS.slice(start, j); j++;
        return speakTex(inner);
      }
      if (saveS[j] === "\\") { j++; const name = /^[A-Za-z]+/.exec(saveS.slice(j))?.[0] ?? saveS[j] ?? ""; j += name.length || 1; return command(name); }
      return saveS[j++] ?? "";
    };
    const command = (name: string): string => {
      if (name === "frac" || name === "dfrac" || name === "tfrac") { const a = take(), b = take(); return ` ${a} over ${b} `; }
      if (name === "sqrt") return ` the square root of ${take()} `;
      if (STYLE.has(name)) return ` ${take()} `;
      if (ACCENT[name]) return ` ${take()}${ACCENT[name]} `;
      if (name === "left" || name === "right" || /^[Bb]ig+[lr]?$/.test(name)) { if (saveS[j] === "\\") { j++; const n = /^[A-Za-z]+/.exec(saveS.slice(j))?.[0] ?? saveS[j]; j += n.length || 1; } else j++; return " "; }
      if (GREEK.includes(name)) return ` ${name.replace(/^var/, "")} `;
      if (WORDS[name] !== undefined) return WORDS[name];
      if (/^[,;:! ]$/.test(name) || name === "{" || name === "}" || name === "\\") return " ";
      if (name === "%" || name === "$" || name === "_" || name === "&") return name === "%" ? " percent " : " ";
      return ` ${name} `;
    };
    while (j < saveS.length) {
      const ch = saveS[j];
      if (ch === "\\") { out += take(); continue; }
      if (ch === "{") { out += take(); continue; }
      if (ch === "_") { j++; const t = take().trim(); out += ` sub ${t} `; if (t.includes(" ")) out += ", "; continue; }
      if (ch === "^") {
        j++; const t = take().trim();
        out += t === "2" ? " squared " : t === "3" ? " cubed " : t === "T" || t === "transpose" || t === "top" ? " transpose " : t === "minus 1" || t === "-1" ? " inverse " : t === "prime" || t === "'" ? " prime " : ` to the power ${t} `;
        continue;
      }
      j++;
      if (ch === "'") { out += " prime "; continue; }
      if (ch === "=") { out += " equals "; continue; }
      if (ch === "+") { out += " plus "; continue; }
      if (ch === "-") { out += " minus "; continue; }
      if (ch === "<") { out += " is less than "; continue; }
      if (ch === ">") { out += " is greater than "; continue; }
      if (ch === "(") { out += /[A-Za-z]\s*$/.test(out) ? " of " : " "; continue; }
      if (ch === ")" || ch === "[" || ch === "]" || ch === "}") { out += " "; continue; }
      if (ch === ",") { out += " comma "; continue; }
      if (ch === "|") { out += " given "; continue; }
      if (ch === "&" || ch === "~") { out += " "; continue; }
      if (ch === "*") { out += " times "; continue; }
      if (ch === "/") { out += " over "; continue; }
      out += ch;
    }
    return out.replace(/\s+/g, " ").trim();
}

/** Replace $…$ maths in a label with spoken words (for aria-labels and text alternatives). */
export function plainText(src: string): string {
  return String(src ?? "")
    .replace(/\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g, (_m, a, b) => texToSpeech(a ?? b))
    .replace(/[*_`#]/g, "").replace(/\s+/g, " ").trim();
}

// ---------------------------------------------------------------- markdown → HTML (cached)
const MATH_PASSES: RegExp[] = [/\$\$([\s\S]+?)\$\$/g, /\\\[([\s\S]+?)\\\]/g, /\\\(([\s\S]+?)\\\)/g];
/** The TeX sources in document order (mirrors lib/markdown extractMath). */
function texSources(src: string): string[] {
  let text = src.replace(/```[\s\S]*?```|`[^`\n]+`/g, (m) => m.replace(/\$/g, "@@D@@"));
  const found: string[] = [];
  const keep = (t: string) => { found.push(t); return `@@M${found.length - 1}@@`; };
  for (const re of MATH_PASSES) text = text.replace(re, (_m, t) => keep(t.trim()));
  text = text.replace(/(^|[^\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)/g, (_m, pre, t) => pre + keep(t));
  const order = [...text.matchAll(/@@M(\d+)@@/g)].map((m) => found[Number(m[1])]);
  return order;
}

const cache = new Map<string, string>();
/** Sanitised HTML for markdown text; `inline` drops the wrapping paragraph of a one-paragraph result. */
export function mdHtml(src: string, inline = false): string {
  const key = (inline ? "i:" : "b:") + src;
  const hit = cache.get(key);
  if (hit !== undefined) return hit;
  let html = renderMarkdown(String(src ?? ""));
  if (inline) {
    const m = /^\s*<p>([\s\S]*)<\/p>\s*$/.exec(html);
    if (m && !m[1].includes("<p>")) html = m[1];
  }
  html = addSay(html, String(src ?? ""));
  if (cache.size > 800) cache.clear();
  cache.set(key, html);
  return html;
}

/** Display maths from raw TeX. */
export function texHtml(tex: string): string {
  return mdHtml(`$$${String(tex ?? "").replace(/\$/g, "")}$$`, true);
}

function addSay(html: string, src: string): string {
  if (typeof document === "undefined" || !html.includes("katex")) return html;
  const texs = texSources(src);
  const t = document.createElement("template");
  t.innerHTML = html;
  const spans = [...t.content.querySelectorAll<HTMLElement>(".katex")].filter((el) => !el.parentElement?.closest(".katex"));
  if (spans.length !== texs.length) return html;
  spans.forEach((el, k) => {
    const words = texToSpeech(texs[k]);
    if (words) { el.setAttribute("data-say", words); el.setAttribute("aria-label", words); el.setAttribute("role", "math"); }
  });
  return t.innerHTML;
}

// ---------------------------------------------------------------- components
type Tag = "div" | "span" | "p" | "li" | "td" | "th" | "b" | "h1" | "h2" | "h3" | "h4" | "figcaption";
export const Md = memo(function Md({ text, inline = false, as, className, id }: { text: string | undefined | null; inline?: boolean; as?: Tag; className?: string; id?: string }) {
  const tag: Tag = as ?? (inline ? "span" : "div");
  return createElement(tag, { className: [inline ? "" : "md", className].filter(Boolean).join(" ") || undefined, id, dangerouslySetInnerHTML: { __html: mdHtml(text ?? "", inline) } });
});

export function Tex({ tex, className }: { tex: string; className?: string }) {
  return <span className={className} dangerouslySetInnerHTML={{ __html: texHtml(tex) }} />;
}
