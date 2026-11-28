#libreoffice run file, one document is converted headless in the sandbox with its own profile folder
import os

from learnanything.tools.runkit import dataDirOf
from learnanything.tools.runkit import installRoots
from learnanything.tools.runkit import refProblems
from learnanything.tools.runkit import stageRef

documentKinds = (".pptx", ".ppt", ".docx", ".doc", ".odt", ".odp", ".ods", ".xlsx", ".xls", ".rtf", ".txt")
#the soffice filter name of each template
targets = {"toPdf": "pdf", "toDocx": "docx", "toText": "txt:Text (encoded):UTF8"}
extensions = {"toPdf": ".pdf", "toDocx": ".docx", "toText": ".txt"}


#the document must exist and be a known kind
def check(call, params):
    return refProblems(params["document"], call, "the document", documentKinds)


#stage the document and build the command, the profile folder is private to this job
def buildCommand(call, params, workDir):
    source = stageRef(params["document"], dataDirOf(call), workDir, "document")
    if not source:
        return None
    profile = "file://" + os.path.join(workDir, "profile")
    return ["soffice", "--headless", "--norestore", "--nolockcheck", "--nodefault", "--nologo",
            "-env:UserInstallation=" + profile, "--convert-to", targets[call["template"]], "--outdir",
            os.path.join(workDir, "out"), source]


#the folders soffice reads, its install folder
def readRoots(call):
    path = call.get("commands", {}).get("soffice")
    if not path:
        return []
    real = os.path.realpath(path)
    marker = ".app" + os.sep
    if marker in real:
        return [real.split(marker)[0] + ".app"]
    return [os.path.dirname(os.path.dirname(real))] + ["/usr/lib/libreoffice", "/etc/libreoffice"]


#the converted file and, for text, a preview of it
def collect(workDir):
    out = os.path.join(workDir, "out")
    files = []
    for name in sorted(os.listdir(out)):
        files.append(os.path.join(out, name))
    if not files:
        return {"files": [], "result": None, "error": "LibreOffice made no file."}
    result = {"file": os.path.basename(files[0])}
    if files[0].endswith(".txt"):
        with open(files[0], encoding="utf-8", errors="replace") as f:
            result["text"] = f.read()[:20000]
    return {"files": files, "result": result}
