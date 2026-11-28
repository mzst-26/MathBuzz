//measuring and wrapping label text so boxes can be sized to their words

//width of text in px at a font size, bold or not
export type Measure = (text: string, px: number, bold: boolean) => number;

export interface FitOptions {
  maxWidth: number;
  px: number;
  minPx: number;
  maxLines: number;
  bold: boolean;
  measure: Measure;
  lineHeight?: number;
}

export interface Fitted {
  lines: string[];
  px: number;
  width: number;
  height: number;
  lineHeight: number;
}

//rough advance widths of Inter in em, kept on the generous side so an estimate never underflows
function charEm(ch: string): number {
  if (ch === " ") {
    return 0.28;
  }
  if (/[MWmw@%]/.test(ch)) {
    return 0.86;
  }
  if (/[A-Z]/.test(ch)) {
    return 0.68;
  }
  if (/[0-9#&=+×÷→←≈≤≥Σ]/.test(ch)) {
    return 0.62;
  }
  if (/[iljtfr.,:;'|!()[\]-]/.test(ch)) {
    return 0.34;
  }
  return 0.56;
}

//a font free width estimate, used in tests and whenever the browser cannot measure
export function estimateWidth(text: string, px: number, bold: boolean): number {
  let em = 0;
  for (const ch of String(text)) {
    em += charEm(ch);
  }
  const weight = bold ? 1.07 : 1;
  return em * px * weight;
}

//split one word into pieces that each fit the width
function breakWord(word: string, maxWidth: number, px: number, bold: boolean, measure: Measure): string[] {
  const out: string[] = [];
  let cur = "";
  for (const ch of word) {
    const next = cur + ch;
    if (cur && measure(next, px, bold) > maxWidth) {
      out.push(cur);
      cur = ch;
    } else {
      cur = next;
    }
  }
  if (cur) {
    out.push(cur);
  }
  return out;
}

interface Wrapped {
  lines: string[];
  broke: boolean;
}

//wrap at spaces (and after hyphens when a word is too long), never wider than maxWidth
export function wrapWords(text: string, maxWidth: number, px: number, bold: boolean, measure: Measure): string[] {
  return wrapInfo(text, maxWidth, px, bold, measure).lines;
}

function wrapInfo(text: string, maxWidth: number, px: number, bold: boolean, measure: Measure): Wrapped {
  const words = String(text).split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = "";
  let broke = false;
  for (const word of words) {
    let pieces = [word];
    if (measure(word, px, bold) > maxWidth) {
      //try the hyphen points first, then single characters
      const parts = word.split(/(?<=-)/);
      pieces = [];
      for (const part of parts) {
        if (measure(part, px, bold) > maxWidth) {
          broke = true;
          pieces.push(...breakWord(part, maxWidth, px, bold, measure));
        } else {
          pieces.push(part);
        }
      }
    }
    for (let i = 0; i < pieces.length; i++) {
      const piece = pieces[i];
      const glue = cur && !cur.endsWith("-") ? " " : "";
      const joined = i > 0 ? cur + piece : cur + glue + piece;
      if (!cur) {
        cur = piece;
      } else if (measure(joined, px, bold) <= maxWidth) {
        cur = joined;
      } else {
        lines.push(cur);
        cur = piece;
      }
    }
  }
  if (cur) {
    lines.push(cur);
  }
  return { lines, broke };
}

function widest(lines: string[], px: number, bold: boolean, measure: Measure): number {
  let w = 0;
  for (const l of lines) {
    w = Math.max(w, measure(l, px, bold));
  }
  return w;
}

//the largest font size that keeps the text within maxLines lines; at the smallest size it may take more lines but
//it is never wider than maxWidth
export function fitText(text: string, o: FitOptions): Fitted {
  const lh = o.lineHeight ?? 1.2;
  const top = Math.max(o.minPx, Math.round(o.px));
  for (let px = top; px >= o.minPx; px--) {
    const wrapped = wrapInfo(text, o.maxWidth, px, o.bold, o.measure);
    const lines = wrapped.lines;
    if (lines.length <= o.maxLines && !wrapped.broke) {
      const lineHeight = Math.ceil(px * lh);
      return { lines, px, width: widest(lines, px, o.bold, o.measure), height: lines.length * lineHeight, lineHeight };
    }
  }
  const px = o.minPx;
  const lines = wrapWords(text, o.maxWidth, px, o.bold, o.measure);
  const lineHeight = Math.ceil(px * lh);
  return { lines, px, width: widest(lines, px, o.bold, o.measure), height: lines.length * lineHeight, lineHeight };
}

//plain text has nothing the markdown or maths renderer would change, so it can be drawn line by line
export function isPlainLabel(text: string): boolean {
  return !/[$*_`\\[\]<>&]/.test(text);
}
