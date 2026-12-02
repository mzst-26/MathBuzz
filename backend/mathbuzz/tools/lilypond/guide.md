# LilyPond guide

## Overview
LilyPond writes sheet music. You never write LilyPond code: fill the JSON of one template and our code writes the score. Notes use LilyPond names: `c d e f g a b`, sharps with `is` (`fis`), flats with `es` (`bes`, `ees`), octave marks `'` up and `,` down (`c'` is middle C), then a length: `1` whole, `2` half, `4` quarter, `8` eighth, `16`; a dot after makes it longer (`4.`); `r4` is a rest. Example: `c'4 d'8 e'8 g'2`. The characters `#`, `$`, backslash, quotes and braces are refused everywhere.

## Action engrave
Engraves one score from one template. Output: `score.svg` (the picture), `score.mid` (to listen) and `score.ly` (the source, for the student to open in LilyPond). It takes a few seconds.

## Template scale
Params: `tonic` (`c d e f g a b bes ees aes des fis cis`), `mode`, `clef`, `direction`. Good: D major `{"tonic": "d", "mode": "major"}`. The key signature is drawn.

## Template chordProgression
Params: `tonic`, `progression` 2 to 16 of `I ii iii IV V vi viio V7`, `showNumerals`. Major keys only. Good: `["I", "vi", "IV", "V"]`.

## Template rhythmPattern
Params: `time`, `bars`, `durations` (lengths from `1 2 4 8 16 2. 4. 8.` and rests `r1 r2 r4 r8`). They must fill the bars exactly: in 4/4 two bars need 8 quarter beats. Good: `["4","4","2","8","8","8","8","2"]`.

## Template melodyFromNotes
Params: `notes` 1 to 64 tokens like `c'4`, `fis'8.`, `r4`; `tonic` and `mode` set the key signature only. Bars are not checked, so count them yourself. Bad: `C4`, `c#4`, `c'`.

## Template cadences
Params: `tonic`, `cadence`: perfect V to I, plagal IV to I, imperfect I to V, interrupted V to vi. Chord names are shown under the chords.

## Mistakes
1. Writing `C4` or `c#4`: use lower case and `cis4`.
2. Forgetting the length: `c'` alone is refused, write `c'4`.
3. A rhythm whose lengths do not fill the bars: refused with the total.
4. Putting LilyPond commands (backslash) in a field: refused.
5. Minor chord progressions: only major keys are supported for chords and cadences.
