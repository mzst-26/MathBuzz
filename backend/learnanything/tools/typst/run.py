#typst run file, the template files are fixed and only read params.json as data, root keeps reads inside the work folder
import os
import shutil

from learnanything.tools.safety import latexProblems

here = os.path.dirname(os.path.abspath(__file__))
#typst math may not hold code or strings, so no hash, quote, backslash or dollar
badMath = ("#", '"', "\\", "$", "`")


#problems in a typst math text
def mathProblems(text):
    found = []
    for mark in badMath:
        if mark in text:
            found.append(f"typst maths may not contain {mark}")
    if len(text) > 300:
        found.append("a formula may have at most 300 characters")
    return found


#problems the schema cannot see
def check(call, params):
    found = []
    if call["template"] == "formulaCard":
        found.extend(mathProblems(params["formula"]))
        for item in params["symbols"]:
            found.extend(mathProblems(item["sym"]))
    if call["template"] == "workedExample" and params["fadeFrom"] > len(params["steps"]):
        found.append("fadeFrom must be at most the number of steps")
    if call["template"] == "conceptGrid":
        for row in params["rows"]:
            if len(row["cells"]) != len(params["columns"]):
                found.append(f"row {row['name']} needs {len(params['columns'])} cells")
    return found


#copy the template next to params.json so the compile root holds only our files
def buildCommand(call, params, workDir):
    target = os.path.join(workDir, "template.typ")
    shutil.copyfile(call["templateFile"], target)
    return ["typst", "compile", "--root", workDir, target, os.path.join(workDir, "out", "document.pdf"),
            "--input", "data=params.json"]


#the pdf
def collect(workDir):
    path = os.path.join(workDir, "out", "document.pdf")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "Typst made no pdf."}
    return {"files": [path], "result": None}
