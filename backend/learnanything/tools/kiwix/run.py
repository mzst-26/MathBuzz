#kiwix run file, an offline wikipedia or other zim file is searched and read through a short lived local kiwix-serve
import json
import os
import sys

from learnanything.tools.runkit import dataDirOf

here = os.path.dirname(os.path.abspath(__file__))


#the zim file of a name
def zimPath(call, name):
    return os.path.join(dataDirOf(call), "zim", name)


#the zim file must have been downloaded by the user
def check(call, params):
    if not os.path.isfile(zimPath(call, params["zim"])):
        return [f"{params['zim']} is not in the zim folder of the app data, download it from library.kiwix.org"]
    return []


#the command of the helper script
def buildCommand(call, params, workDir):
    serve = call.get("commands", {}).get("kiwix-serve")
    kind = "search"
    text = params.get("query", "")
    count = str(params.get("count", 5))
    if call["template"] == "readArticle":
        kind = "article"
        text = params["path"]
    return [sys.executable, "-I", os.path.join(here, "fetch.py"), os.path.join(workDir, "out"), serve,
            zimPath(call, params["zim"]), kind, text, count]


#the answer
def collect(workDir):
    path = os.path.join(workDir, "out", "result.json")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "Kiwix gave no answer."}
    with open(path, encoding="utf-8") as f:
        result = json.load(f)
    return {"files": [path], "result": result}
