# Pandoc guide

## Overview
Pandoc converts text between document formats. You never write Markdown, Typst or filters: you pick one template and
fill JSON; our code escapes all text (nothing you write can become markup, a link or a command) and runs pandoc with
`--sandbox`. Every template has `title`, `format` (`docx`, `epub`, `html`, `md`, `pdf`; default docx), optional `date`
and `author`. pdf needs Typst; if it is missing the call is refused with the install command. Text is plain; a blank
line starts a new paragraph. Formulas are LaTeX without dollar signs (allowed macros only, 300 characters).
Documents are for study. Never put assessed coursework answers in a document or marking scheme.

## Action export
Makes one document. Choose the template by purpose: `handout`, `revisionSheet`, `flashcardSheet`, `examPaper`, `report`.

## Template handout
Params: `sections` 1 to 15 of `{heading, text, points, formulas}`, `glossary` 0 to 30 of `{term, meaning}`. Good: 3 to 8
sections, bullet points under 20 words. Bad: whole chapters in `text`.

## Template revisionSheet
Params: `topics` 1 to 12 of `{name, facts, formulas}`, `columns` 1 or 2. Use `format` pdf. Good: facts of 10 words or
fewer. Bad: more than 10 facts per topic (it will not fit on 2 pages).

## Template flashcardSheet
Params: `cards` 1 to 60 of `{front, back}`. A two column table to print and cut. Good: short question, short answer.

## Template examPaper
Params: `minutes`, `instructions`, `markScheme` (true adds the answers on a new page), `questions` 1 to 30 of `{text,
marks, space, answer}`; `space` is blank lines for writing. Good: questions on topics the student has studied, written
as parallel examples. Bad: copying a coursework question.

## Template report
Params: `abstract`, `sections` 1 to 12 of `{heading, prompts}`, `references` up to 30. Prompts are questions the student
answers in their own words. Do not write the report text.

## Mistakes
1. Markdown, HTML or dollar signs in fields: they are shown as plain characters.
2. pdf without Typst installed.
3. Asking for an exam paper from assessed coursework.
4. Hundreds of cards in one sheet: keep it under 60.
5. Using `format` md for a student who wants Word: choose docx.
