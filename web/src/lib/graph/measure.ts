//measuring label text with the real page font (and the display preset spacing) through a hidden probe element;
//falls back to the estimate when the browser gives no size (jsdom, or before the page is laid out)
import { estimateWidth, type Measure } from "./text";

let probe: HTMLSpanElement | null = null;

function getProbe(): HTMLSpanElement | null {
  if (typeof document === "undefined" || !document.body) {
    return null;
  }
  if (probe && probe.isConnected) {
    return probe;
  }
  probe = document.createElement("span");
  probe.className = "vlab vprobe";
  probe.setAttribute("aria-hidden", "true");
  probe.style.position = "absolute";
  probe.style.left = "-10000px";
  probe.style.top = "0";
  probe.style.visibility = "hidden";
  probe.style.whiteSpace = "pre";
  probe.style.fontFamily = "var(--f-ui)";
  document.body.appendChild(probe);
  return probe;
}

//a measure function with its own cache; make a new one when fonts or the display preset change
export function domMeasure(): Measure {
  const cache = new Map<string, number>();
  return function measure(text: string, px: number, bold: boolean): number {
    const key = `${px}|${bold ? 1 : 0}|${text}`;
    const hit = cache.get(key);
    if (hit !== undefined) {
      return hit;
    }
    const p = getProbe();
    let w = 0;
    if (p) {
      p.style.fontSize = `${px}px`;
      p.style.fontWeight = bold ? "700" : "500";
      p.textContent = text;
      w = p.getBoundingClientRect().width;
    }
    if (!(w > 0)) {
      w = estimateWidth(text, px, bold);
    } else {
      //one px of room for subpixel rounding between the probe and the real label
      w = Math.ceil(w) + 1;
    }
    cache.set(key, w);
    return w;
  };
}

//the display preset text factor (css --ck on the root element)
export function readCk(): number {
  if (typeof document === "undefined") {
    return 1;
  }
  const raw = getComputedStyle(document.documentElement).getPropertyValue("--ck");
  const v = parseFloat(raw);
  if (!Number.isFinite(v) || v <= 0) {
    return 1;
  }
  return v;
}
