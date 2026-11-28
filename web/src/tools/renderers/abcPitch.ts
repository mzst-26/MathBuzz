// Pitches for the abcjs renderer: parsing, spelling by letter, key signatures and ABC note text with accidentals.

export interface Pitch {
  letter: number;
  acc: number;
  octave: number;
}

// A sound to play: midi notes, start and length in quarter notes
export interface NoteEvent {
  midi: number[];
  start: number;
  length: number;
}

export interface Score {
  abc: string;
  events: NoteEvent[];
  tempo: number;
}

const LETTERS = "CDEFGAB";
export const NATURAL = [0, 2, 4, 5, 7, 9, 11];
const ACC_TEXT: Record<string, number> = { "": 0, "#": 1, "##": 2, b: -1, bb: -2 };
const ABC_ACC: Record<number, string> = { [-2]: "__", [-1]: "_", 0: "=", 1: "^", 2: "^^" };

// A pitch from text such as C4, F#3 or Bb4, or null
export function parsePitch(text: string): Pitch | null {
  const m = /^([A-G])(##|bb|#|b)?([1-7])$/.exec(text);
  if (!m) {
    return null;
  }
  return { letter: LETTERS.indexOf(m[1]), acc: ACC_TEXT[m[2] ?? ""], octave: Number(m[3]) };
}

export function midiOf(p: Pitch): number {
  return 12 * (p.octave + 1) + NATURAL[p.letter] + p.acc;
}

// The pitch a number of letter steps and semitones above a pitch, spelled by letter
export function above(p: Pitch, steps: number, semitones: number): Pitch {
  const total = p.letter + steps;
  const letter = ((total % 7) + 7) % 7;
  const octave = p.octave + Math.floor(total / 7);
  const target = midiOf(p) + semitones;
  const natural = 12 * (octave + 1) + NATURAL[letter];
  return { letter, acc: target - natural, octave };
}

export function pitchName(p: Pitch): string {
  const acc = p.acc > 0 ? "#".repeat(p.acc) : "b".repeat(-p.acc);
  return `${LETTERS[p.letter]}${acc}${p.octave}`;
}

// The ABC letter and octave marks of a pitch, without accidental
function abcBody(p: Pitch): string {
  const letter = LETTERS[p.letter];
  if (p.octave >= 5) {
    return letter.toLowerCase() + "'".repeat(p.octave - 5);
  }
  return letter + ",".repeat(Math.max(0, 4 - p.octave));
}

// Writes notes with accidentals that respect the key signature and the accidentals earlier in the bar
export class Writer {
  key: number[];
  state: Map<string, number> = new Map();

  constructor(key: number[]) {
    this.key = key;
  }

  bar() {
    this.state.clear();
  }

  note(p: Pitch): string {
    const slot = `${p.letter}:${p.octave}`;
    const current = this.state.has(slot) ? (this.state.get(slot) as number) : this.key[p.letter];
    let mark = "";
    if (current !== p.acc) {
      mark = ABC_ACC[p.acc] ?? "";
      this.state.set(slot, p.acc);
    }
    return mark + abcBody(p);
  }
}

const SHARP_ORDER = [3, 0, 4, 1, 5, 2, 6];
const FLAT_ORDER = [6, 2, 5, 1, 4, 0, 3];
export const KEY_SIGNATURES: Record<string, number> = {
  C: 0, G: 1, D: 2, A: 3, E: 4, B: 5, "F#": 6, Gb: -6, Db: -5, Ab: -4, Eb: -3, Bb: -2, F: -1,
  Am: 0, Em: 1, Bm: 2, "F#m": 3, "C#m": 4, "G#m": 5, Ebm: -6, Bbm: -5, Fm: -4, Cm: -3, Gm: -2, Dm: -1,
};
const RELATIVE: Record<string, string> = {
  C: "Am", G: "Em", D: "Bm", A: "F#m", E: "C#m", B: "G#m", "F#": "D#m", Gb: "Ebm", Db: "Bbm", Ab: "Fm", Eb: "Cm",
  Bb: "Gm", F: "Dm", Am: "C", Em: "G", Bm: "D", "F#m": "A", "C#m": "E", "G#m": "B", Ebm: "Gb", Bbm: "Db", Fm: "Ab",
  Cm: "Eb", Gm: "Bb", Dm: "F",
};

// The accidental of each letter in a key
export function keyAccidentals(key: string): number[] {
  const count = KEY_SIGNATURES[key] ?? 0;
  const acc = [0, 0, 0, 0, 0, 0, 0];
  const order = count >= 0 ? SHARP_ORDER : FLAT_ORDER;
  for (let i = 0; i < Math.abs(count); i++) {
    acc[order[i]] = count >= 0 ? 1 : -1;
  }
  return acc;
}

// Long names of keys: G becomes G major, Em becomes E minor
export function keyName(key: string): string {
  return key.endsWith("m") ? `${key.slice(0, -1)} minor` : `${key} major`;
}

export function relativeKey(key: string): string {
  return RELATIVE[key] ?? "";
}

