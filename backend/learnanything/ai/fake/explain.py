#fake reply for check my explanation, keyword overlap of the explanation with the step text
import re

from .words import betweenMarkers
from .words import keywords

sentenceSplit = re.compile(r"(?<=[.!?])\s+")
absoluteWords = re.compile(r"\b(always|never)\b")
stepMarker = "STEP TEXT (data):"


#judge an explanation, one that says always or never gets that sentence as wrong
def explainCheck(request):
    return judge(request["user"], request["system"])


#the work of explainCheck on the user and system texts
def judge(user, system=""):
    note = betweenMarkers(user).lower()
    step = ""
    if stepMarker in system:
        step = betweenMarkers(system.split(stepMarker)[-1])
    words = []
    for word in keywords(step, 8):
        if len(word) > 3:
            words.append(word)
    hits = []
    missing = []
    for word in words:
        if word in note:
            hits.append(word)
        else:
            missing.append(word)
    ratio = 0.0
    if words:
        ratio = len(hits) / len(words)
    wrong = ""
    for sentence in sentenceSplit.split(note):
        if absoluteWords.search(sentence):
            wrong = sentence.strip()
            break
    verdict = "partly"
    if wrong or ratio < 0.2:
        verdict = "not yet"
    elif ratio >= 0.5:
        verdict = "correct"
    missingText = ""
    if verdict != "correct":
        missingText = ", ".join(missing)[:80]
    return {"offtopic": not hits and len(note) > 20, "right": ", ".join(hits[:3]), "missing": missingText,
            "wrong": wrong[:120], "verdict": verdict, "tip": "Say why it is true, not only what it says."}


#the replies of this file by schema title
responders = {"ExplainCheck": explainCheck}
