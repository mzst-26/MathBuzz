#obsidian run file, a worker builds the notes of a template, zips them and may copy them into the export folder
import json
import os
import sys

from learnanything.tools.runkit import dataDirOf
from learnanything.tools.runkit import exportProblems
from learnanything.tools.runkit import exportRootOf
from learnanything.tools.runkit import loadModule
from learnanything.tools.runkit import refProblems
from learnanything.tools.runkit import resolveRef
from learnanything.tools.runkit import stageRef

here = os.path.dirname(os.path.abspath(__file__))
templatesDir = os.path.join(here, "templates")
pictureKinds = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")


#the template module of a template id, loaded once
def templateModule(templateId):
    path = os.path.join(templatesDir, templateId + ".py")
    return loadModule(path, f"learnanything.tools.plugins.obsidian_{templateId}")


#the media references of a call
def mediaRefs(module, params):
    finder = getattr(module, "refs", None)
    if finder is None:
        return []
    return finder(params)


#the problems the schema cannot see, the export path, repeated names, broken links and missing pictures
def check(call, params):
    module = templateModule(call["template"])
    problems = []
    if params.get("exportTo"):
        problems.extend(exportProblems(params["exportTo"], call))
    finder = getattr(module, "problems", None)
    if finder is not None:
        problems.extend(finder(params))
    seen = []
    for name in module.names(params):
        lower = str(name).lower()
        if lower in seen:
            problems.append("two notes would have the same name: " + str(name)[:50])
        seen.append(lower)
    for ref in mediaRefs(module, params):
        problems.extend(refProblems(ref, call, "a picture", pictureKinds))
    return problems


#copy the referenced pictures into the work folder and write media.json
def stageMedia(module, params, call, workDir):
    dataDir = dataDirOf(call)
    folder = os.path.join(workDir, "media")
    media = {}
    count = 0
    for ref in mediaRefs(module, params):
        count += 1
        stem = os.path.basename(resolveRef(ref, dataDir)).split(".")[0][:30]
        staged = stageRef(ref, dataDir, folder, f"figure{count}-" + stem)
        if not staged:
            return None
        media[json.dumps(ref, sort_keys=True)] = staged
    with open(os.path.join(workDir, "media.json"), "w", encoding="utf-8") as f:
        json.dump(media, f)
    return media


#the worker command
def buildCommand(call, params, workDir):
    module = templateModule(call["template"])
    if stageMedia(module, params, call, workDir) is None:
        return None
    worker = os.path.join(here, "worker.py")
    return [sys.executable, "-I", worker, os.path.join(workDir, "params.json"),
            os.path.join(templatesDir, call["template"] + ".py"), os.path.join(workDir, "out")]


#the export folder the worker may write into
def env(call, workDir):
    return {"LA_EXPORT_ROOT": exportRootOf(call)}


#the zip of the vault and what was written
def collect(workDir):
    out = os.path.join(workDir, "out")
    path = os.path.join(out, "vault.zip")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "No vault was made."}
    result = None
    resultPath = os.path.join(out, "result.json")
    if os.path.exists(resultPath):
        with open(resultPath, encoding="utf-8") as f:
            result = json.load(f)
    return {"files": [path], "result": result}
