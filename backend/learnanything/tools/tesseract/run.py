#tesseract run file, one image from an earlier job or an upload is read and the text comes back with word confidence
import csv
import json
import os

from learnanything.tools.runkit import dataDirOf
from learnanything.tools.runkit import refProblems
from learnanything.tools.runkit import stageRef

imageKinds = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif")
#the page segmentation mode of each template
modes = {"pageText": "3", "singleBlock": "6", "sparseText": "11"}


#the image must exist
def check(call, params):
    return refProblems(params["image"], call, "the image", imageKinds)


#stage the image and build the command
def buildCommand(call, params, workDir):
    staged = stageRef(params["image"], dataDirOf(call), workDir, "input")
    if not staged:
        return None
    languages = "+".join(params["languages"])
    page = os.path.join(workDir, "out", "page")
    return ["tesseract", staged, page, "-l", languages, "--psm", modes[call["template"]], "txt", "tsv"]


#the words with their confidence from the tsv file
def readWords(path):
    words = []
    if not os.path.exists(path):
        return words
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            text = (row.get("text") or "").strip()
            try:
                conf = float(row.get("conf", "-1"))
            except ValueError:
                conf = -1.0
            if text and conf >= 0:
                words.append({"text": text, "conf": conf, "left": int(row["left"]), "top": int(row["top"])})
    return words


#the text, the average confidence and the words with low confidence
def collect(workDir):
    out = os.path.join(workDir, "out")
    textPath = os.path.join(out, "page.txt")
    if not os.path.exists(textPath):
        return {"files": [], "result": None, "error": "Tesseract made no text."}
    with open(textPath, encoding="utf-8", errors="replace") as f:
        text = f.read().strip()
    words = readWords(os.path.join(out, "page.tsv"))
    total = 0.0
    low = []
    for word in words:
        total += word["conf"]
        if word["conf"] < 60:
            low.append(word["text"])
    average = 0.0
    if words:
        average = round(total / len(words), 1)
    result = {"text": text, "words": len(words), "averageConfidence": average, "lowConfidence": low[:40]}
    return {"files": [textPath], "result": result}
