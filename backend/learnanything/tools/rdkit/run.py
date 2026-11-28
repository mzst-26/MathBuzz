#rdkit run file, a worker process draws molecules, smiles are checked here for length and characters first
import os
import re
import sys

from learnanything.tools.runkit import pythonRoots

here = os.path.dirname(os.path.abspath(__file__))
smilesPattern = re.compile(r"^[A-Za-z0-9@+\-\[\]\(\)=#%/\\.:*]{1,200}$")


#problems with smiles texts, the worker finds the ones that are not real molecules
def check(call, params):
    found = []
    items = params.get("smiles")
    if isinstance(items, str):
        items = [items]
    for smiles in items or []:
        if not smilesPattern.match(smiles):
            found.append("a SMILES may only have letters, digits and the symbols @ + - [ ] ( ) = # % / . : *")
    if call["template"] == "isomerCompare" and len(items) < 2:
        found.append("give at least two molecules to compare")
    return found


#the worker command
def buildCommand(call, params, workDir):
    return [sys.executable, "-I", os.path.join(here, "worker.py"), os.path.join(workDir, "params.json"),
            call["templateFile"], os.path.join(workDir, "out")]


#the folders the worker reads
def readRoots(call):
    return pythonRoots(["rdkit", "numpy"])


#the drawings and the result
def collect(workDir):
    import json
    out = os.path.join(workDir, "out")
    path = os.path.join(out, "result.json")
    if not os.path.exists(path):
        return {"files": [], "result": None}
    with open(path, encoding="utf-8") as f:
        result = json.load(f)
    files = []
    for name in sorted(os.listdir(out)):
        if name.endswith(".svg") or name == "result.json":
            files.append(os.path.join(out, name))
    return {"files": files, "result": result}
