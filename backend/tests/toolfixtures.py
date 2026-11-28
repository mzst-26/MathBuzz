#builders for the tool tests, a small fake tool folder, fake binaries and a fake sandbox
import json
import os
import stat
import sys
from pathlib import Path

#the params schema of the fake tool template
shapeSchema = {
    "type": "object",
    "properties": {
        "shape": {"type": "string", "enum": ["circle", "square"]},
        "size": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3},
    },
    "required": ["shape"],
    "additionalProperties": False,
}

#the run.py of the fake tool, it calls the fake binary with the params file
fakeRun = '''#run file of the fake tool used by the tests
import json
import os


#the command for one call
def buildCommand(action, params, workDir):
    if params.get("shape") == "square" and params.get("size") == 9:
        return None
    paramsPath = os.path.join(workDir, "params.json")
    return [action["commands"]["fakedraw"], paramsPath, os.path.join(workDir, "out")]


#the problems of params that the schema cannot see
def check(action, params):
    if params.get("shape") == "circle" and params.get("size") == 7:
        return ["a circle of size 7 is not allowed"]
    return []


#the files the run made
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    for name in sorted(os.listdir(out)):
        files.append(os.path.join(out, name))
    result = None
    resultPath = os.path.join(out, "result.json")
    if os.path.exists(resultPath):
        with open(resultPath) as f:
            result = json.load(f)
    return {"files": files, "result": result}
'''

#a fake drawing binary, a python script that reads params and writes an svg
fakeBinary = '''#!PYTHON
import json
import os
import sys
import time
if "--version" in sys.argv:
    print("fakedraw 1.2.3")
    sys.exit(0)
params = json.load(open(sys.argv[1]))
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
if params.get("size") == 8:
    time.sleep(30)
if params.get("size") == 6:
    sys.stderr.write("first line\\nError: the shape broke\\n")
    sys.exit(3)
if params.get("size") == 5:
    sys.stdout.write("x" * 3000000)
with open(os.path.join(out, "shape.svg"), "w") as f:
    f.write("<svg><!-- " + params["shape"] + " --></svg>")
with open(os.path.join(out, "result.json"), "w") as f:
    home = os.environ.get("HOME", "")
    json.dump({"shape": params["shape"], "home": home, "proxy": os.environ.get("HTTPS_PROXY", "")}, f)
print("done")
'''


#write an executable script into a folder
def writeBinary(folder, name, text):
    path = Path(folder) / name
    path.write_text(text.replace("#!PYTHON", "#!" + sys.executable), "utf-8")
    mode = os.stat(path).st_mode
    os.chmod(path, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


#a version printing binary
def writeVersionBinary(folder, name, versionText):
    body = "#!PYTHON\nimport sys\nsys.stdout.write(" + repr(versionText) + ")\n"
    return writeBinary(folder, name, body)


#the guide of the fake tool
fakeGuide = """# Fakedraw

## Overview
Fakedraw draws one shape. It is a fake used by the tests.

## Action draw
Draw a shape. Parameters: shape (circle or square), size (1 to 10).

## Template shapeCard
Use for one shape. Good: {"shape": "circle"}. Bad: {"shape": "hexagon"}.

## Template bigShape
Use for a big shape on its own.

## Mistakes
Do not ask for shapes that are not in the list.
"""


#the tool.json of the fake tool
def fakeManifest(cost="fast", sandbox="none", python=None):
    if python is None:
        python = []
    return {
        "id": "fakedraw",
        "name": "Fakedraw",
        "licence": "MIT",
        "homepage": "https://example.org/fakedraw",
        "summary": "draws simple shapes as SVG for tests",
        "adds": "A test tool that draws a circle or a square.",
        "detect": {
            "commands": [{"name": "fakedraw", "paths": [], "versionArgs": ["--version"],
                          "pattern": "fakedraw ([0-9.]+)"}],
            "python": python,
        },
        "install": {"mac": "brew install fakedraw", "linux": "apt install fakedraw", "notes": ""},
        "cost": cost,
        "sandbox": sandbox,
        "subjects": ["geometry"],
        "keywords": ["shape", "circle", "square"],
        "outputs": ["svg", "image"],
        "actions": [
            {"id": "draw", "summary": "draw one shape", "keywords": ["draw", "shape"], "outputs": ["image"],
             "templates": ["shapeCard", "bigShape"]},
        ],
    }


#the template card of the fake tool
def fakeCard(templateId, keywords):
    return {
        "id": templateId,
        "file": templateId + ".txt",
        "title": templateId,
        "summary": "a shape card",
        "use": "when one shape is enough",
        "keywords": keywords,
        "version": 1,
        "schema": shapeSchema,
        "example": {"shape": "circle", "size": 2},
    }


#make a tools folder with the fake tool and return its path
def makeToolsFolder(root, cost="fast", sandbox="none", python=None, extraTools=None):
    toolsDir = Path(root) / "tooldefs"
    tool = toolsDir / "fakedraw"
    templates = tool / "templates"
    templates.mkdir(parents=True)
    (tool / "tool.json").write_text(json.dumps(fakeManifest(cost, sandbox, python)), "utf-8")
    (tool / "guide.md").write_text(fakeGuide, "utf-8")
    (tool / "run.py").write_text(fakeRun, "utf-8")
    cards = [fakeCard("shapeCard", ["card", "small", "shape"]), fakeCard("bigShape", ["big", "large", "poster"])]
    for card in cards:
        (templates / (card["id"] + ".json")).write_text(json.dumps(card), "utf-8")
        (templates / card["file"]).write_text("template", "utf-8")
    if extraTools:
        for name in extraTools:
            other = toolsDir / name
            other.mkdir()
            (other / "tool.json").write_text(extraTools[name], "utf-8")
    return toolsDir


#a folder of fake binaries for detection and runs
def makeBinFolder(root):
    binDir = Path(root) / "bin"
    binDir.mkdir()
    writeBinary(binDir, "fakedraw", fakeBinary)
    return binDir


#a sandbox stand in with the hook the runner looks for
class FakeSandbox:

    def __init__(self, ok=True, wraps=True):
        self.ok = ok
        self.wraps = wraps
        self.calls = []
        if not wraps:
            self.wrapCommand = None

    async def ready(self):
        return self.ok

    #the hook, it records the call and runs the command as it is
    def wrapCommand(self, argv, workDir, readRoots, env):
        self.calls.append({"argv": list(argv), "workDir": str(workDir), "readRoots": list(readRoots),
                           "env": dict(env)})
        return list(argv)


#an object with a sandbox attribute, like the app context
class Holder:

    def __init__(self, sandbox=None):
        self.sandbox = sandbox


#the folder of the manim and bpy stand ins
stubsDir = Path(__file__).resolve().parent / "stubs"

#a fake manim command, it runs the template scene against the stub module and writes a fake video
fakeManim = '''#!PYTHON
import os
import runpy
import sys
sys.path.insert(0, STUBS)
args = sys.argv[1:]
if "--version" in args:
    print("Manim Community v0.22.1")
    sys.exit(0)
media = args[args.index("--media_dir") + 1]
template = args[-2]
scene = args[-1]
import manim
found = runpy.run_path(template)
found[scene]().construct()
if not manim.played:
    sys.stderr.write("Error: the scene played nothing\\n")
    sys.exit(1)
folder = os.path.join(media, "videos", "tpl", "480p15")
os.makedirs(folder)
with open(os.path.join(folder, "animation.mp4"), "wb") as f:
    f.write(b"fake mp4 " + str(len(manim.played)).encode())
'''

#a fake blender command, it runs the template against the stub bpy and writes the files blender would
fakeBlender = '''#!PYTHON
import os
import runpy
import sys
sys.path.insert(0, STUBS)
if "--version" in sys.argv:
    print("Blender 5.3.0")
    sys.exit(0)
for flag in ("-b", "--factory-startup", "--offline-mode", "--python-exit-code"):
    if flag not in sys.argv:
        sys.stderr.write("Error: missing flag " + flag + "\\n")
        sys.exit(1)
template = sys.argv[sys.argv.index("-P") + 1]
rest = sys.argv[sys.argv.index("--") + 1:]
sys.argv = ["blender", "--"] + rest
runpy.run_path(template, run_name="__main__")
out = rest[1]
for name in ("still.png", "model.glb"):
    path = os.path.join(out, name)
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(b"fake " + name.encode())
'''

#a fake octave command, it checks the eval text and writes a figure and some output
fakeOctave = '''#!PYTHON
import json
import os
import re
import sys
if "--version" in sys.argv:
    print("GNU Octave, version 11.3.0")
    sys.exit(0)
code = sys.argv[sys.argv.index("--eval") + 1]
match = re.search(r"la_main\\('([A-Za-z0-9]+)'\\)", code)
if match is None:
    sys.stderr.write("error: no template in the eval text\\n")
    sys.exit(1)
params = json.load(open("params.json"))
if match.group(1) == "studentCode" and "error(" in params.get("code", ""):
    sys.stderr.write("error: the student code stopped\\n")
    sys.exit(1)
os.makedirs("out", exist_ok=True)
with open(os.path.join("out", "figure1.png"), "wb") as f:
    f.write(b"fake png")
print("template " + match.group(1))
print("ans = 42")
'''


#write the fake tool commands into a folder
def writeFakeTools(folder):
    for name, text in (("manim", fakeManim), ("blender", fakeBlender), ("octave-cli", fakeOctave)):
        writeBinary(folder, name, text.replace("STUBS", repr(str(stubsDir))))
    return folder
