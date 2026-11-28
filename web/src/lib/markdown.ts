// Markdown → safe HTML with KaTeX maths and clickable source citations.
// Raw HTML in model output is disabled at the parser and the result is sanitised with DOMPurify.
import DOMPurify from "dompurify";
import katex from "katex";
import MarkdownIt from "markdown-it";

const md = new MarkdownIt({ html: false, linkify: true, breaks: false, typographer: true });

// Links open outside the app and never carry referrers. Images are not allowed (no remote fetches).
md.renderer.rules.image = (tokens, idx) => `<span class="img-alt">[image: ${md.utils.escapeHtml(tokens[idx].content)}]</span>`;
const defaultLink = md.renderer.rules.link_open ?? ((t, i, o, _e, s) => s.renderToken(t, i, o));
md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  tokens[idx].attrSet("target", "_blank");
  tokens[idx].attrSet("rel", "noopener noreferrer");
  // Remember where this link really goes, so link_close can show the domain (anti-phishing).
  let host = "";
  try { host = new URL(String(tokens[idx].attrGet("href") ?? "")).host; } catch { /* relative or invalid */ }
  (env as { hosts?: string[] }).hosts = [...((env as { hosts?: string[] }).hosts ?? []), host];
  return defaultLink(tokens, idx, options, env, self);
};
md.renderer.rules.link_close = (_tokens, _idx, _options, env) => {
  const hosts = (env as { hosts?: string[] }).hosts ?? [];
  const host = hosts.pop();
  return host ? `</a><span class="link-host"> (${md.utils.escapeHtml(host)})</span>` : "</a>";
};

// Models sometimes double-escape commands inside JSON ("\\frac"), which KaTeX reads as a line break + "frac".
const DOUBLED = /\\\\(?=(frac|dfrac|times|cdot|mid|sum|prod|int|sqrt|text|mathrm|mathbf|mathcal|left|right|log|ln|exp|alpha|beta|gamma|delta|epsilon|theta|lambda|mu|nu|pi|rho|sigma|Sigma|tau|phi|Phi|omega|Omega|hat|bar|vec|partial|nabla|infty|approx|propto|leq|geq|neq|in|to|quad)(?![a-zA-Z]))/g;
export function repairTex(tex: string): string { return tex.replace(DOUBLED, "\\"); }

function renderMath(tex: string, display: boolean): string {
  tex = repairTex(tex);
  try {
    return katex.renderToString(tex, { displayMode: display, throwOnError: false, trust: false, strict: "ignore", maxExpand: 500, maxSize: 10, output: "html" });
  } catch {
    return `<code>${md.utils.escapeHtml(tex)}</code>`;
  }
}

/** Pull maths out before markdown parsing (so `_` and `*` inside formulas survive), render it after. */
export function extractMath(src: string): { text: string; math: string[] } {
  const math: string[] = [];
  const keep = (html: string) => { math.push(html); return `@@MATH${math.length - 1}@@`; };
  let text = src
    .replace(/```[\s\S]*?```|`[^`\n]+`/g, (m) => m.replace(/\$/g, "@@DOLLAR@@")) // protect code
    .replace(/\$\$([\s\S]+?)\$\$/g, (_m, t) => keep(renderMath(t.trim(), true)))
    .replace(/\\\[([\s\S]+?)\\\]/g, (_m, t) => keep(renderMath(t.trim(), true)))
    .replace(/\\\(([\s\S]+?)\\\)/g, (_m, t) => keep(renderMath(t.trim(), false)))
    .replace(/(^|[^\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)/g, (_m, pre, t) => pre + keep(renderMath(t, false)));
  text = text.replace(/@@DOLLAR@@/g, "$");
  return { text, math };
}

export function renderMarkdown(src: string, opts: { citations?: number } = {}): string {
  const { text, math } = extractMath(src);
  let html = md.render(text, {});
  html = html.replace(/@@MATH(\d+)@@/g, (_m, i) => math[Number(i)] ?? "");
  if (opts.citations) {
    const n = opts.citations;
    html = html.replace(/\[(\d+(?:\s*,\s*\d+)*)\](?![^<]*<\/code>)/g, (m, group: string) => {
      const nums = group.split(",").map((x) => parseInt(x.trim(), 10)).filter((x) => x >= 1 && x <= n);
      if (!nums.length) return m;
      return nums.map((x) => `<button type="button" class="cite" data-cite="${x}" aria-label="Source ${x}">${x}</button>`).join("");
    });
  }
  return DOMPurify.sanitize(html, { ADD_ATTR: ["target", "data-cite", "aria-hidden"], FORBID_TAGS: ["img", "style", "form", "input"] });
}
