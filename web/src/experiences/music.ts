// Note names, chord shapes and intervals shared by the music widgets.
export const NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

export const CHORDS: Record<string, number[]> = {
  major: [0, 4, 7], minor: [0, 3, 7], diminished: [0, 3, 6], augmented: [0, 4, 8],
  sus2: [0, 2, 7], sus4: [0, 5, 7], dominant7: [0, 4, 7, 10], major7: [0, 4, 7, 11], minor7: [0, 3, 7, 10],
};

export const INTERVALS = ["unison", "minor 2nd", "major 2nd", "minor 3rd", "major 3rd", "perfect 4th", "tritone",
  "perfect 5th", "minor 6th", "major 6th", "minor 7th", "major 7th", "octave"];

/** MIDI number of a note name such as "C4" or "F#3" (C4 = 60). */
export function midiOf(name: string): number {
  const m = /^([A-G]#?)(\d)$/.exec(name);
  if (!m) return 60;
  return NOTES.indexOf(m[1]) + (Number(m[2]) + 1) * 12;
}

export function nameOf(midi: number): string {
  return `${NOTES[((midi % 12) + 12) % 12]}${Math.floor(midi / 12) - 1}`;
}

export function freqOf(midi: number): number {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

export const isBlack = (midi: number) => NOTES[((midi % 12) + 12) % 12].includes("#");

/** The MIDI notes of a chord on a root name ("C") in octave 4. */
export function chordNotes(root: string, quality: string): number[] {
  const base = midiOf(`${root}4`);
  return (CHORDS[quality] ?? CHORDS.major).map((s) => base + s);
}

/** Open-string notes (MIDI, low string first) of the common fretted instruments. */
export const TUNINGS: Record<string, { name: string; strings: number[] }> = {
  guitar: { name: "Guitar", strings: [40, 45, 50, 55, 59, 64] },
  bass: { name: "Bass", strings: [28, 33, 38, 43] },
  ukulele: { name: "Ukulele", strings: [67, 60, 64, 69] },
};

/** Common open chord shapes on a guitar: fret per string, low to high, -1 for a muted string. */
export const GUITAR_SHAPES: Record<string, number[]> = {
  C: [-1, 3, 2, 0, 1, 0], G: [3, 2, 0, 0, 0, 3], D: [-1, -1, 0, 2, 3, 2], A: [-1, 0, 2, 2, 2, 0],
  E: [0, 2, 2, 1, 0, 0], Am: [-1, 0, 2, 2, 1, 0], Em: [0, 2, 2, 0, 0, 0], Dm: [-1, -1, 0, 2, 3, 1],
};

/** The staff position of a note: steps above the bottom line of the treble clef (E4 = 0). */
export function staffStep(midi: number): { step: number; sharp: boolean } {
  const name = NOTES[((midi % 12) + 12) % 12];
  const letters = ["C", "D", "E", "F", "G", "A", "B"];
  const letter = name[0];
  const octave = Math.floor(midi / 12) - 1;
  const diatonic = octave * 7 + letters.indexOf(letter);
  return { step: diatonic - (4 * 7 + 2), sharp: name.includes("#") };
}
