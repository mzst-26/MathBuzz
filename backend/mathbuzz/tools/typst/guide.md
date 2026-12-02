# Typst guide

## Overview
Typst typesets PDFs. You never write Typst code: choose a template and fill JSON. Values are data, never parsed as markup. Only `formula` fields use Typst MATH syntax (not LaTeX): `E_k = 1/2 m v^2`, `sum_(i=1)^n i`, `sqrt(x)`, Greek by name (`alpha`, `pi`). Forbidden in formulas: `#`, quotes, backslash, dollar, backtick, and more than 300 characters. Text fields are plain.

## Action render
Makes one PDF from one template. Choose by purpose: `formulaCard`, `workedExample`, `vocabSheet`, `conceptGrid`, `examCover`.

## Template formulaCard
Params: `name`, `formula` (Typst math), `symbols` 1 to 10 of `{sym, meaning, unit}`. Good: `{"sym": "m", "meaning": "mass", "unit": "kg"}`. Bad: `sym` with a whole phrase.

## Template workedExample
Params: `title`, `problem`, `steps` of `{line, reason}`, `fadeFrom` (steps from this number, counting from 0, are blank; 10 shows all). Lines are plain text, so write `3x = 9`.

## Template vocabSheet
Params: `title`, `columns` 1 to 3, `entries` 1 to 60 of `{word, ipa, gloss, example}`. `ipa` is written without slashes.

## Template conceptGrid
Params: `title`, `columns` 2 to 5 names, `rows` 1 to 12 of `{name, cells}`; each row needs one cell per column.

## Template examCover
Params: `title`, `minutes`, `marks`, `instructions` up to 8 short lines.

## Mistakes
1. Writing LaTeX (`\frac`) in a formula: write `a/b`.
2. A `#` in any formula: refused.
3. Rows of a grid with a different cell count from the columns.
4. Long paragraphs: these layouts are for short items.
