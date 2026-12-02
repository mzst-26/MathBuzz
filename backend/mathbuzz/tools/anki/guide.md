# Anki export guide

## Overview
Anki is a spaced repetition flashcard program. This tool does NOT need Anki: it writes a deck file (`deck.apkg`)
that the student opens in Anki (double click it) or imports into AnkiDroid or AnkiWeb. You never write card HTML
or code. You choose one template, fill its JSON params, and our code builds the cards, escapes the text and writes
the file. A copy of the cards as `cards.json` is saved next to the deck so the app can show a preview.
Good cards are small: one fact or one idea per card, a clear question on the front, a short answer on the back
(under 25 words). The student should be able to answer from memory, not recognise. Never put a long paragraph on
a card; split it. Make 5 to 40 cards for a section, never more than 200 at once.
Every template needs `deckName` (the deck shown in Anki, e.g. `Cell biology`) and `moduleId` (a short id of the
module, letters, digits, `_` and `-`, e.g. `cellbio`). Use the same `moduleId` and card text again later and Anki
UPDATES the cards instead of adding duplicates. `tags` (0 to 5 short words, no spaces) are added to every card.
Text is plain: no HTML, no markdown. A new line is written `\n`. Maths goes only in the `formula` template.
Pictures and sounds are never pasted in: they are file references made by an earlier tool run. A reference is
`{"artifact": "<64 character hash of the job>", "name": "diagram.png"}`, or for an uploaded file
`{"upload": "<file name>"}`. Use the hash and file name exactly as the earlier job returned them.

## Action export
Makes one deck from one template. Pick the template whose "Use" matches the content: facts (`basic`), words
(`basicReversed`, `audioVocab`), key sentences (`cloze`), formulas (`formula`), diagrams (`imageOcclusionLite`),
code (`codeOutput`), history (`dateEvent`), derivations (`workedStep`), the student's own mistakes
(`misconception`), ear training (`musicInterval`), or content that already exists in a module section
(`keyIdeas`, `sectionChecks`, `glossary`). Two cards in one deck may not have the same question; the call is
refused with the repeated text.

## Template basic
A question on the front and the answer on the back. Params: `cards` 1 to 200 of `{front, back, source}`; `source`
is optional (the unit or section the fact came from). Good: front `What does the nucleus contain?`, back
`The cell's DNA.` Bad: front `Photosynthesis` (not a question), a back with three paragraphs.

## Template basicReversed
One note makes two cards: term to meaning and meaning to term. Params: `cards` of `{term, meaning, source}`. Use it
for vocabulary, symbols and name pairs. Good: `{"term": "le pain", "meaning": "bread"}`. Bad: a meaning that is a
definition of 40 words (the reverse card then asks for a whole definition).

## Template cloze
A sentence with hidden words. Params: `cards` of `{text, extra}`. In `text` mark every hidden answer as
`[[answer]]` or `[[answer::hint]]`; each marker becomes its own card (c1, c2, ...). Good:
`Plants make [[glucose::a sugar]] from [[carbon dioxide]] and water.` Bad: no markers (refused), hiding a whole
sentence, hiding words that can be guessed from grammar. Do not use curly braces; we add them.

## Template formula
Name asks for the formula, and the formula asks for what it means. Params: `cards` of `{name, formula, meaning,
units}`. `formula` is LaTeX WITHOUT dollar signs, for example `E_k = \frac{1}{2} m v^2`. Only common maths macros
are allowed (`\frac \sqrt \cdot \times \sum \int \pi \theta \Delta \vec \hat`, Greek letters, `\left \right`,
matrices); `$`, `%`, `#` and commands like `\input` or `\def` are refused. `units` is optional text. Bad: `$E=mc^2$`
(dollar signs), a formula with a sentence inside it.

## Template imageOcclusionLite
Label a diagram: a coloured box hides one label on the front, a green outline shows where it is on the back. Params:
`title` (shown on the card), `image` (a file reference to a PNG, JPG or SVG from an earlier job, for example a
Graphviz diagram), `regions` 1 to 20 of `{label, x, y, w, h, hint}`. x, y, w, h are whole numbers in percent of the
picture: x and y are the top left corner, w and h the width and height; x + w and y + h must not pass 100. Good:
`{"label": "Nucleus", "x": 40, "y": 35, "w": 20, "h": 15}`. Bad: boxes in pixels, a box off the picture.
You can only place boxes if you know where the labels are in the picture; if you do not, ask the student or use `basic`.

## Template audioVocab
Listening and reading cards for languages. Params: `cards` of `{word, meaning, audio, ipa, example}`. `audio` is a
reference to a sound file (`.wav`, `.mp3`, `.ogg`, `.m4a`, `.flac`) that the app made earlier, for example with its
text to speech; this tool never makes sound itself. `ipa` and `example` are optional. Bad: an audio reference you
invented (the call is refused when the file is not found).

## Template codeOutput
Predict what the code prints. Params: `language` (`Python`, `MATLAB`...), `cards` of `{code, output, explanation}`.
Code is up to 800 characters with real new lines (`\n`), shown in a monospace block. Good: three lines of a loop
and the printed number. Bad: code that needs files or random numbers, output that depends on the machine.

## Template dateEvent
History cards, both directions: the event asks for the date and the date asks for the event. Params: `cards` of
`{event, date, significance}`. `date` is text so `c. 1066` or `1939 to 1945` is fine. Good significance: one
sentence on why it matters.

## Template workedStep
Show a worked solution up to some step and ask for the next one. Params: `cards` of `{problem, previous, next,
reason}` (the reason is on the back). Make one card per step of the solution so the whole method is practised. Good:
`previous` `3x + 2 = 11`, `next` `3x = 9`, `reason` `Subtract 2 from both sides`.

## Template misconception
Cards from mistakes the student really made (take them from the tutor's memory of misconceptions). Params: `cards`
of `{wrong, whyWrong, correct}`. The front shows the wrong claim and asks the student to fix it. Write `wrong` as
the student believed it, `whyWrong` in one sentence, `correct` as the right idea. Be kind in `whyWrong`.

## Template musicInterval
Ear training. Params: `cards` of `{interval, audio, notation}`. `audio` is a reference to a sound file made earlier
(a rendered MIDI as WAV); `notation` is an optional reference to a picture of the two notes (a LilyPond SVG or PNG).
Good: `{"interval": "Perfect fifth", "audio": {...}}`.

## Template keyIdeas
Cards from the key ideas of ONE module section. Params: `sectionTitle`, `ideas` 1 to 40 of `{question, answer,
example}`. You write the question for each key idea; the answer is the idea in the student's words from the
section. The section title is shown as the source line and the example is added to the answer. Good question:
`What does Newton's first law say?` Bad: a question that repeats the section title only.

## Template sectionChecks
Cards from the check questions of ONE section. Params: `sectionTitle`, `checks` 1 to 40 of `{question, kind,
answer, options, explanation}`. `kind` is `short`, `truefalse` or `choice`. A `choice` check needs 2 to 6
`options` and `answer` must be exactly one of them; the options are listed on the front. The explanation goes on
the back. Do not include the section's marking answers for assessed coursework.

## Template glossary
A glossary as cards. Params: `direction` (`both` makes term to definition and definition to term, `forward` only the
first), `source` (optional), `terms` 1 to 200 of `{term, definition}`. Keep each definition under 30 words.

## Mistakes
1. Writing HTML, markdown or code in a field: only plain text is accepted.
2. Long answers: one idea per card, split the rest.
3. Repeating a question in one deck: the call is refused.
4. Changing `moduleId` between exports: Anki then sees new cards and the student gets duplicates.
5. Inventing a file reference for audio or an image: use only references returned by earlier jobs.
6. Dollar signs in a formula, or maths in any template other than `formula`.
7. Cloze text without `[[` markers, or markers that are not closed.
8. Making cards from assessed coursework answers: cards must teach the method and the facts, never a model answer.
