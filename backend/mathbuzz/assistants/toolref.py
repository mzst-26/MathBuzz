#the tool ids, actions and template names the assistant profiles may name, read from the tool manifests


import json
from pathlib import Path

#the tools framework folder, every tool.json in it is the one source of tool ids, actions and templates
toolsDir = Path(__file__).resolve().parent.parent / "tools"


#one tool entry with its actions and template names
def toolEntry(name, actions, templates):
    return {"name": name, "actions": actions, "templates": templates}


#read every tool manifest into entries keyed by the tool id
def readKnownTools(folder):
    found = {}
    for path in sorted(folder.glob("*/tool.json")):
        manifest = json.loads(path.read_text("utf-8"))
        actions = []
        templates = []
        for action in manifest.get("actions", []):
            actions.append(action["id"])
            for name in action.get("templates", []):
                if name not in templates:
                    templates.append(name)
        found[manifest["id"]] = toolEntry(manifest.get("name", manifest["id"]), actions, templates)
    return found


#every tool a profile may name, the key is the tools framework id
knownTools = readKnownTools(toolsDir)


#the ids of every known tool in a stable order
def toolIds():
    ids = []
    for toolId in knownTools:
        ids.append(toolId)
    return ids


#the display name of a tool, or the id when the tool is unknown
def toolName(toolId):
    entry = knownTools.get(toolId)
    if entry is None:
        return toolId
    return entry["name"]


#problems with one tool reference of a profile, empty when it is fine
def toolProblems(ref):
    problems = []
    entry = knownTools.get(ref["tool"])
    if entry is None:
        problems.append(f"unknown tool {ref['tool']}")
        return problems
    for action in ref.get("actions", []):
        if action not in entry["actions"]:
            problems.append(f"tool {ref['tool']} has no action {action}")
    for template in ref.get("templates", []):
        if template not in entry["templates"]:
            problems.append(f"tool {ref['tool']} has no template {template}")
    return problems
