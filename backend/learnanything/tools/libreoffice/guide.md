# LibreOffice guide

## Overview
LibreOffice converts office files without opening a window. You choose only the target format by choosing the template. Use it to read a student's slides or Word notes as a source (`toText`, `toPdf`), or to hand a document back in another format.

## Action convert
Converts one uploaded or earlier document. Give `document` as `{"upload": "slides.pptx"}` or a file reference from an earlier job. Kinds: pptx ppt docx doc odt odp ods xlsx xls rtf txt. A cold start takes 2 to 5 seconds.

## Template toPdf
Output `document.pdf`.

## Template toDocx
Output `document.docx`. Spreadsheets and slides become poor Word files; use it for text documents.

## Template toText
Output `document.txt`, and the first 20000 characters in `result.text`. Slides give the text of every slide.

## Mistakes
1. Asking for a kind it cannot read (pdf, images): use Tesseract or the PDF reader.
2. Expecting exact layout: fonts may be substituted.
3. Password protected files fail.
4. Converting huge decks: the job stops after the time limit.
