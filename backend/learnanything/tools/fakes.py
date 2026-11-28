#fake model replies for tool picking and params, used by the tests and the demo mode
import json
import re

from ..ai.fake.words import keywords

examplePattern = re.compile(r"Example params for ([A-Za-z0-9]+): (\{.*\})")


#the choice whose words overlap the request most, never none when a tool fits a little
def pickReply(request):
    schema = request["schema"] or {}
    choices = schema.get("properties", {}).get("choice", {}).get("enum", ["none"])
    wanted = set(keywords(request["user"]))
    best = "none"
    bestScore = -1
    for choice in choices:
        if choice == "none":
            continue
        parts = set(re.split(r"[^a-z0-9]+", choice.lower()))
        score = len(parts & wanted)
        if score > bestScore:
            best = choice
            bestScore = score
    return {"choice": best}


#the example params of the first offered template, read from the guide in the prompt
def paramsReply(request):
    schema = request["schema"] or {}
    #several templates come as one schema branch each
    if schema.get("anyOf"):
        schema = schema["anyOf"][0]
    template = schema.get("properties", {}).get("template", {})
    templateId = template.get("const")
    if templateId is None:
        templateId = template.get("enum", [""])[0]
    examples = {}
    for line in request["system"].splitlines():
        match = examplePattern.match(line.strip())
        if match:
            examples[match.group(1)] = json.loads(match.group(2))
    return {"template": templateId, "params": examples.get(templateId, {})}


responders = {"ToolPick": pickReply, "ToolParams": paramsReply}
