// Music theory for the abcjs renderer: scales, intervals, chords and melodies as ABC text with the note events our
// own small synth plays. Only our code writes ABC; the spec gives enum values and note tokens.
import { above, keyAccidentals, keyName, KEY_SIGNATURES, midiOf, parsePitch, pitchName, relativeKey, Writer, type NoteEvent, type Pitch, type Score } from "./abcPitch";
import { listOf, numberOf, textOf } from "./types";

export { above, keyAccidentals, keyName, KEY_SIGNATURES, midiOf, parsePitch, pitchName, relativeKey, type NoteEvent, type Pitch, type Score };

type Item = Record<string, unknown>;

// Duration tokens in quarter notes and as ABC lengths with L:1/8
const QUARTERS: Record<string, number> = { w: 4, h: 2, q: 1, e: 0.5, s: 0.25, dh: 3, dq: 1.5, de: 0.75 };
const ABC_LENGTH: Record<string, string> = { w: "8", h: "4", q: "2", e: "", s: "/", dh: "6", dq: "3", de: "3/" };
const BAR_QUARTERS: Record<string, number> = { "2/4": 2, "3/4": 3, "4/4": 4, "6/8": 3, "3/8": 1.5, "12/8": 6 };

const CLEFS = ["treble", "bass", "alto", "tenor"];

function clefOf(spec: Item): string {
  const c = textOf(spec.clef, "treble");
  return CLEFS.includes(c) ? c : "treble";
}

function tempoOf(spec: Item): number {
  return Math.max(40, Math.min(200, Math.round(numberOf(spec.tempo, 90))));
}

// The head of an ABC tune
function header(spec: Item, key: string, meter: string, extra: string[] = []): string[] {
  return ["X:1", `M:${meter}`, "L:1/8", `Q:1/4=${tempoOf(spec)}`, ...extra, `K:${key} clef=${clefOf(spec)}`];
}

// A melody or dictation: note tokens such as F#4/q or r/h, bar lines added by the time signature
export function melodyScore(spec: Item): Score {
  const key = textOf(spec.key, "C") in KEY_SIGNATURES ? textOf(spec.key, "C") : "C";
  const time = textOf(spec.time, "4/4") in BAR_QUARTERS ? textOf(spec.time, "4/4") : "4/4";
  const writer = new Writer(keyAccidentals(key));
  const bar = BAR_QUARTERS[time];
  const events: NoteEvent[] = [];
  const parts: string[] = [];
  let used = 0;
  let clock = 0;
  for (const token of listOf<string>(spec.notes)) {
    const [pitchText, dur] = textOf(token).split("/");
    const length = QUARTERS[dur];
    if (length === undefined) {
      continue;
    }
    if (pitchText === "r") {
      parts.push("z" + ABC_LENGTH[dur]);
    } else {
      const p = parsePitch(pitchText);
      if (!p) {
        continue;
      }
      parts.push(writer.note(p) + ABC_LENGTH[dur]);
      events.push({ midi: [midiOf(p)], start: clock, length });
    }
    clock += length;
    used += length;
    if (used >= bar - 1e-6) {
      parts.push("|");
      writer.bar();
      used = 0;
    }
  }
  if (parts[parts.length - 1] === "|") {
    parts[parts.length - 1] = "|]";
  } else {
    parts.push("|]");
  }
  const abc = [...header(spec, key, time), parts.join(" ")].join("\n");
  return { abc, events, tempo: tempoOf(spec) };
}

// A rhythm on one line, with a count in of clicks before it
export function rhythmScore(spec: Item): Score {
  const time = textOf(spec.time, "4/4") in BAR_QUARTERS ? textOf(spec.time, "4/4") : "4/4";
  const bar = BAR_QUARTERS[time];
  const events: NoteEvent[] = [];
  const parts: string[] = [];
  const beat = time.endsWith("/8") ? 1.5 : 1;
  let clock = 0;
  if (spec.countIn !== false) {
    for (let t = 0; t < bar - 1e-6; t += beat) {
      events.push({ midi: [84], start: clock, length: 0.2 });
      clock += beat;
    }
  }
  let used = 0;
  for (const token of listOf<string>(spec.beats)) {
    const text = textOf(token);
    const rest = text.startsWith("r");
    const dur = rest ? text.slice(1) : text;
    const length = QUARTERS[dur];
    if (length === undefined) {
      continue;
    }
    parts.push((rest ? "z" : "B") + ABC_LENGTH[dur]);
    if (!rest) {
      events.push({ midi: [76], start: clock, length: Math.min(length, 0.5) });
    }
    clock += length;
    used += length;
    if (used >= bar - 1e-6) {
      parts.push("|");
      used = 0;
    }
  }
  parts.push("|]");
  const abc = ["X:1", `M:${time}`, "L:1/8", `Q:1/4=${tempoOf(spec)}`, "K:C clef=perc stafflines=1", parts.join(" ")].join("\n");
  return { abc, events, tempo: tempoOf(spec) };
}

const MODES: Record<string, [number[], number[]]> = {
  major: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 4, 5, 7, 9, 11]],
  naturalMinor: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 3, 5, 7, 8, 10]],
  harmonicMinor: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 3, 5, 7, 8, 11]],
  melodicMinor: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 3, 5, 7, 9, 11]],
  dorian: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 3, 5, 7, 9, 10]],
  phrygian: [[0, 1, 2, 3, 4, 5, 6], [0, 1, 3, 5, 7, 8, 10]],
  lydian: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 4, 6, 7, 9, 11]],
  mixolydian: [[0, 1, 2, 3, 4, 5, 6], [0, 2, 4, 5, 7, 9, 10]],
  locrian: [[0, 1, 2, 3, 4, 5, 6], [0, 1, 3, 5, 6, 8, 10]],
  majorPentatonic: [[0, 1, 2, 4, 5], [0, 2, 4, 7, 9]],
  minorPentatonic: [[0, 2, 3, 4, 6], [0, 3, 5, 7, 10]],
  blues: [[0, 2, 3, 3, 4, 6], [0, 3, 5, 6, 7, 10]],
  chromatic: [[0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 6], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]],
};

// The octave a tonic starts in for a clef
function startOctave(clef: string): number {
  return clef === "bass" || clef === "tenor" ? 3 : 4;
}

const STEP_NAMES: Record<number, string> = { 1: "S", 2: "T", 3: "3S" };

// The pitches of one octave of a scale going up, plus the top tonic
function scalePitches(tonic: Pitch, mode: string, octaves: number): Pitch[] {
  const [steps, semis] = MODES[mode] ?? MODES.major;
  const out: Pitch[] = [];
  for (let o = 0; o < octaves; o++) {
    for (let i = 0; i < steps.length; i++) {
      out.push(above(tonic, steps[i] + 7 * o, semis[i] + 12 * o));
    }
  }
  out.push(above(tonic, 7 * octaves, 12 * octaves));
  return out;
}

// Pitches written one after another as quarter notes with no meter, optional text under or over each
function sequenceScore(spec: Item, groups: { pitches: Pitch[]; text?: string; above?: boolean; length?: number }[], barEach = false): Score {
  const writer = new Writer([0, 0, 0, 0, 0, 0, 0]);
  const parts: string[] = [];
  const events: NoteEvent[] = [];
  let clock = 0;
  for (const g of groups) {
    const length = g.length ?? 1;
    const abcLen = String(length * 2);
    const notes = g.pitches.map((p) => writer.note(p));
    const body = notes.length > 1 ? `[${notes.join("")}]${abcLen}` : `${notes[0]}${abcLen}`;
    const text = g.text ? `"${g.above ? "^" : "_"}${g.text}"` : "";
    parts.push(text + body);
    events.push({ midi: g.pitches.map(midiOf), start: clock, length });
    clock += length;
    if (barEach) {
      parts.push("|");
      writer.bar();
    }
  }
  if (parts[parts.length - 1] === "|") {
    parts.pop();
  }
  parts.push("|]");
  return { abc: [...header(spec, "C", "none"), parts.join(" ")].join("\n"), events, tempo: tempoOf(spec) };
}

export function scaleScore(spec: Item): Score {
  const clef = clefOf(spec);
  const tonic = parsePitch(textOf(spec.tonic, "C") + startOctave(clef)) ?? { letter: 0, acc: 0, octave: 4 };
  const mode = textOf(spec.mode, "major");
  const octaves = numberOf(spec.octaves, 1) === 2 ? 2 : 1;
  const upward = scalePitches(tonic, mode, octaves);
  let downward = [...upward].reverse();
  if (mode === "melodicMinor") {
    downward = scalePitches(tonic, "naturalMinor", octaves).reverse();
  }
  const direction = textOf(spec.direction, "upDown");
  let line = upward;
  if (direction === "down") {
    line = downward;
  } else if (direction === "upDown") {
    line = [...upward, ...downward.slice(1)];
  }
  const groups = line.map((p, i) => {
    const gap = i > 0 ? Math.abs(midiOf(p) - midiOf(line[i - 1])) : 0;
    const text = spec.showSteps !== false && i > 0 ? STEP_NAMES[gap] : undefined;
    return { pitches: [p], text };
  });
  return sequenceScore(spec, groups);
}

export const INTERVALS: Record<string, [number, number, string]> = {
  P1: [0, 0, "Unison"], m2: [1, 1, "Minor 2nd"], M2: [1, 2, "Major 2nd"], m3: [2, 3, "Minor 3rd"], M3: [2, 4, "Major 3rd"],
  P4: [3, 5, "Perfect 4th"], A4: [3, 6, "Augmented 4th"], d5: [4, 6, "Diminished 5th"], P5: [4, 7, "Perfect 5th"],
  m6: [5, 8, "Minor 6th"], M6: [5, 9, "Major 6th"], m7: [6, 10, "Minor 7th"], M7: [6, 11, "Major 7th"], P8: [7, 12, "Octave"],
};

// Each interval as one item: its pitches and its name
export function intervalItems(spec: Item): { pitches: Pitch[]; name: string }[] {
  const root = parsePitch(textOf(spec.root, "C4")) ?? { letter: 0, acc: 0, octave: 4 };
  const items: { pitches: Pitch[]; name: string }[] = [];
  for (const code of listOf<string>(spec.intervals)) {
    const known = INTERVALS[code];
    if (known) {
      items.push({ pitches: [root, above(root, known[0], known[1])], name: known[2] });
    }
  }
  return items;
}

export function intervalScore(spec: Item): Score {
  const groups: { pitches: Pitch[]; text?: string; above?: boolean; length?: number }[] = [];
  for (const item of intervalItems(spec)) {
    const name = spec.showNames === false ? undefined : item.name;
    if (spec.harmonic === true) {
      groups.push({ pitches: item.pitches, text: name, length: 2 });
    } else {
      groups.push({ pitches: [item.pitches[0]], text: name, length: 1 });
      groups.push({ pitches: [item.pitches[1]], length: 1 });
    }
  }
  return barred(sequenceScore(spec, groups), spec.harmonic === true ? 1 : 2);
}

// Bar lines after every n notes of a sequence score, so pairs read as pairs
function barred(score: Score, every: number): Score {
  const lines = score.abc.split("\n");
  const body = lines.pop() ?? "";
  const notes = body.replace(/\s*\|\]$/, "").split(" ");
  const out: string[] = [];
  for (let i = 0; i < notes.length; i++) {
    out.push(notes[i]);
    if ((i + 1) % every === 0 && i < notes.length - 1) {
      out.push("|");
    }
  }
  out.push("|]");
  return { ...score, abc: [...lines, out.join(" ")].join("\n") };
}

export const QUALITIES: Record<string, [number[], number[], string]> = {
  maj: [[0, 2, 4], [0, 4, 7], "Major"], min: [[0, 2, 4], [0, 3, 7], "Minor"], dim: [[0, 2, 4], [0, 3, 6], "Diminished"],
  aug: [[0, 2, 4], [0, 4, 8], "Augmented"], dom7: [[0, 2, 4, 6], [0, 4, 7, 10], "Dominant 7th"],
  maj7: [[0, 2, 4, 6], [0, 4, 7, 11], "Major 7th"], min7: [[0, 2, 4, 6], [0, 3, 7, 10], "Minor 7th"],
  halfDim7: [[0, 2, 4, 6], [0, 3, 6, 10], "Half diminished 7th"], dim7: [[0, 2, 4, 6], [0, 3, 6, 9], "Diminished 7th"],
};

export function chordPitches(root: Pitch, quality: string): Pitch[] {
  const [steps, semis] = QUALITIES[quality] ?? QUALITIES.maj;
  return steps.map((s, i) => above(root, s, semis[i]));
}

export function arpeggioScore(spec: Item): Score {
  const root = parsePitch(textOf(spec.root, "C4")) ?? { letter: 0, acc: 0, octave: 4 };
  const base = chordPitches(root, textOf(spec.quality, "maj"));
  let inversion = Math.max(0, Math.min(3, Math.round(numberOf(spec.inversion, 0))));
  if (inversion >= base.length) {
    inversion = 0;
  }
  // an inversion moves the lowest notes up an octave
  const chord = [...base.slice(inversion), ...base.slice(0, inversion).map((p) => ({ ...p, octave: p.octave + 1 }))];
  const octaves = numberOf(spec.octaves, 1) === 2 ? 2 : 1;
  const up: Pitch[] = [];
  for (let o = 0; o < octaves; o++) {
    for (const p of chord) {
      up.push({ ...p, octave: p.octave + o });
    }
  }
  up.push({ ...chord[0], octave: chord[0].octave + octaves });
  const line = textOf(spec.direction) === "up" ? up : [...up, ...[...up].reverse().slice(1)];
  return sequenceScore(spec, line.map((p) => ({ pitches: [p], length: 0.5 })));
}

export function chordQualitiesScore(spec: Item): Score {
  const root = parsePitch(textOf(spec.root, "C4")) ?? { letter: 0, acc: 0, octave: 4 };
  const groups = listOf<string>(spec.qualities)
    .filter((q) => q in QUALITIES)
    .map((q) => ({ pitches: chordPitches(root, q), text: spec.hideNames === true ? undefined : QUALITIES[q][2], above: true, length: 2 }));
  return sequenceScore(spec, groups, true);
}

const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII"];

// One Roman numeral as root degree and chord shape, in a major or minor key
export function numeralChord(tonic: Pitch, minor: boolean, numeral: string): Pitch[] {
  const m = /^(i{1,3}|iv|vi{0,2}|I{1,3}|IV|VI{0,2})(°)?(7)?$/.exec(numeral);
  if (!m) {
    return [];
  }
  const degree = ROMAN.indexOf(m[1].toUpperCase());
  const upper = m[1] === m[1].toUpperCase();
  const scale = minor ? MODES.naturalMinor[1] : MODES.major[1];
  const at = (d: number) => {
    const wrapped = d % 7;
    let semis = scale[wrapped] + 12 * Math.floor(d / 7);
    // V, V7 and vii° in a minor key use the raised leading note of harmonic minor
    if (minor && wrapped === 6 && (degree === 4 || degree === 6)) {
      semis += 1;
    }
    return semis;
  };
  const root = above(tonic, degree, at(degree));
  // the numeral case and ° decide the triad, whatever the scale gives
  const third = above(root, 2, m[2] || !upper ? 3 : 4);
  const fifth = above(root, 4, m[2] ? 6 : 7);
  const notes = [root, third, fifth];
  if (m[3]) {
    let seventh = above(tonic, degree + 6, at(degree + 6));
    if (degree === 4 && upper) {
      seventh = above(root, 6, 10);
    }
    notes.push(seventh);
  }
  return notes;
}

export function progressionScore(spec: Item): Score {
  const minor = textOf(spec.mode) === "minor";
  const tonicText = textOf(spec.tonic, "C");
  const tonic = parsePitch(tonicText + "4") ?? { letter: 0, acc: 0, octave: 4 };
  const key = minor ? `${tonicText}m` : tonicText;
  const keyText = key in KEY_SIGNATURES ? key : "C";
  const accs = keyAccidentals(keyText);
  const top = new Writer(accs);
  const bottom = new Writer(accs);
  const upperParts: string[] = [];
  const lowerParts: string[] = [];
  const events: NoteEvent[] = [];
  const spread = textOf(spec.voicing, "spread") === "spread";
  let clock = 0;
  for (const numeral of listOf<string>(spec.numerals)) {
    const chord = numeralChord(tonic, minor, numeral);
    if (chord.length === 0) {
      continue;
    }
    // keep the chord near middle C: move it down when its root is above G4
    const shift = midiOf(chord[0]) > 67 ? -1 : 0;
    const placed = chord.map((p) => ({ ...p, octave: p.octave + shift }));
    const label = spec.showNumerals === false ? "" : `"_${numeral}"`;
    upperParts.push(`${spread ? "" : label}[${placed.map((p) => top.note(p)).join("")}]8`);
    // the bass sits between A2 and G3 so it stays on the bass stave
    const low = { ...placed[0], octave: 3 };
    const bass = midiOf(low) > 55 ? { ...low, octave: 2 } : low;
    if (spread) {
      lowerParts.push(`${label}${bottom.note(bass)}8`);
    }
    events.push({ midi: [...placed.map(midiOf), ...(spread ? [midiOf(bass)] : [])], start: clock, length: 4 });
    clock += 4;
    top.bar();
    bottom.bar();
  }
  const head = ["X:1", "M:4/4", "L:1/8", `Q:1/4=${tempoOf(spec)}`];
  let abc: string;
  if (spread) {
    abc = [...head, "%%score {RH | LH}", "V:RH clef=treble", "V:LH clef=bass", `K:${keyText}`, "[V:RH] " + upperParts.join(" | ") + " |]",
      "[V:LH] " + lowerParts.join(" | ") + " |]"].join("\n");
  } else {
    abc = [...head, `K:${keyText} clef=treble`, upperParts.join(" | ") + " |]"].join("\n");
  }
  return { abc, events, tempo: tempoOf(spec) };
}

// The text under each note of a clef reading quiz
export function clefScore(spec: Item, showNames: boolean): Score {
  const pitches = listOf<string>(spec.notes).map((n) => parsePitch(textOf(n))).filter((p): p is Pitch => p !== null);
  const groups = pitches.map((p) => ({ pitches: [p], text: showNames ? pitchName(p) : undefined }));
  return sequenceScore(spec, groups, true);
}

// One small stave per key signature
export function keySignatureScores(spec: Item): { key: string; abc: string; name: string }[] {
  const out: { key: string; abc: string; name: string }[] = [];
  for (const key of listOf<string>(spec.keys)) {
    if (!(key in KEY_SIGNATURES)) {
      continue;
    }
    const rel = relativeKey(key);
    const name = spec.showRelative !== false && rel ? `${keyName(key)} / ${keyName(rel)}` : keyName(key);
    out.push({ key, name, abc: ["X:1", "M:none", "L:1/8", `K:${key} clef=${clefOf(spec)}`, "x4 |]"].join("\n") });
  }
  return out;
}

// The score of any note based template; key signatures and hidden items are handled by the component
export function scoreFor(spec: Item): Score | null {
  switch (textOf(spec.kind)) {
    case "scale":
      return scaleScore(spec);
    case "intervals":
      return intervalScore(spec);
    case "progression":
      return progressionScore(spec);
    case "arpeggio":
      return arpeggioScore(spec);
    case "rhythm":
      return rhythmScore(spec);
    case "melody":
      return melodyScore(spec);
    case "chordQualities":
      return chordQualitiesScore(spec);
    case "clefReading":
      return clefScore(spec, spec.hideNames !== true);
    default:
      return null;
  }
}
