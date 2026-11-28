// Mermaid renderer: our code writes the source (mermaidSource.ts), Mermaid draws it with securityLevel strict, and the
// SVG is cleaned with DOMPurify before it reaches the page.
import DOMPurify from "dompurify";
import { useEffect, useRef, useState } from "react";
import { mermaidSource } from "./mermaidSource";
import type { RendererProps } from "./types";

let counter = 0;
let ready: Promise<typeof import("mermaid").default> | null = null;

// Mermaid, loaded and set up once
function loadMermaid() {
  if (!ready) {
    ready = import("mermaid").then((m) => {
      const dark = typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches;
      m.default.initialize({
        startOnLoad: false, securityLevel: "strict", theme: dark ? "dark" : "default",
        htmlLabels: false, flowchart: { htmlLabels: false }, fontFamily: "inherit",
      });
      return m.default;
    });
  }
  return ready;
}

export default function MermaidView({ spec }: RendererProps) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  const source = mermaidSource(spec);

  useEffect(() => {
    let live = true;
    const el = host.current;
    if (!el || !source) {
      setError(source ? "" : "Unknown diagram kind.");
      return;
    }
    counter += 1;
    const id = `la-mmd-${counter}`;
    loadMermaid()
      .then((mermaid) => mermaid.render(id, source))
      .then(({ svg }) => {
        if (!live) {
          return;
        }
        // the svg comes from Mermaid, never from the model; it is still cleaned before use
        const clean = DOMPurify.sanitize(svg, { USE_PROFILES: { svg: true, svgFilters: true } });
        el.innerHTML = clean;
        setError("");
      })
      .catch(() => live && setError("This diagram could not be drawn."));
    return () => {
      live = false;
    };
  }, [source]);

  return (
    <>
      <div ref={host} className="la-br-mermaid" role="img" aria-label={`${String(spec.kind ?? "diagram")} diagram`} />
      {error ? <p className="la-br-error" role="alert">{error}</p> : null}
    </>
  );
}
