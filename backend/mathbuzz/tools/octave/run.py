#octave run file, templates and student code run only inside the OS sandbox
import os
import re

#calls that reach outside the work folder, refused before the sandbox even starts, as a second guard
bannedCalls = ("system", "unix", "dos", "shell_cmd", "popen", "popen2", "fork", "exec", "urlread", "urlwrite",
               "webread", "webwrite", "web", "ftp", "pkg", "javaObject", "javaMethod", "py", "pyrun", "pyexec",
               "loadlibrary", "calllib", "mex", "setenv", "putenv")
callPattern = re.compile(r"(?<![A-Za-z0-9_.])([A-Za-z_][A-Za-z0-9_]*)\s*\(")
bangPattern = re.compile(r"^\s*!", re.M)
#command syntax such as pkg install, a name at the start of a statement followed by a space
commandPattern = re.compile(r"(?:^|[;,])\s*([A-Za-z_][A-Za-z0-9_]*)[ \t]+[A-Za-z'-]", re.M)


#an octave text in single quotes
def quoted(text):
    return "'" + str(text).replace("'", "''") + "'"


#the octave command, the eval text holds only our own paths and the template id
def buildCommand(action, params, workDir):
    code = (f"cd({quoted(workDir)}); addpath({quoted(action['templatesDir'])}); "
            f"la_main({quoted(action['template'])});")
    return ["octave-cli", "--norc", "--no-history", "--quiet", "--eval", code]


#the octave install folder, read only in the sandbox
def readRoots(action):
    path = action.get("commands", {}).get("octave-cli")
    if not path:
        return []
    real = os.path.realpath(path)
    return [os.path.dirname(os.path.dirname(real))]


#problems of the student code that the sandbox would block anyway, said clearly before it runs
def codeProblems(code):
    problems = []
    for pattern in (callPattern, commandPattern):
        for match in pattern.finditer(code):
            name = match.group(1)
            if name in bannedCalls:
                problems.append(f"{name} is not allowed here, the code runs in a closed sandbox")
    if bangPattern.search(code):
        problems.append("shell commands with ! are not allowed here")
    found = []
    for problem in problems:
        if problem not in found:
            found.append(problem)
    return found


#problems the schema cannot see
def check(action, params):
    template = action.get("template")
    if template == "studentCode":
        return codeProblems(params["code"])
    if template == "gaussianData2d":
        if len(params["means"]) != len(params["covs"]):
            return ["give one covariance for each mean"]
        for cov in params["covs"]:
            a = cov[0]
            b = cov[1]
            c = cov[2]
            d = cov[3]
            if b != c or a <= 0 or a * d - b * c <= 0:
                return ["each covariance [a, b, b, d] must be symmetric and positive definite (a > 0, ad - b^2 > 0)"]
    if template == "confusionMetrics":
        width = len(params["matrix"])
        for row in params["matrix"]:
            if len(row) != width:
                return ["the confusion matrix must be square"]
    if template == "functionPlot" and params["xMin"] >= params["xMax"]:
        return ["xMin must be smaller than xMax"]
    if template == "kmeansDemo" and params["k"] > params["maxK"]:
        return ["maxK must be at least k"]
    return []


#the figures, any csv data and the printed output
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    for name in sorted(os.listdir(out)):
        if name.endswith(".png") or name.endswith(".csv"):
            files.append(os.path.join(out, name))
    output = ""
    stdoutPath = os.path.join(workDir, "stdout.txt")
    if os.path.exists(stdoutPath):
        with open(stdoutPath, encoding="utf-8", errors="replace") as f:
            output = f.read()[-8000:]
    return {"files": files, "result": {"output": output}}
