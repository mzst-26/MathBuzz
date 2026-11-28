// Sentence splitting for the voices, the same rules as backend/learnanything/voices/text.py (both test suites check
// the same examples). Ported from the Study Hub's kokoro.mjs `sentences`.

const ABBREV = /\b(?:e\.g|i\.e|vs|etc|Dr|Mr|Mrs|Ms|Fig|Eq|Eqs|cf|No|approx)\.$/i;
const SPLIT = /(?<=[.!?…]["”’)\]]*)\s+(?=[A-Z0-9"“(«])/;
const ONLY_PUNCT = /^[.!?…\s]+$/;
const CLAUSE_MARKS = [", ", "; ", ": ", " – ", " — "];

// Where to cut a piece that is too long: a clause boundary, else a space, else the limit
function cutPoint(piece: string, max: number): number {
  let cut = Math.max(piece.lastIndexOf(", ", max), piece.lastIndexOf("; ", max), piece.lastIndexOf(": ", max));
  if (cut < max / 3) cut = piece.lastIndexOf(" ", max);
  if (cut < 1) cut = max;
  return cut;
}

// Split text into sentences for synthesis. Splits after . ! ? … only when a capital, digit or quote follows, keeps
// abbreviations and decimals together, and breaks long sentences so no chunk is longer than `max` characters.
export function sentences(text: string, max = 220): string[] {
  const s = String(text ?? "").replace(/\s+/g, " ").trim();
  if (!s) return [];
  const out: string[] = [];
  for (let piece of s.split(SPLIT)) {
    piece = piece.trim();
    if (!piece || ONLY_PUNCT.test(piece)) continue;
    const prev = out[out.length - 1];
    if (prev && ABBREV.test(prev)) {
      out[out.length - 1] = prev + " " + piece;
      continue;
    }
    while (piece.length > max) {
      const cut = cutPoint(piece, max);
      out.push(piece.slice(0, cut + 1).trim());
      piece = piece.slice(cut + 1).trim();
    }
    if (piece) out.push(piece);
  }
  return out;
}

// Speech starts after the first chunk is made, so a long first sentence is split at a clause boundary near `max`
export function firstShort(chunks: string[], max = 90): string[] {
  const c = chunks[0];
  if (!c || c.length <= max) return chunks;
  let cut = -1;
  for (const sep of CLAUSE_MARKS) {
    const i = c.lastIndexOf(sep, max);
    if (i > cut) cut = i;
  }
  if (cut < 25) return chunks;
  return [c.slice(0, cut + 1).trim(), c.slice(cut + 1).trim(), ...chunks.slice(1)];
}
