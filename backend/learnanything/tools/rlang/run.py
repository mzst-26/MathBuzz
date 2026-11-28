#r run file, vetted R scripts read params.json with jsonlite and run inside the OS sandbox with no network
import json
import os

from learnanything.tools.runkit import installRoots


#problems the schema cannot see, lengths and group sizes
def check(call, params):
    template = call["template"]
    if template == "tTest":
        if params["paired"] and len(params["x"]) != len(params["y"]):
            return ["a paired test needs x and y of the same length"]
        if params["paired"] and not params["y"]:
            return ["a paired test needs y"]
    if template == "linearModel" and len(params["x"]) != len(params["y"]):
        return ["x and y must have the same number of values"]
    if template == "anovaOneWay":
        names = []
        for group in params["groups"]:
            if group["name"] in names:
                return ["the group names must be different"]
            names.append(group["name"])
    if template == "distribution":
        if params["distribution"] == "binomial" and params["q"] > params["n"]:
            return ["q may not be more than n for a binomial"]
    return []


#the Rscript command, the script file is fixed
def buildCommand(call, params, workDir):
    return ["Rscript", "--vanilla", call["templateFile"]]


#the folders R reads in the sandbox
def readRoots(call):
    return installRoots(call.get("commands", {}).get("Rscript"))


#the result and the plot
def collect(workDir):
    out = os.path.join(workDir, "out")
    path = os.path.join(out, "result.json")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "R made no result."}
    with open(path, encoding="utf-8") as f:
        result = json.load(f)
    files = [path]
    plot = os.path.join(out, "plot.png")
    if os.path.exists(plot):
        files.append(plot)
    return {"files": files, "result": result}
