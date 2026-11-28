#languagetool run file, writing feedback from a local server, the text is a file and never part of a command line
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))


#write the text and build the command
def buildCommand(call, params, workDir):
    textFile = os.path.join(workDir, "text.txt")
    with open(textFile, "w", encoding="utf-8") as f:
        f.write(params["text"])
    server = call.get("commands", {}).get("languagetool-server")
    skipped = ",".join(params.get("ignore", []))
    level = "default"
    if call["template"] == "checkEssay":
        level = "picky"
    return [sys.executable, "-I", os.path.join(here, "check.py"), os.path.join(workDir, "out"), server,
            params["language"], level, skipped, textFile]


#the issues
def collect(workDir):
    path = os.path.join(workDir, "out", "result.json")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "LanguageTool gave no answer."}
    with open(path, encoding="utf-8") as f:
        result = json.load(f)
    return {"files": [path], "result": result}
