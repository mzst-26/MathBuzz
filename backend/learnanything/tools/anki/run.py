#anki run file, a worker process builds the deck with genanki, the model never writes card html
import hashlib
import json
import os
import sys

from learnanything.tools.runkit import dataDirOf
from learnanything.tools.runkit import loadModule
from learnanything.tools.runkit import refProblems
from learnanything.tools.runkit import resolveRef
from learnanything.tools.runkit import stageRef
from learnanything.tools.safety import latexProblems

here = os.path.dirname(os.path.abspath(__file__))
templatesDir = os.path.join(here, "templates")
#media a card may use, pictures and sounds
mediaKinds = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".wav", ".mp3", ".ogg", ".m4a", ".flac")


#the template module of a template id, loaded once
def templateModule(templateId):
    path = os.path.join(templatesDir, templateId + ".py")
    return loadModule(path, f"learnanything.tools.plugins.anki_{templateId}")


#the media references of a call, empty for templates without media
def mediaRefs(module, params):
    finder = getattr(module, "refs", None)
    if finder is None:
        return []
    return finder(params)


#problems the schema cannot see, repeated cards, bad markers, formulas and missing files
def check(call, params):
    module = templateModule(call["template"])
    problems = []
    finder = getattr(module, "problems", None)
    if finder is not None:
        problems.extend(finder(params))
    seen = []
    for key in module.keys(params):
        if key in seen:
            problems.append("two cards have the same question: " + str(key)[:50])
        seen.append(key)
    formulas = getattr(module, "formulas", None)
    if formulas is not None:
        for latex in formulas(params):
            problems.extend(latexProblems(latex))
    for ref in mediaRefs(module, params):
        problems.extend(refProblems(ref, call, "a media file", mediaKinds))
    found = []
    for problem in problems:
        if problem not in found:
            found.append(problem)
    return found


#copy every referenced file into the work folder under a name from its content, and write media.json
def stageMedia(module, params, call, workDir):
    dataDir = dataDirOf(call)
    folder = os.path.join(workDir, "media")
    media = {}
    for ref in mediaRefs(module, params):
        source = resolveRef(ref, dataDir)
        if not source:
            return None
        with open(source, "rb") as f:
            digest = hashlib.sha1(f.read()).hexdigest()[:10]
        staged = stageRef(ref, dataDir, folder, "la-" + digest)
        media[json.dumps(ref, sort_keys=True)] = staged
    with open(os.path.join(workDir, "media.json"), "w", encoding="utf-8") as f:
        json.dump(media, f)
    return media


#the worker command
def buildCommand(call, params, workDir):
    module = templateModule(call["template"])
    media = stageMedia(module, params, call, workDir)
    if media is None:
        return None
    worker = os.path.join(here, "worker.py")
    paramsPath = os.path.join(workDir, "params.json")
    return [sys.executable, "-I", worker, paramsPath, os.path.join(templatesDir, call["template"] + ".py"),
            os.path.join(workDir, "out")]


#the package, the json copy of the notes and the summary
def collect(workDir):
    out = os.path.join(workDir, "out")
    deck = os.path.join(out, "deck.apkg")
    if not os.path.exists(deck):
        return {"files": [], "result": None, "error": "Anki made no deck."}
    result = None
    resultPath = os.path.join(out, "result.json")
    if os.path.exists(resultPath):
        with open(resultPath, encoding="utf-8") as f:
            result = json.load(f)
    files = [deck]
    cardsPath = os.path.join(out, "cards.json")
    if os.path.exists(cardsPath):
        files.append(cardsPath)
    return {"files": files, "result": result}
