# whisper.cpp guide

## Overview
whisper.cpp recognises speech on the computer, nothing is sent anywhere. Use clips under about a minute. English only models (`.en`) must not be used for other languages. Recognition can be wrong on names, accents and noise: show the text to the student before acting on it. It can invent words on silence. Speaking practice compares the words the student said with the words they were asked to say; say clearly that this is a word match and NOT a pronunciation score, and never claim to judge accent or intonation.

## Action transcribe
Transcribes one recording. `audio` is a file reference (`{"upload": "rec1.webm"}` or a file from an earlier job). `language` is a two letter code or `auto`. `model` is a Whisper size that is installed (`base.en` for English voice questions, `small` for other languages). Result: `text`, `segments` (start and end seconds), `language`.

## Template shortClip
Params: `audio`, `language`, `model`. Good: `{"audio": {"upload": "rec1.webm"}, "language": "auto", "model": "small"}`.

## Template speakingPractice
Params: `audio`, `language`, `model`, `expectedText` (the sentence they were asked to say). The result adds `wordMatch` with `ratio` and the `missed` words. Tell the student which words were not recognised and ask them to try again; do not rate their pronunciation.

## Mistakes
1. Using an `.en` model for another language.
2. A model that is not downloaded: the call is refused and tells where to put it.
3. Telling the student their pronunciation is good or bad: only the words matched are known.
4. Long recordings: split them.
