#manim run file, a vetted scene template reads params.json, the model never writes scene code
import importlib.util
import os
import shutil
import sys

from learnanything.mathbuzz.stepcheck import stepProblems
from learnanything.tools.safety import latexProblems

#latex is often installed here on a mac
texFolders = "/Library/TeX/texbin:/usr/local/texlive/bin"
qualityFlags = {"preview": "-ql", "final": "-qm"}


#the path tools see, with the latex folders added
def toolPath():
    return os.path.dirname(sys.executable) + ":/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + texFolders


#the manim render command for the chosen template, the scene class is always Main
def buildCommand(action, params, workDir):
    flag = qualityFlags.get(action.get("quality"), "-ql")
    media = os.path.join(workDir, "media")
    return ["manim", "render", flag, "--format", "mp4", "--media_dir", media, "-o", "animation", "--disable_caching",
            "--progress_bar", "none", "-v", "WARNING", action["templateFile"], "Main"]


#where the template finds its params and helpers, and whether latex can be used
def env(action, workDir):
    path = toolPath()
    hasLatex = "0"
    if shutil.which("latex", path=path):
        hasLatex = "1"
    return {"LA_PARAMS": os.path.join(workDir, "params.json"), "LA_TEMPLATES": action["templatesDir"],
            "LA_HAS_LATEX": hasLatex, "PATH": path}


#the folders manim reads in the sandbox
def readRoots(action):
    roots = [sys.prefix, sys.base_prefix, "/Library/TeX", "/usr/local/texlive"]
    spec = importlib.util.find_spec("manim")
    if spec is not None and spec.origin:
        roots.append(os.path.dirname(os.path.dirname(spec.origin)))
    return roots


#probabilities on the branches of each stage must add up to 1
def treeProblems(params):
    first = params["first"]
    second = params["second"]
    total = 0.0
    for item in first:
        total += item["p"]
    if abs(total - 1) > 0.01:
        return [f"the first stage probabilities add up to {total:g}, they must add up to 1"]
    for item in second:
        if len(item["p"]) != len(first):
            return [f"{item['label']} needs one probability for each first stage outcome ({len(first)})"]
    for i in range(len(first)):
        total = 0.0
        for item in second:
            total += item["p"][i]
        if abs(total - 1) > 0.01:
            return [f"after {first[i]['label']} the probabilities add up to {total:g}, they must add up to 1"]
    if params["highlight"][0] >= len(first) or params["highlight"][1] >= len(second):
        return ["highlight must name a first and a second stage outcome that exist, counting from 0"]
    return []


#problems the schema cannot see
def check(action, params):
    template = action.get("template")
    if template == "equationSteps":
        problems = []
        plains = []
        for step in params["steps"]:
            problems.extend(latexProblems(step["tex"]))
            plains.append(step["plain"])
        #a small model writes confident wrong algebra, sympy checks each step follows from the one before
        problems.extend(stepProblems(plains))
        return problems
    if template == "probabilityTree":
        return treeProblems(params)
    if "xRange" in params and params["xRange"][0] == params["xRange"][1]:
        return ["xRange needs two different numbers"]
    if template == "riemannSum" and params["a"] == params["b"]:
        return ["a and b must be different"]
    return []


#the rendered video, found anywhere under the media folder
def collect(workDir):
    media = os.path.join(workDir, "media")
    target = os.path.join(workDir, "out", "animation.mp4")
    for folder, dirs, files in os.walk(media):
        for name in files:
            if name == "animation.mp4":
                shutil.move(os.path.join(folder, name), target)
                return {"files": [target], "result": None}
    return {"files": [], "result": None, "error": "Manim made no video."}
