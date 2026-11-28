/* The kit's only way onto the page: SVG markup from diagram.js svg() (every text already escaped there) is parsed as
   XML, walked against an allow-list of elements, attributes and style values, and imported node by node.
   No innerHTML of kit or model strings, no scripts, no event handlers, no external references.
   Modelled on the Study Hub's HubVideoPack.importSvg (site/assets/js/video/pack.js). */
const SVGNS = "http://www.w3.org/2000/svg";
const TAGS = new Set(["svg", "g", "path", "rect", "line", "circle", "ellipse", "polyline", "polygon", "text", "tspan", "title", "defs",
  "linearGradient", "radialGradient", "stop", "clipPath", "mask", "filter", "feGaussianBlur", "feOffset", "feBlend", "feColorMatrix",
  "feFlood", "feComposite", "use", "foreignObject"]);
const ATTRS = new Set(["id", "d", "cx", "cy", "r", "rx", "ry", "x", "y", "width", "height", "x1", "y1", "x2", "y2", "fx", "fy", "points", "fill",
  "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray", "opacity", "fill-opacity",
  "stroke-opacity", "fill-rule", "clip-rule", "transform", "offset", "stop-color", "stop-opacity", "gradientUnits", "gradientTransform",
  "spreadMethod", "clip-path", "mask", "filter", "href", "filterUnits", "color-interpolation-filters", "in", "in2", "result",
  "stdDeviation", "dx", "dy", "mode", "operator", "k1", "k2", "k3", "k4", "values", "type", "flood-color", "flood-opacity", "maskUnits",
  "maskContentUnits", "clipPathUnits", "viewBox", "xmlns", "role", "aria-label", "aria-hidden", "font-size", "font-weight", "font-family",
  "text-anchor", "color", "overflow", "preserveAspectRatio", "data-i", "data-tex", "style", "focusable"]);
const VALUE = /^[\w\s.,#%()+\-:;/'"!]*$/;
const STYLE_PROP = /^(fill|stroke|stroke-width|color|font-family|opacity|mask-type|color-interpolation-filters)$/;

function cleanStyle(v: string): string | null {
  const out: string[] = [];
  for (const part of v.split(";")) {
    const m = /^\s*([a-z-]+)\s*:\s*(.+?)\s*$/.exec(part);
    if (!m) continue;
    const [, prop, val] = m;
    if (!STYLE_PROP.test(prop) || /url\(|expression|@import|\\|javascript:/i.test(val)) continue;
    out.push(`${prop}:${val}`);
  }
  return out.length ? out.join(";") : null;
}

function cleanNode(src: Element, doc: Document): Element | null {
  if (src.namespaceURI !== SVGNS || !TAGS.has(src.localName)) return null;
  const el = doc.createElementNS(SVGNS, src.localName);
  for (const a of Array.from(src.attributes)) {
    const name = a.name, v = a.value;
    if (!ATTRS.has(name) || /^on/i.test(name) || v.length > 20000) continue;
    if (name === "xmlns") continue;
    if (name === "style") { const s = cleanStyle(v); if (s) el.setAttribute("style", s); continue; }
    if (!VALUE.test(v) && name !== "aria-label") continue;
    if (name === "href" && !v.startsWith("#")) continue;
    if (/url\(/.test(v) && /url\((?!#)/.test(v)) continue;
    if (/javascript:/i.test(v)) continue;
    el.setAttribute(name, v);
  }
  if (src.localName === "foreignObject") return el;   // placeholders only: never imported with content (SceneView fills them)
  for (const c of Array.from(src.childNodes)) {
    if (c.nodeType === 3) el.appendChild(doc.createTextNode(c.textContent ?? ""));
    else if (c.nodeType === 1) { const k = cleanNode(c as Element, doc); if (k) el.appendChild(k); }
  }
  return el;
}

/** SVG markup → a clean <svg> element for this document, or null when it does not parse. */
export function importSvg(markup: string, doc: Document = document): SVGSVGElement | null {
  const parsed = new DOMParser().parseFromString(markup, "image/svg+xml");
  const root = parsed.documentElement;
  if (!root || root.localName !== "svg" || parsed.getElementsByTagName("parsererror").length) return null;
  return cleanNode(root, doc) as SVGSVGElement | null;
}
