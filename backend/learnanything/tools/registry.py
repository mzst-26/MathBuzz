#loads every tools/<id>/tool.json with its template cards and guide, and knows which tools are installed
import importlib.util
import json
import logging
from pathlib import Path

from ..core.schema import errorText
from ..core.schema import validate
from .browser import readSkeleton
from .browser import skeletonProblems
from .detect import Detector
from .guide import guideSections
from .guide import requiredHeadings
from .manifest import templateCardSchema
from .manifest import toolSchema
from .mathset import isMathsTool

log = logging.getLogger("learnanything.tools")
defaultToolsDir = Path(__file__).resolve().parent
#the most words one catalogue line may have
catalogueWords = 15
#the most actions named in one catalogue line
catalogueActions = 3


#read a json file, return the data and a problem text
def readJsonFile(path):
    try:
        return json.loads(Path(path).read_text("utf-8")), ""
    except (OSError, ValueError) as error:
        return None, f"cannot read {Path(path).name}: {error}"


#cut a line to a number of words
def firstWords(text, count):
    words = text.split()
    if len(words) <= count:
        return " ".join(words)
    return " ".join(words[:count])


#every tool definition, its templates, its guide and its install status
class ToolRegistry:

    def __init__(self, toolsDir=None, detector=None, mathsOnly=False):
        #true hides and never reports the tools that are not maths tools, see mathset.py
        self.mathsOnly = mathsOnly
        if toolsDir is None:
            toolsDir = defaultToolsDir
        if detector is None:
            detector = Detector()
        self.toolsDir = Path(toolsDir)
        self.detector = detector
        self.tools = {}
        self.modules = {}
        self.problems = []

    #load every tool folder, a broken tool is left out and its problems are returned
    def load(self):
        self.tools = {}
        self.problems = []
        for folder in sorted(self.toolsDir.iterdir()):
            if not folder.is_dir() or not (folder / "tool.json").exists():
                continue
            problems = self.loadTool(folder)
            for problem in problems:
                text = f"{folder.name}: {problem}"
                log.warning("tool not loaded, %s", text)
                self.problems.append(text)
        return self.problems

    #the problems of the json spec skeleton of a browser tool template
    def browserProblems(self, templates, card):
        skeleton, problem = readSkeleton(templates / card["file"])
        if skeleton is None:
            return [f"template {card['id']}: {problem}"]
        return skeletonProblems(skeleton, card["schema"], card["id"])

    #the template cards of a tool folder, with their problems
    def loadCards(self, folder, runsIn="server"):
        cards = {}
        problems = []
        templates = folder / "templates"
        if not templates.is_dir():
            return cards, ["no templates folder"]
        for path in sorted(templates.glob("*.json")):
            #a browser template keeps its spec skeleton in a .spec.json file next to its card
            if path.name.endswith(".spec.json"):
                continue
            data, problem = readJsonFile(path)
            if problem:
                problems.append(problem)
                continue
            card, errors = validate(templateCardSchema, data)
            if errors:
                problems.append(f"template card {path.name}: {errorText(errors)}")
                continue
            if card["id"] != path.stem:
                problems.append(f"template card {path.name} has id {card['id']}")
                continue
            if not (templates / card["file"]).is_file():
                problems.append(f"template {card['id']} has no file {card['file']}")
                continue
            example, errors = validate(card["schema"], card["example"])
            if errors:
                problems.append(f"template {card['id']} example does not fit its schema: {errorText(errors)}")
                continue
            if runsIn == "browser":
                skeletonIssues = self.browserProblems(templates, card)
                if skeletonIssues:
                    problems.extend(skeletonIssues)
                    continue
            card["example"] = example
            cards[card["id"]] = card
        return cards, problems

    #load one tool folder, return its problems
    def loadTool(self, folder):
        data, problem = readJsonFile(folder / "tool.json")
        if problem:
            return [problem]
        manifest, errors = validate(toolSchema, data)
        if errors:
            return ["tool.json: " + errorText(errors)]
        if manifest["id"] != folder.name:
            return [f"tool id {manifest['id']} does not match its folder"]
        cards, problems = self.loadCards(folder, manifest.get("runsIn", "server"))
        used = []
        for action in manifest["actions"]:
            for templateId in action["templates"]:
                used.append(templateId)
                if templateId not in cards:
                    problems.append(f"action {action['id']} names a missing template {templateId}")
        for templateId in cards:
            if templateId not in used:
                problems.append(f"template {templateId} is not used by any action")
        guidePath = folder / "guide.md"
        if not guidePath.is_file():
            problems.append("no guide.md")
            return problems
        sections = guideSections(guidePath.read_text("utf-8"))
        for heading in requiredHeadings(manifest, cards):
            if heading not in sections:
                problems.append(f"guide.md has no section {heading}")
        if not (folder / "run.py").is_file():
            problems.append("no run.py")
        if problems:
            return problems
        self.tools[manifest["id"]] = {"manifest": manifest, "cards": cards, "guide": sections, "folder": folder}
        return []

    #the manifest of a tool or None
    def tool(self, toolId):
        entry = self.tools.get(toolId)
        if entry is None:
            return None
        return entry["manifest"]

    #one action of a tool or None
    def action(self, toolId, actionId):
        manifest = self.tool(toolId)
        if manifest is None:
            return None
        for action in manifest["actions"]:
            if action["id"] == actionId:
                return action
        return None

    #one template card or None
    def template(self, toolId, templateId):
        entry = self.tools.get(toolId)
        if entry is None:
            return None
        return entry["cards"].get(templateId)

    #the template cards of one action in their listed order
    def templatesFor(self, toolId, actionId):
        action = self.action(toolId, actionId)
        if action is None:
            return []
        cards = []
        for templateId in action["templates"]:
            cards.append(self.tools[toolId]["cards"][templateId])
        return cards

    #the folder of a tool
    def folder(self, toolId):
        return self.tools[toolId]["folder"]

    #the run.py module of a tool, loaded once, None when it cannot be loaded
    def runModule(self, toolId):
        if toolId in self.modules:
            return self.modules[toolId]
        path = self.folder(toolId) / "run.py"
        spec = importlib.util.spec_from_file_location(f"learnanything.tools.plugins.{toolId}", path)
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception:
            #a broken run file must not stop the app, the tool is reported as broken instead
            log.exception("run.py of %s could not be loaded", toolId)
            return None
        self.modules[toolId] = module
        return module

    #check which tools are installed, cached unless refresh is true
    async def detect(self, refresh=False):
        manifests = []
        for toolId in self.tools:
            manifests.append(self.tools[toolId]["manifest"])
        await self.detector.detectAll(manifests, refresh=refresh)

    #the detection result of one tool
    def status(self, toolId):
        return self.detector.cached(toolId)

    #true when a tool is installed
    def installed(self, toolId):
        return bool(self.status(toolId)["installed"])

    #the ids of installed tools, limited to the tools a context names
    def installedIds(self, context=None):
        allowed = None
        if context and context.get("tools"):
            allowed = context["tools"]
        ids = []
        for toolId in self.tools:
            if allowed is not None and toolId not in allowed:
                continue
            if self.mathsOnly and not isMathsTool(toolId):
                continue
            if self.installed(toolId):
                ids.append(toolId)
        return ids

    #one short line per installed tool for a model prompt
    def catalogueLine(self, context=None):
        lines = []
        for toolId in self.installedIds(context):
            manifest = self.tools[toolId]["manifest"]
            names = []
            for action in manifest["actions"][:catalogueActions]:
                names.append(action["id"])
            more = ""
            if len(manifest["actions"]) > catalogueActions:
                more = "…"
            head = f"{toolId} ({','.join(names)}{more}):"
            lines.append(firstWords(head + " " + manifest["summary"], catalogueWords))
        return "\n".join(lines)

    #the guide parts for one action and the chosen templates, nothing else
    def toolGuide(self, toolId, actionId, templateIds):
        entry = self.tools.get(toolId)
        action = self.action(toolId, actionId)
        if entry is None or action is None:
            return ""
        sections = entry["guide"]
        parts = [sections["Overview"], sections["Action " + actionId]]
        for templateId in templateIds:
            if templateId not in action["templates"]:
                continue
            card = entry["cards"][templateId]
            example = json.dumps(card["example"], ensure_ascii=False)
            parts.append(sections["Template " + templateId] + f"\nExample params for {templateId}: {example}")
        parts.append(sections["Mistakes"])
        return "\n\n".join(parts)

    #what the tools panel shows for every tool
    def toolInfo(self):
        info = []
        for toolId in self.tools:
            if self.mathsOnly and not isMathsTool(toolId):
                continue
            entry = self.tools[toolId]
            manifest = entry["manifest"]
            status = self.status(toolId)
            actions = []
            for action in manifest["actions"]:
                actions.append({"id": action["id"], "summary": action["summary"], "templates": action["templates"]})
            templates = []
            for templateId in entry["cards"]:
                card = entry["cards"][templateId]
                templates.append({"id": templateId, "title": card["title"], "summary": card["summary"]})
            item = {"id": toolId, "name": manifest["name"], "licence": manifest["licence"],
                    "homepage": manifest["homepage"], "summary": manifest["summary"], "adds": manifest["adds"],
                    "installed": bool(status["installed"]), "version": status["version"],
                    "missing": status["missing"], "install": manifest["install"], "cost": manifest["cost"],
                    "sandbox": manifest["sandbox"], "subjects": manifest["subjects"], "outputs": manifest["outputs"],
                    "runsIn": manifest.get("runsIn", "server"),
                    "actions": actions, "templates": templates}
            info.append(item)
        return info
