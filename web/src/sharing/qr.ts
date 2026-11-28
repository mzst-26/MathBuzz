// A small QR code encoder written for this app so the share link code is made on this machine, no library and no
// network. Byte mode, error correction level M, versions 1 to 10 (up to 213 bytes), the 8 masks with the standard
// penalty rules. Checked against a reference encoder in __tests__/qr.test.ts.

// version -> [ec codewords per block, blocks in group 1, data codewords per block in group 1, blocks in group 2, data
// codewords per block in group 2] for level M
const EC_M: Record<number, [number, number, number, number, number]> = {
  1: [10, 1, 16, 0, 0], 2: [16, 1, 28, 0, 0], 3: [26, 1, 44, 0, 0], 4: [18, 2, 32, 0, 0], 5: [24, 2, 43, 0, 0],
  6: [16, 4, 27, 0, 0], 7: [18, 4, 31, 0, 0], 8: [22, 2, 38, 2, 39], 9: [22, 3, 36, 2, 37], 10: [26, 4, 43, 1, 44],
};
const ALIGN: Record<number, number[]> = {
  1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46],
  10: [6, 28, 50],
};
export const MAX_BYTES = 213;

// GF(256) tables for Reed-Solomon, primitive polynomial 0x11d
const EXP = new Array<number>(512);
const LOG = new Array<number>(256);
(() => {
  let x = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = x;
    LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
})();

const gfMul = (a: number, b: number) => (a === 0 || b === 0 ? 0 : EXP[LOG[a] + LOG[b]]);

function generator(degree: number): number[] {
  let poly = [1];
  for (let i = 0; i < degree; i++) {
    const next = new Array<number>(poly.length + 1).fill(0);
    for (let j = 0; j < poly.length; j++) {
      next[j] ^= poly[j];
      next[j + 1] ^= gfMul(poly[j], EXP[i]);
    }
    poly = next;
  }
  return poly;
}

function reedSolomon(data: number[], degree: number): number[] {
  const gen = generator(degree);
  const rest = new Array<number>(degree).fill(0);
  for (const byte of data) {
    const factor = byte ^ rest[0];
    rest.shift();
    rest.push(0);
    for (let i = 0; i < degree; i++) rest[i] ^= gfMul(gen[i + 1], factor);
  }
  return rest;
}

function dataCapacity(v: number): number {
  const [, b1, d1, b2, d2] = EC_M[v];
  return b1 * d1 + b2 * d2;
}

function pickVersion(length: number): number {
  for (let v = 1; v <= 10; v++) {
    const countBits = v < 10 ? 8 : 16;
    if (4 + countBits + 8 * length <= 8 * dataCapacity(v)) return v;
  }
  throw new Error(`This text is too long for a QR code here (${length} bytes, the most is ${MAX_BYTES})`);
}

function dataCodewords(bytes: number[], v: number): number[] {
  const bits: number[] = [];
  const push = (value: number, count: number) => { for (let i = count - 1; i >= 0; i--) bits.push((value >> i) & 1); };
  push(0b0100, 4);
  push(bytes.length, v < 10 ? 8 : 16);
  for (const b of bytes) push(b, 8);
  const total = dataCapacity(v) * 8;
  push(0, Math.min(4, total - bits.length));
  while (bits.length % 8) bits.push(0);
  const words: number[] = [];
  for (let i = 0; i < bits.length; i += 8) {
    let w = 0;
    for (let j = 0; j < 8; j++) w = (w << 1) | bits[i + j];
    words.push(w);
  }
  for (let pad = 0xec; words.length < dataCapacity(v); pad = pad === 0xec ? 0x11 : 0xec) words.push(pad);
  return words;
}

function interleave(words: number[], v: number): number[] {
  const [ecLen, b1, d1, b2, d2] = EC_M[v];
  const blocks: number[][] = [];
  let at = 0;
  for (let i = 0; i < b1 + b2; i++) {
    const size = i < b1 ? d1 : d2;
    blocks.push(words.slice(at, at + size));
    at += size;
  }
  const ecs = blocks.map((b) => reedSolomon(b, ecLen));
  const out: number[] = [];
  const longest = Math.max(d1, d2);
  for (let i = 0; i < longest; i++) for (const b of blocks) if (i < b.length) out.push(b[i]);
  for (let i = 0; i < ecLen; i++) for (const e of ecs) out.push(e[i]);
  return out;
}

type Grid = boolean[][];

function bch(value: number, poly: number, polyBits: number): number {
  let r = value << (polyBits - 1);
  const top = (x: number) => 31 - Math.clz32(x);
  while (r !== 0 && top(r) >= polyBits - 1) r ^= poly << (top(r) - (polyBits - 1));
  return r;
}

function formatBits(mask: number): number {
  const data = (0b00 << 3) | mask; // level M is 00
  return (((data << 10) | bch(data, 0x537, 11)) ^ 0x5412);
}

function versionBits(v: number): number {
  return (v << 12) | bch(v, 0x1f25, 13);
}

function maskTest(mask: number, r: number, c: number): boolean {
  switch (mask) {
    case 0: return (r + c) % 2 === 0;
    case 1: return r % 2 === 0;
    case 2: return c % 3 === 0;
    case 3: return (r + c) % 3 === 0;
    case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
    case 5: return ((r * c) % 2) + ((r * c) % 3) === 0;
    case 6: return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
    default: return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
  }
}

// the matrix with every function pattern drawn, and a map of which modules are function modules
function basePattern(v: number): { grid: Grid; fixed: Grid } {
  const n = 17 + 4 * v;
  const grid: Grid = Array.from({ length: n }, () => new Array<boolean>(n).fill(false));
  const fixed: Grid = Array.from({ length: n }, () => new Array<boolean>(n).fill(false));
  const set = (r: number, c: number, dark: boolean) => {
    if (r < 0 || c < 0 || r >= n || c >= n) return;
    grid[r][c] = dark;
    fixed[r][c] = true;
  };
  const finder = (r0: number, c0: number) => {
    for (let dr = -1; dr <= 7; dr++) {
      for (let dc = -1; dc <= 7; dc++) {
        const ring = Math.max(Math.abs(dr - 3), Math.abs(dc - 3));
        set(r0 + dr, c0 + dc, ring !== 2 && ring !== 4 && dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6);
      }
    }
  };
  finder(0, 0); finder(0, n - 7); finder(n - 7, 0);
  for (let i = 8; i < n - 8; i++) { set(6, i, i % 2 === 0); set(i, 6, i % 2 === 0); }
  const pos = ALIGN[v];
  for (const r of pos) {
    for (const c of pos) {
      if ((r < 9 && c < 9) || (r < 9 && c > n - 10) || (r > n - 10 && c < 9)) continue;
      for (let dr = -2; dr <= 2; dr++) for (let dc = -2; dc <= 2; dc++) set(r + dr, c + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1);
    }
  }
  set(n - 8, 8, true); // the dark module
  for (let i = 0; i < 9; i++) { fixed[8][i] = true; fixed[i][8] = true; }
  for (let i = 0; i < 8; i++) { fixed[8][n - 1 - i] = true; fixed[n - 1 - i][8] = true; }
  if (v >= 7) {
    const bitsV = versionBits(v);
    for (let i = 0; i < 18; i++) {
      const dark = ((bitsV >> i) & 1) === 1;
      const a = Math.floor(i / 3);
      const b = (i % 3) + n - 11;
      set(a, b, dark);
      set(b, a, dark);
    }
  }
  return { grid, fixed };
}

function placeData(grid: Grid, fixed: Grid, codewords: number[]): void {
  const n = grid.length;
  const bits: boolean[] = [];
  for (const w of codewords) for (let i = 7; i >= 0; i--) bits.push(((w >> i) & 1) === 1);
  let at = 0;
  let upward = true;
  for (let right = n - 1; right >= 1; right -= 2) {
    if (right === 6) right = 5;
    for (let step = 0; step < n; step++) {
      const r = upward ? n - 1 - step : step;
      for (let k = 0; k < 2; k++) {
        const c = right - k;
        if (fixed[r][c]) continue;
        grid[r][c] = at < bits.length ? bits[at] : false;
        at++;
      }
    }
    upward = !upward;
  }
}

function writeFormat(grid: Grid, mask: number): void {
  const n = grid.length;
  const bitsF = formatBits(mask);
  for (let i = 0; i < 15; i++) {
    const dark = ((bitsF >> i) & 1) === 1;
    if (i < 6) grid[i][8] = dark;
    else if (i < 8) grid[i + 1][8] = dark;
    else grid[n - 15 + i][8] = dark;
    if (i < 8) grid[8][n - 1 - i] = dark;
    else if (i < 9) grid[8][15 - i] = dark;
    else grid[8][15 - i - 1] = dark;
  }
  grid[n - 8][8] = true;
}

function penalty(g: Grid): number {
  const n = g.length;
  let score = 0;
  for (let pass = 0; pass < 2; pass++) {
    for (let a = 0; a < n; a++) {
      let run = 1;
      for (let b = 1; b < n; b++) {
        const cur = pass === 0 ? g[a][b] : g[b][a];
        const prev = pass === 0 ? g[a][b - 1] : g[b - 1][a];
        if (cur === prev) { run++; if (run === 5) score += 3; else if (run > 5) score += 1; } else run = 1;
      }
    }
  }
  for (let r = 0; r < n - 1; r++) for (let c = 0; c < n - 1; c++) {
    const x = g[r][c];
    if (x === g[r][c + 1] && x === g[r + 1][c] && x === g[r + 1][c + 1]) score += 3;
  }
  const pat1 = [true, false, true, true, true, false, true, false, false, false, false];
  const pat2 = [false, false, false, false, true, false, true, true, true, false, true];
  for (let pass = 0; pass < 2; pass++) {
    for (let a = 0; a < n; a++) {
      for (let b = 0; b <= n - 11; b++) {
        let m1 = true;
        let m2 = true;
        for (let k = 0; k < 11; k++) {
          const cell = pass === 0 ? g[a][b + k] : g[b + k][a];
          if (cell !== pat1[k]) m1 = false;
          if (cell !== pat2[k]) m2 = false;
        }
        if (m1) score += 40;
        if (m2) score += 40;
      }
    }
  }
  let dark = 0;
  for (const row of g) for (const x of row) if (x) dark++;
  score += Math.floor(Math.abs((dark * 100) / (n * n) - 50) / 5) * 10;
  return score;
}

/** The QR code of a text as a grid of modules (true is dark), without the quiet zone. forceMask (0 to 7) is for tests. */
export function makeQr(text: string, forceMask?: number): boolean[][] {
  const bytes = Array.from(new TextEncoder().encode(text));
  const v = pickVersion(bytes.length);
  const codewords = interleave(dataCodewords(bytes, v), v);
  const { grid, fixed } = basePattern(v);
  placeData(grid, fixed, codewords);
  let best: Grid | null = null;
  let bestScore = Infinity;
  for (let mask = 0; mask < 8; mask++) {
    if (forceMask !== undefined && mask !== forceMask) continue;
    const trial = grid.map((row) => row.slice());
    for (let r = 0; r < trial.length; r++) for (let c = 0; c < trial.length; c++) {
      if (!fixed[r][c] && maskTest(mask, r, c)) trial[r][c] = !trial[r][c];
    }
    writeFormat(trial, mask);
    const s = penalty(trial);
    if (s < bestScore) { bestScore = s; best = trial; }
  }
  return best as Grid;
}

/** An SVG string of the QR code with a four module quiet zone, drawn as one path so it stays small. */
export function qrSvg(text: string, scale = 4): string {
  const g = makeQr(text);
  const n = g.length + 8;
  let d = "";
  for (let r = 0; r < g.length; r++) {
    for (let c = 0; c < g.length; c++) if (g[r][c]) d += `M${c + 4} ${r + 4}h1v1h-1z`;
  }
  const size = n * scale;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${n} ${n}" width="${size}" height="${size}" ` +
    `shape-rendering="crispEdges" role="img"><rect width="${n}" height="${n}" fill="#fff"/><path d="${d}" fill="#000"/></svg>`;
}
