#lilypond run file, our code writes the score from vetted pieces, no scheme code can ever reach lilypond
import os
import re

from learnanything.tools.runkit import installRoots
from learnanything.tools.runkit import loadModule

here = os.path.dirname(os.path.abspath(__file__))
templatesDir = os.path.join(here, "templates")
tokenPattern = re.compile(r"^[a-g](is|es|isis|eses)?[',]{0,3}(1|2|4|8|16|32)\.?~?$|^r(1|2|4|8|16|32)\.?$")


#the template module and the kit
def templateModule(templateId):
    return loadModule(os.path.join(templatesDir, templateId + ".py"), f"learnanything.tools.plugins.lily_{templateId}")


def kitModule():
    return loadModule(os.path.join(templatesDir, "lilykit.py"), "learnanything.tools.plugins.lily_kit")


#the strings of a call that go into the score
def texts(params):
    found = []
    for key in params:
        value = params[key]
        if isinstance(value, str):
            found.append(value)
        if isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    found.append(item)
    return found


#problems the schema cannot see, hash and dollar are scheme, notes follow the token grammar, bars add up
def check(call, params):
    found = []
    for text in texts(params):
        for mark in ("#", "$", "\\", '"', "{", "}"):
            if mark in text:
                found.append(f"{mark} is not allowed in any field")
    if call["template"] == "melodyFromNotes":
        for token in params["notes"]:
            if not tokenPattern.match(token):
                found.append(f"{token} is not a note, write it like c'4 or fis''8. or r4")
    finder = getattr(templateModule(call["template"]), "problems", None)
    if finder is not None:
        found.extend(finder(params))
    return found


#write the score and return the command
def buildCommand(call, params, workDir):
    text = templateModule(call["template"]).build(params, kitModule())
    path = os.path.join(workDir, "score.ly")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return ["lilypond", "--svg", "-dno-point-and-click", "-o", os.path.join(workDir, "out", "score"), path]


#the folders lilypond reads in the sandbox
def readRoots(call):
    return installRoots(call.get("commands", {}).get("lilypond"))


#the svg, the midi and the score text
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    svg = os.path.join(out, "score.svg")
    if not os.path.exists(svg):
        return {"files": [], "result": None, "error": "LilyPond made no picture."}
    files.append(svg)
    for name in ("score.midi", "score.mid"):
        path = os.path.join(out, name)
        if os.path.exists(path):
            target = os.path.join(out, "score.mid")
            if path != target:
                os.rename(path, target)
            files.append(target)
            break
    source = os.path.join(workDir, "score.ly")
    target = os.path.join(out, "score.ly")
    os.replace(source, target)
    files.append(target)
    return {"files": files, "result": {"hasMidi": len(files) == 3}}
