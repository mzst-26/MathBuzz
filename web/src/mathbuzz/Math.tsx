// Text with $…$ maths, rendered by KaTeX (same options as lib/markdown.ts: no trust, no throw).
import katex from "katex";
import { useMemo } from "react";
import { repairTex } from "../lib/markdown";

export function renderMixed(src: string): string {
  const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return src.split(/(\$\$[^$]+\$\$|\$[^$]+\$)/g).map((part) => {
    const dm = part.startsWith("$$") && part.length > 4;
    if (!dm && !(part.startsWith("$") && part.length > 2)) return esc(part);
    const tex = repairTex(dm ? part.slice(2, -2) : part.slice(1, -1));
    try { return katex.renderToString(tex, { displayMode: dm, throwOnError: false, trust: false, strict: "ignore", maxExpand: 500, maxSize: 10, output: "html" }); }
    catch { return `<code>${esc(tex)}</code>`; }
  }).join("");
}

export function M({ tex, className }: { tex: string; className?: string }) {
  const html = useMemo(() => renderMixed(tex), [tex]);
  return <span className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}
