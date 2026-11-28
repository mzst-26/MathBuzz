#pandoc run file, our templates write markdown from json and pandoc converts it with --sandbox, never a model filter
import json
import os
import sys

from learnanything.tools.runkit import findCommand
from learnanything.tools.runkit import loadModule
from learnanything.tools.safety import latexProblems

here = os.path.dirname(os.path.abspath(__file__))
templatesDir = os.path.join(here, "templates")
#only plain markdown, no raw html, tex or attributes, so text can never become code
reader = "markdown-raw_html-raw_tex-raw_attribute-yaml_metadata_block-pandoc_title_block-citations-link_attributes"
writers = {"docx": "docx", "epub": "epub3", "html": "html5", "md": "gfm", "pdf": "typst"}


#the template module of a template id
def templateModule(templateId):
    path = os.path.join(templatesDir, templateId + ".py")
    return loadModule(path, f"learnanything.tools.plugins.pandoc_{templateId}")


#the pandoc kit module
def kitModule():
    return loadModule(os.path.join(templatesDir, "pandockit.py"), "learnanything.tools.plugins.pandoc_kit")


#problems the schema cannot see, formulas and a pdf without typst
def check(call, params):
    module = templateModule(call["template"])
    problems = []
    finder = getattr(module, "formulas", None)
    if finder is not None:
        for latex in finder(params):
            problems.extend(latexProblems(latex))
    if params["format"] == "pdf" and "typst" not in call.get("commands", {}) and not findCommand("typst"):
        problems.append("pdf needs Typst, install it with brew install typst, or choose docx, epub, html or md")
    return problems


#the metadata of a job, the page settings for typst and the title
def metaOf(job, params):
    meta = dict(job["meta"])
    options = job["options"]
    if params["format"] == "pdf":
        meta["papersize"] = "a4"
        meta["margin"] = {"x": "1.5cm", "y": "2cm"}
        meta["columns"] = options.get("columns", 1)
        meta["fontsize"] = options.get("fontsize", "11pt")
    return meta


#the command, writes the markdown and the metadata first
def buildCommand(call, params, workDir):
    job = templateModule(call["template"]).build(params, kitModule())
    mdPath = os.path.join(workDir, "in.md")
    metaPath = os.path.join(workDir, "meta.json")
    with open(mdPath, "w", encoding="utf-8") as f:
        f.write(job["markdown"])
    with open(metaPath, "w", encoding="utf-8") as f:
        json.dump(metaOf(job, params), f, ensure_ascii=False)
    kind = params["format"]
    out = os.path.join(workDir, "out", "document." + kind)
    argv = ["pandoc", "--sandbox", "-f", reader, "-t", writers[kind], "--metadata-file", metaPath,
            "--lua-filter", os.path.join(here, "filters", "pagebreak.lua")]
    if kind in ("html", "epub", "pdf"):
        argv.append("-s")
    if kind == "pdf":
        typFile = os.path.join(workDir, "out", "document.typ")
        typst = call.get("commands", {}).get("typst") or findCommand("typst")
        pandocPath = call.get("commands", {}).get("pandoc") or "pandoc"
        argv[0] = pandocPath
        return [sys.executable, "-I", os.path.join(here, "pdf.py"), typst, workDir, typFile, out] + argv + [
            "-o", typFile, mdPath]
    return argv + ["-o", out, mdPath]


#the folders pandoc and typst read in the sandbox
def readRoots(call):
    roots = []
    for name in ("pandoc", "typst"):
        path = call.get("commands", {}).get(name)
        if path:
            roots.append(os.path.dirname(os.path.dirname(os.path.realpath(path))))
    roots.append(os.path.dirname(sys.executable))
    return roots


#the finished document
def collect(workDir):
    out = os.path.join(workDir, "out")
    for name in sorted(os.listdir(out)):
        if name.startswith("document.") and not name.endswith(".typ"):
            return {"files": [os.path.join(out, name)], "result": {"format": name.split(".")[-1]}}
    return {"files": [], "result": None, "error": "Pandoc made no document."}
