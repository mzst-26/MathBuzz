#jupyter run file, generated notebooks run in the OS sandbox only, the model fills params and never writes cells
import json
import os
import sys

from learnanything.tools.runkit import pythonRoots

here = os.path.dirname(os.path.abspath(__file__))


#the worker command, the template is a fixed file of cells
def buildCommand(call, params, workDir):
    worker = os.path.join(here, "worker.py")
    return [sys.executable, "-I", worker, os.path.join(workDir, "params.json"), call["templateFile"],
            os.path.join(workDir, "out")]


#plots must be sent to the notebook, and the kernel keeps its files in the work folder
def env(call, workDir):
    runtime = os.path.join(workDir, "tmp", "runtime")
    os.makedirs(runtime, exist_ok=True)
    return {"MPLBACKEND": "module://matplotlib_inline.backend_inline", "JUPYTER_RUNTIME_DIR": runtime,
            "JUPYTER_CONFIG_DIR": os.path.join(workDir, "home"), "IPYTHONDIR": os.path.join(workDir, "home")}


#the folders the worker and the kernel read
def readRoots(call):
    return pythonRoots(["numpy", "matplotlib", "ipykernel", "nbclient", "zmq"])


#problems the schema cannot see
def check(call, params):
    if call["template"] == "plotFunction" and params["xMin"] >= params["xMax"]:
        return ["xMin must be smaller than xMax"]
    return []


#the executed notebook, its figures and the printed output
def collect(workDir):
    out = os.path.join(workDir, "out")
    path = os.path.join(out, "result.json")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "The notebook did not finish."}
    with open(path, encoding="utf-8") as f:
        result = json.load(f)
    files = []
    for name in sorted(os.listdir(out)):
        if name.endswith(".png") or name.endswith(".ipynb"):
            files.append(os.path.join(out, name))
    return {"files": files, "result": result}
