#sympy run file, a worker process runs the chosen template on params.json inside the OS sandbox
import importlib.util
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))


#the python worker command, -I keeps the user site and environment variables out
def buildCommand(action, params, workDir):
    worker = os.path.join(here, "worker.py")
    paramsPath = os.path.join(workDir, "params.json")
    outDir = os.path.join(workDir, "out")
    return [sys.executable, "-I", worker, paramsPath, action["templateFile"], outDir]


#the folders the worker reads, python itself and the sympy package
def readRoots(action):
    roots = [sys.prefix, sys.base_prefix]
    spec = importlib.util.find_spec("sympy")
    if spec is not None and spec.origin:
        roots.append(os.path.dirname(os.path.dirname(spec.origin)))
    return roots


#the result and the plot
def collect(workDir):
    out = os.path.join(workDir, "out")
    resultPath = os.path.join(out, "result.json")
    if not os.path.exists(resultPath):
        return {"files": [], "result": None}
    with open(resultPath, encoding="utf-8") as f:
        result = json.load(f)
    files = [resultPath]
    plotPath = os.path.join(out, "plot.svg")
    if os.path.exists(plotPath):
        files.append(plotPath)
    return {"files": files, "result": result}


#shape problems of a matrix, all rows equally long and square where the operation needs it
def check(action, params):
    if action.get("template") != "matrixOps":
        return []
    rows = params["matrix"]
    width = len(rows[0])
    for row in rows:
        if len(row) != width:
            return ["every row of the matrix must have the same length"]
    if params["operation"] in ("determinant", "inverse", "eigen") and width != len(rows):
        return [f"{params['operation']} needs a square matrix"]
    return []
