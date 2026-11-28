# abcjs guide

## Overview
abcjs draws sheet music in the student's browser and plays it with a small built in synth. It is bundled with the
app and appears at once. You never write ABC notation or code. You choose one template and fill its params as JSON;
our code builds the notation, spells every note in the key, adds bar lines and makes the play button.

Pitch and note names used by every template:
- A **pitch** is a letter A to G, an optional accidental and an octave number 1 to 7: `C4` is middle C, `A4` is
  the A above it (440 Hz), `F#3`, `Bb4`, `C##5`, `Ebb4`. Use `#` for sharp and `b` for flat, never the symbols
  ♯ or ♭ and never lower case letters.
- A **note** in a melody is a pitch or `r` (a rest), a slash and a duration: `C4/q`, `F#4/e`, `r/h`.
- **Durations:** `w` whole note (semibreve), `h` half (minim), `q` quarter (crotchet), `e` eighth (quaver), `s`
  sixteenth (semiquaver), `dh` dotted half, `dq` dotted quarter, `de` dotted eighth. A rhythm beat is a duration with
  an optional `r` for a rest: `q`, `rq`, `dq`.
- Every bar must be filled exactly by whole notes: a note may not cross a bar line. In 4/4 a bar is `q q q q`, `h h`,
  `dq e h` and so on. The call is refused with the note number when a note crosses a bar.
- **Keys** for melodies are `C`, `G`, `D`, `A`, `E`, `B`, `F#`, `Gb`, `Db`, `Ab`, `Eb`, `Bb`, `F` (major) and the same
  letters with `m` for minor (`Am`, `F#m`, `Ebm`). Accidentals that are in the key signature are added by our code;
  write the sounding pitch (in D major write `F#4`, not `F4`).
- **Tonics** for scales and chords: `C`, `C#`, `Db`, `D`, `Eb`, `E`, `F`, `F#`, `Gb`, `G`, `Ab`, `A`, `Bb`, `B`.
- `tempo` is quarter notes per minute, 40 to 200. 60 to 100 suits students.
- `clef` is `treble`, `bass`, `alto` or `tenor`. Choose the clef that fits the pitches: bass clef for notes around
  C3 and lower.

## Action score
Shows one short score with a play button. Pick the template whose "Use" line matches the request:

| Request sounds like | Template |
|---|---|
| show or play a scale or mode | scale |
| what is a major third, name these intervals | intervals |
| test my ear on intervals | intervalEarTraining |
| a chord progression, Roman numerals, harmony | chordProgression |
| what does a perfect or interrupted cadence sound like | cadence |
| a broken chord, inversions | arpeggio |
| practise clapping or reading rhythms | rhythmDrill |
| show this tune, a motif, sight reading | melody |
| a melody to write down by ear | dictation |
| practise reading notes on a clef | clefReading |
| key signatures, sharps and flats, circle of fifths | keySignatures |
| major, minor, diminished, augmented, sevenths | chordQualities |

Keep it short: a student reads and hears one idea at a time. Two to eight bars is right for a melody.

## Template scale
Use for scales and modes. `tonic` (see the list above), `mode`: `major`, `naturalMinor`, `harmonicMinor`,
`melodicMinor` (rising form going up, natural minor coming down), `dorian`, `phrygian`, `lydian`, `mixolydian`,
`locrian`, `majorPentatonic`, `minorPentatonic`, `blues` or `chromatic`. `octaves` 1 or 2, `direction` `up`, `down`
or `upDown`. `showSteps` writes T and S (tone and semitone, and 3S for the augmented second) under the notes.
Good: `{"tonic": "D", "mode": "harmonicMinor"}`. Bad: `{"tonic": "d", "mode": "minor"}` (lower case tonic, and
`minor` is not a mode name: say which minor).

## Template intervals
Use to show and name intervals above one root. `root` is a pitch (`C4`). `intervals`: 1 to 12 of `P1`, `m2`, `M2`,
`m3`, `M3`, `P4`, `A4`, `d5`, `P5`, `m6`, `M6`, `m7`, `M7`, `P8` (m minor, M major, P perfect, A augmented, d
diminished). `harmonic`: true plays both notes together, false one after the other. `showNames` writes the interval
name above each pair. The root must be in octave 6 or lower.
Good: all intervals of the C major scale from C4. Bad: `["3rd", "fifth"]` (use the codes).

## Template intervalEarTraining
Use for aural tests. Same params as intervals without `showNames`: the notation and names are hidden; the student
plays each interval, writes an answer, then presses Reveal. Mix easy and hard intervals; 4 to 8 items is enough.
Good: `{"root": "D4", "intervals": ["P5", "m3", "M6", "P4"]}`. Bad: twelve intervals of the same kind.

## Template chordProgression
Use for harmony. `tonic`, `mode` (`major` or `minor`), `progression`: 1 to 16 numerals from `I`, `ii`, `iii`, `IV`,
`V`, `vi`, `vii°`, `V7`, `ii7`, `IV7`, `i`, `ii°`, `III`, `iv`, `v`, `VI`, `VII`, `iv7`. Upper case is a major
chord, lower case minor, ° diminished, 7 adds the seventh. In minor keys `V` and `vii°` use the raised leading
note (harmonic minor). `voicing`: `spread` (bass note below a chord in the treble) or `close` (block chords).
`showNumerals` prints the numerals under the chords.
Good: `I vi ii7 V7 I` in C major; `i iv V i` in A minor. Bad: `["C", "G"]` (letter names are not numerals).

## Template cadence
Use to teach the four cadences. `tonic`, `mode`, `cadence`: `perfect` (V to I), `plagal` (IV to I, the amen),
`imperfect` (ends on V, sounds unfinished) or `interrupted` (V to vi, a surprise). Our code writes a four chord
phrase ending in that cadence and labels it.
Good: one call per cadence so the student can compare them. Bad: asking for a cadence by its American name
("deceptive" is interrupted, "half" is imperfect, "authentic" is perfect).

## Template arpeggio
Use for broken chords. `root` is a pitch, `quality` one of `maj`, `min`, `dim`, `aug`, `dom7`, `maj7`, `min7`,
`halfDim7`, `dim7`. `inversion` 0 (root position) to 3 (third inversion, seventh chords only; for triads 3 is
treated as 0). `octaves` 1 or 2, `direction` `up` or `upDown`.
Good: `{"root": "G3", "quality": "dom7", "octaves": 2}`. Bad: an inversion 3 on a triad.

## Template rhythmDrill
Use for clapping and reading rhythms. `time`: `2/4`, `3/4`, `4/4`, `6/8`, `3/8` or `12/8`. `beats`: 1 to 64 duration
tokens, with `r` in front for a rest (`q`, `e`, `rq`, `dq`). `countIn` plays one bar of clicks first. Fill every bar.
Good in 4/4: `["q", "q", "h", "e", "e", "q", "rq", "q"]`. Bad: `["q", "q", "q", "h"]` in 4/4 (the half note crosses
the bar).

## Template melody
Use to show and play a tune or a motif. `key`, `time`, `notes` (1 to 64 note tokens), `clef`, `tempo`, `title`.
Write famous tunes only from memory you are sure of; when unsure, write a simple original melody instead.
Good: the opening of Ode to Joy in D. Bad: a melody whose notes do not fill the bars.

## Template dictation
Use for melodic dictation. Same params as melody, but the score is hidden until the student reveals it, and only the
play button shows. Keep it short (2 to 4 bars), stepwise with one or two leaps, in an easy key.
Good: `C E G F D B C` in 3/4 ending on a dotted half. Bad: 16 bars of semiquavers.

## Template clefReading
Use for note reading quizzes. `clef`, `notes`: 4 to 16 pitches that suit the clef (treble around C4 to A5, bass
around E2 to C4, alto around D3 to G4, tenor around B2 to E4; a few ledger lines are fine). `hideNames` hides the
names until Reveal.
Good: bass clef notes on lines G B D F A. Bad: treble clef notes in octave 2 (many ledger lines).

## Template keySignatures
Use for key signatures. `keys`: 1 to 8 keys from the key list; each is drawn as its own small stave with its name.
`showRelative` adds the relative minor or major (G major and E minor). `hideNames` turns it into a quiz with Reveal.
Good: the sharp keys in circle of fifths order `G D A E B F#`. Bad: `["G major"]` (write `G`; minor keys end in m).

## Template chordQualities
Use to compare chord types on one root. `root` is a pitch, `qualities`: 1 to 9 of the quality list. Each chord is a
whole note chord with its name (hidden when `hideNames` is true, for an ear test).
Good: `maj min dim aug` on C4 to compare triads. Bad: a root above octave 6.

## Mistakes
- Notes that cross a bar line. Count the bar: in 4/4 the durations must add up to four quarters.
- Writing the pitch without an octave (`C` instead of `C4`) or with symbols (`C♯4`).
- Writing ABC or LilyPond code in any field. Fields take only the tokens described here.
- Forgetting the key: in G major an F is written `F#4`; write the sound you want, our code handles the signature.
- Choosing the wrong clef for the range, which gives many ledger lines.
- Asking for a famous piece you cannot quote exactly. A short original example teaches the same point.
