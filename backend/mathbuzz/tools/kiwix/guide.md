# Kiwix guide

## Overview
Kiwix serves an offline copy of Wikipedia and similar libraries. The `zim` is a file name in the zim folder of the app data (for example `wikipedia_en_top_2026-01.zim`); if it is missing the call is refused and says where to put it. A small local server is started for each call and stopped after it. Articles are sources: give the title and the library name when you use them, and prefer the student's own course materials first.

## Action search
Searches one ZIM file. Result: `results` of `{title, path, snippet}`. Take a `path` to `readArticle`.

## Action read
Reads one article by its `path` from a search result. Result: `title` and `text` (first 20000 characters). Cite it as an offline encyclopedia article, with the ZIM name.

## Template searchArticles
Params: `zim`, `query` plain words, `count` 1 to 15. Good: `{"zim": "wikipedia_en_top.zim", "query": "cell respiration"}`.

## Template readArticle
Params: `zim`, `path` such as `A/Mitochondrion` (from a search result, letters, digits and `_ ( ) , . % ' -` with at most 4 parts, no part starts with a dot).

## Mistakes
1. A `zim` name that is not downloaded.
2. A `path` invented instead of taken from a search result.
3. Quoting whole articles: summarise and cite.
4. Using it for current events: the ZIM is a snapshot.
