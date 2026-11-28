# Obsidian export guide

## Overview
Obsidian is a note app that opens a folder of Markdown files (a vault). This tool does not need Obsidian: it
writes the files. The result is always a zip (`vault.zip`) that the student unzips into a vault, and, when you give
`exportTo`, the same notes are also written into that folder under the app's export folder so the student can open
it at once. You never write file names, front matter or links: you give the content as JSON and our code makes the
notes. Every note gets front matter (`tags`, `aliases`, `module`, `unit`, `created`) and `[[wikilinks]]` between
units, concepts, quizzes and the glossary. Obsidian finds a note by its NAME, so names must be different inside one
call (the call is refused with the repeated name).
Every template has `moduleTitle` (the vault folder, e.g. `Biology 101`). Optional `date` is `YYYY-MM-DD` and goes in
`created`; give it when you know it, leave it out otherwise. Optional `exportTo` is a short relative folder such as
`Biology` or `Uni/Year 3`: letters, digits, spaces, `.`, `_`, `-` and `/` only, at most 4 parts, never `..`,
never an absolute path. Without `exportTo` nothing is written outside the download.
Text is plain Markdown content: a new line is `\n`. Do not write HTML, front matter (`---`) or code fences in
fields; they are neutralised. Pictures are file references from earlier tool jobs
(`{"artifact": "<64 character hash>", "name": "diagram.png"}`), never paths.
Re-exporting the same call gives the same files; the cache skips a repeated identical call, so change a value
(for example the `date`) when the student asks to write the folder again.

## Action export
Makes one vault part from one template. Use `fullVault` for a whole module, or the small templates when only one
kind of note is wanted. Choose by the content you hold: units with sections (`unitNote`, `sectionNotes`),
concepts (`conceptNote`), contents page (`moduleIndex`), concept map (`conceptCanvas`), questions (`quizNote`),
terms (`glossaryNote`), today's review (`dailyReview`), a book or paper (`sourceNote`), mistakes
(`misconceptionLog`), pictures (`artefactEmbeds`).

## Template unitNote
One note for one unit. Params: `unit` = `{title, summary, aliases, concepts, sections}`. `concepts` is a list of
concept names that become `[[links]]`. Each section is `{title, body, keyIdeas, checks}`; key ideas become a "tip"
callout, each check `{question, answer, explanation}` becomes a folded "question" callout. Good: 2 to 6 sections,
2 to 5 key ideas each. Bad: pasting a whole chapter into `body` (keep it under 2000 characters).

## Template sectionNotes
One small note per section with "Part of [[Unit]]" and links to the previous and next section. Params: `unitTitle`,
`sections` 1 to 12 (same shape as in unitNote). Use for atomic notes the student can link to and review one at a time.

## Template conceptNote
One note for one concept. Params: `concept` = `{name, definition, aliases, related, unit, example}`. `related` names
become `[[links]]` even if those notes do not exist yet (Obsidian shows them as unresolved links, which is useful).
Good: a definition in one or two sentences, one concrete example. Bad: a definition that repeats the name.

## Template moduleIndex
The map of content. Params: `description`, `units` 1 to 20 of `{title, summary, sectionTitles}`. Each unit is a link, so
export the unit notes with the same titles.

## Template conceptCanvas
A concept map as a JSON Canvas file (`.canvas`). Params: `name` (file name, default `Concept map`), `nodes` 2 to 60 of
`{id, label, group}` and `edges` 1 to 120 of `{from, to, label}`. Ids are short names with letters, digits, `_` and
`-`. `group` 0 to 6 picks a colour (0 none). Boxes are placed in columns from left to right by how far they are from
the first idea; arrows point left to right. Every edge must join ids defined in nodes. Good edge label: `is made of`,
`causes`. Bad: a label on every edge saying `relates to`.

## Template quizNote
A self test. Params: `unitTitle`, `questions` 1 to 40 of `{question, answer, explanation}`. Each question is a
folded callout, so the answer stays hidden until clicked. Good: short questions the student can answer from memory.
For assessed coursework never include a model answer; use parallel questions.

## Template glossaryNote
Params: `terms` 1 to 200 of `{term, definition, aliases}`. One heading per term, aliases listed under it and in the
front matter. Good definitions are one sentence.

## Template dailyReview
The review list for one day. Params: `date` (required), `items` 1 to 40 of `{note, kind, minutes}`. `note` is the
NAME of a note to link, `kind` is `review`, `practice` or `quiz`. Items become checkboxes `- [ ] [[Note]] (10 min)` in
three groups. Good: 3 to 8 items that add up to 20 to 45 minutes.

## Template sourceNote
Params: `source` = `{title, author, year, kind, url}` (`kind` is book, paper, article, lecture or website; `url` is
optional and must start with https), `quotes` up to 5 short quotes (200 characters each, only from the student's own
copy), `units` names of units that use it. Makes a citation line and a "used in" list.

## Template misconceptionLog
Params: `items` 1 to 40 of `{wrong, correct, why, unit}`. Each item is a red "I thought" callout followed by a green
"Actually" callout. Take the items from mistakes the student made in the tutor; word `wrong` the way the student said it.

## Template artefactEmbeds
Embeds pictures. Params: `unitTitle`, `figures` 1 to 20 of `{image, caption}`. `image` is a file reference
(`png`, `jpg`, `gif`, `svg`, `webp`) from an earlier job, such as a Graphviz diagram. The files are copied into
`attachments` in the vault and shown with `![[file]]`. A reference that is not found refuses the call.

## Template fullVault
A whole module in one call. Params: `description`, `units` 1 to 12 (as in unitNote), `concepts` 0 to 60 (as in
conceptNote), `date` (required). Makes the index, every unit note, every concept note, a `Concept map.canvas` built from
the `related` links, a `Glossary` and a daily review note listing every unit. Every `related` name must be a concept in
the same call. Unit and concept names must all be different. Good: 3 to 8 units, 10 to 30 concepts with 1 to 4 related
each.

## Mistakes
1. Writing front matter, HTML or code fences in a field: they are neutralised and look broken.
2. Two units or concepts with the same name (even in different letter case): the call is refused.
3. Relating a concept to a name that is not one (fullVault only): refused with the name.
4. An `exportTo` that is absolute, has `..`, starts with a dot or has odd characters: refused.
5. Expecting a second identical call to write the folder again: it reuses the earlier result, change a value first.
6. Very long notes: split into sections and concepts, one idea per note.
7. Inventing file references for pictures: use only hashes and names returned by earlier jobs.
