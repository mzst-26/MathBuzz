# LanguageTool guide

## Overview
LanguageTool is a rule based checker on the computer, nothing is sent out. It finds likely mistakes, not all mistakes, and has false positives on technical words and names. Use it as feedback: point to the issue, say why, and let the student decide. For coursework never rewrite the student's text; list issues by category (spelling, grammar, punctuation, style). `language` is a code such as `en-GB`, `en-US`, `fr`, `de-DE`, `es`.

## Action check
Checks one text up to 5000 characters. Result: `issues` of `{message, category, rule, offset, length, replacements, excerpt}`, `total` and `byCategory`. Explain the top issues in plain words and let the student fix them; do not rewrite their text.

## Template checkText
Params: `text`, `language`, `ignore` (categories to skip: STYLE, TYPOGRAPHY, REDUNDANCY, CASING). Standard level.

## Template checkEssay
Same params as `checkText` but at the picky level, which also flags style and clarity. Expect more issues; show the 5 most useful, grouped by category.

## Mistakes
1. Rewriting the student's essay instead of pointing at issues.
2. Accepting every suggestion: technical terms are often flagged wrongly.
3. Texts over 5000 characters: split them.
4. Wrong language code: the check is poor.
