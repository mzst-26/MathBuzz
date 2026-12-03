#builders for the browser tool tests, a fake browser tool folder and a fake web folder with its bundle
import json
from pathlib import Path

#the params schema of the fake browser tool template
chartSchema = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "maxLength": 60, "pattern": "^[^\\\\\"<>{}#$`|\\u0000-\\u001f]*$", "default": ""},
        "values": {"type": "array", "items": {"type": "number"}, "minItems": 1, "maxItems": 5},
    },
    "required": ["values"],
    "additionalProperties": False,
}

#the run file of the fake browser tool, a check and a spec builder
fakeBrowserRun = '''#run file of the fake browser tool used by the tests


#the problems the schema cannot see
def check(call, params):
    if sum(params.get("values", [])) == 13:
        return ["13 is unlucky"]
    return []


#add the count of values to the filled skeleton
def buildSpec(call, params, spec):
    spec["count"] = len(params["values"])
    return spec
'''

fakeBrowserGuide = """# Fakechart

## Overview
Fakechart draws bars in the browser. It is a fake used by the tests.

## Action chart
Draw bars from numbers.

## Template bars
Use for a few numbers.

## Template line
Use for a trend.

## Mistakes
Do not give more than five numbers.
"""


#the tool.json of the fake browser tool
def fakeBrowserManifest(files=None, built=None):
    if files is None:
        files = ["node_modules/fakechart/dist/fakechart.js"]
    browser = {"package": "fakechart", "files": files}
    if built:
        browser["built"] = built
    return {
        "id": "fakechart", "name": "Fakechart", "licence": "MIT", "homepage": "https://example.org/fakechart",
        "summary": "draws bar charts in the browser for tests", "adds": "A test tool that draws bars.",
        "detect": {"commands": [], "python": []},
        "install": {"mac": "bundled", "linux": "bundled", "notes": ""},
        "cost": "fast", "sandbox": "none", "runsIn": "browser",
        "browser": browser,
        "subjects": ["statistics"], "keywords": ["bars", "chart"], "outputs": ["interactive", "chart"],
        "actions": [{"id": "chart", "summary": "draw a chart", "keywords": ["chart", "bars"],
                     "outputs": ["interactive"], "templates": ["bars", "line"]}],
    }


#the template card of the fake browser tool
def fakeBrowserCard(templateId):
    return {"id": templateId, "file": templateId + ".spec.json", "title": templateId, "summary": "a chart",
            "use": "when numbers need a picture", "keywords": [templateId, "chart"], "version": 2,
            "schema": chartSchema, "example": {"title": "Rain", "values": [1, 2, 3]}}


#make a tools folder with the fake browser tool, skeletons can be replaced to test broken ones
def makeBrowserToolsFolder(root, skeletons=None, files=None, built=None):
    toolsDir = Path(root) / "browsertools"
    tool = toolsDir / "fakechart"
    templates = tool / "templates"
    templates.mkdir(parents=True)
    (tool / "tool.json").write_text(json.dumps(fakeBrowserManifest(files, built)), "utf-8")
    (tool / "guide.md").write_text(fakeBrowserGuide, "utf-8")
    (tool / "run.py").write_text(fakeBrowserRun, "utf-8")
    if skeletons is None:
        skeletons = {
            "bars": {"kind": "bars", "title": {"$param": "title"}, "data": {"values": {"$param": "values"}},
                     "colour": "#336699"},
            "line": {"kind": "line", "points": [{"$param": "values"}], "note": {"$param": "title", "default": ""}},
        }
    for templateId in skeletons:
        card = fakeBrowserCard(templateId)
        (templates / (templateId + ".json")).write_text(json.dumps(card), "utf-8")
        (templates / card["file"]).write_text(json.dumps(skeletons[templateId]), "utf-8")
    return toolsDir


#a fake web folder with the bundle of the fake browser tool
def makeWebFolder(root, version="4.5.6"):
    webDir = Path(root) / "web"
    package = webDir / "node_modules" / "fakechart"
    (package / "dist").mkdir(parents=True)
    (package / "dist" / "fakechart.js").write_text("export default 1;", "utf-8")
    (package / "package.json").write_text(json.dumps({"name": "fakechart", "version": version}), "utf-8")
    return webDir


#a fake web folder as a release ships it, the prebuilt interface and the lock file but no node_modules
def makeBuiltWebFolder(root, chunk=True, version="4.5.6"):
    webDir = Path(root) / "web"
    assets = webDir / "dist" / "assets"
    assets.mkdir(parents=True)
    (webDir / "dist" / "index.html").write_text("<!doctype html>", "utf-8")
    (assets / "index-a1b2c3.js").write_text("export default 1;", "utf-8")
    if chunk:
        (assets / "fakechart-d4e5f6.js").write_text("export default 1;", "utf-8")
    lock = {"name": "web", "lockfileVersion": 3,
            "packages": {"": {"name": "web"}, "node_modules/fakechart": {"version": version}}}
    (webDir / "package-lock.json").write_text(json.dumps(lock), "utf-8")
    return webDir
