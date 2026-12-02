# Tesseract OCR guide

## Overview
Tesseract reads printed text. It is weak on handwriting and formulas: say so when confidence is under 70 and ask the student to check the low confidence words. Images must be sharp, about 300 dpi, black on white. Text goes into the lesson as a SOURCE the student uploaded; never claim it came from anywhere else. A missing language pack fails with a message naming the code.

## Action ocr
Reads one image. Give `image` as a file reference (an upload name like `{"upload": "scan1.png"}` or an earlier job file) and `languages` as 1 to 3 Tesseract codes (`eng`, `fra`, `deu`, `spa`, `chi_sim`, `ara`). The result has `text`, `averageConfidence` (0 to 100), `words` and `lowConfidence`, the words to check by eye.

## Template pageText
Page segmentation is automatic (psm 3). Use for a normal scanned page.

## Template singleBlock
Treats the image as one block (psm 6). Better than `pageText` for a cropped paragraph.

## Template sparseText
Sparse text mode (psm 11). Good for labelled diagrams; the order of lines is not reliable.

## Mistakes
1. Handwriting or maths: results are poor, tell the student.
2. Wrong language code: the call fails; use `eng` when unsure.
3. A very small or blurry photo: ask for a better scan.
4. Using more than 3 languages at once: slower and less accurate.
