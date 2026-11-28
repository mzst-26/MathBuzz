#picks a tool for a request and fills its params, rules first and a small model call only when it is unclear
import json
import logging
import re

from ..ai.errors import AIUnavailable
from ..ai.fence import fence
from ..ai.fence import untrustedRule
from ..ai.providers import ChatMessage
from ..core.schema import errorText
from ..core.schema import validate
from .cache import MemoCache

log = logging.getLogger("learnanything.tools")
wordSplit = re.compile(r"[^a-z0-9]+")
stopWords = set("""a an the of to in on for and or is it this that me my i you please can could would show
make with as by be at from some how what why""".split())
#a rule pick needs this score and this lead over the next tool
clearScore = 3.0
clearLead = 2.0
#the most tools offered to the model and the most template cards sent with a guide
modelChoices = 4
templateCards = 3


#the words of a text, lower case, without stop words, a plural s is dropped
def words(text):
    found = []
    for word in wordSplit.split(str(text).lower()):
        if not word or word in stopWords:
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        found.append(word)
    return found


#how many keywords a request has, a phrase of several words counts double
def keywordHits(requestWords, requestText, keywordList):
    hits = 0.0
    for keyword in keywordList:
        keyword = keyword.lower()
        if " " in keyword:
            if keyword in requestText:
                hits += 2.0
            continue
        stem = words(keyword)
        if stem and stem[0] in requestWords:
            hits += 1.0
    return hits


#the tool ids and tool.action ids a profile prefers
def profileNames(profile):
    names = []
    if not profile:
        return names
    for item in profile.get("tools", []):
        if isinstance(item, str):
            names.append(item)
        elif isinstance(item, dict) and item.get("tool"):
            names.append(item["tool"])
            for actionId in item.get("actions", []):
                names.append(item["tool"] + "." + actionId)
    return names


#sort key for candidates, highest score first
def scoreOrder(candidate):
    return (-candidate["score"], candidate["tool"], candidate["action"])


#a check for planned params, it validates the template params and runs the tool semantic check
class PlanCheck:

    def __init__(self, registry, module, toolId, actionId, templateIds):
        self.registry = registry
        self.module = module
        self.toolId = toolId
        self.actionId = actionId
        self.templateIds = templateIds

    def run(self, value):
        templateId = value.get("template")
        if templateId not in self.templateIds:
            return [f"template must be one of {', '.join(self.templateIds)}"]
        card = self.registry.template(self.toolId, templateId)
        clean, errors = validate(card["schema"], value.get("params"))
        if errors:
            return ["params: " + errorText(errors)]
        checker = getattr(self.module, "check", None)
        if callable(checker):
            call = {"id": self.actionId, "tool": self.toolId, "template": templateId}
            problems = checker(call, clean)
            if problems:
                return problems
        value["params"] = clean
        return []


#chooses tools and plans their calls
class ToolRouter:

    def __init__(self, registry, ai, memo=None):
        self.registry = registry
        self.ai = ai
        self.memo = memo or MemoCache()

    #rule scores of every installed tool action that matches the request at all
    def scores(self, request, profile=None, context=None):
        context = context or {}
        text = " ".join(words(request))
        requestWords = set(words(request))
        preferred = profileNames(profile)
        subjectWords = set(words(context.get("subject", "")))
        found = []
        for toolId in self.registry.installedIds(context):
            manifest = self.registry.tool(toolId)
            toolHits = keywordHits(requestWords, text, manifest["keywords"])
            for action in manifest["actions"]:
                best = 0.0
                for card in self.registry.templatesFor(toolId, action["id"]):
                    best = max(best, keywordHits(requestWords, text, card["keywords"]))
                score = toolHits + 2.0 * keywordHits(requestWords, text, action["keywords"]) + best
                if score <= 0:
                    continue
                if toolId in preferred:
                    score += 1.5
                if toolId + "." + action["id"] in preferred:
                    score += 1.0
                output = context.get("output")
                if output and (output in action["outputs"] or output in manifest["outputs"]):
                    score += 2.0
                if subjectWords & set(words(" ".join(manifest["subjects"]))):
                    score += 0.5
                found.append({"tool": toolId, "action": action["id"], "score": score})
        found.sort(key=scoreOrder)
        return found

    #pick one tool action for a request, by rules when clear, else one small model call
    async def pickTool(self, request, profile=None, context=None):
        candidates = self.scores(request, profile, context)
        if not candidates:
            return {"tool": None, "action": None, "by": "none", "candidates": []}
        top = candidates[0]
        lead = top["score"]
        if len(candidates) > 1:
            lead = top["score"] - candidates[1]["score"]
        if len(candidates) == 1 or (top["score"] >= clearScore and lead >= clearLead):
            offered = candidates[:modelChoices]
            return {"tool": top["tool"], "action": top["action"], "by": "rules", "candidates": offered}
        offered = candidates[:modelChoices]
        key = self.memo.keyFor("pick", request, offered)
        known = self.memo.get(key)
        if known is not None:
            return dict(known)
        choice = await self.askPick(request, offered)
        if choice is None:
            if top["score"] >= 2.0:
                return {"tool": top["tool"], "action": top["action"], "by": "rules-fallback", "candidates": offered}
            return {"tool": None, "action": None, "by": "none", "candidates": offered}
        pick = {"tool": None, "action": None, "by": "model", "candidates": offered}
        if choice != "none":
            parts = choice.split(".")
            pick["tool"] = parts[0]
            pick["action"] = parts[1]
        self.memo.put(key, pick)
        return dict(pick)

    #one small model call with an enum of the offered tool actions, None when it fails
    async def askPick(self, request, offered):
        choices = []
        lines = []
        for candidate in offered:
            name = candidate["tool"] + "." + candidate["action"]
            choices.append(name)
            action = self.registry.action(candidate["tool"], candidate["action"])
            manifest = self.registry.tool(candidate["tool"])
            lines.append(f"{name}: {action['summary']} ({manifest['summary']})")
        choices.append("none")
        schema = {"title": "ToolPick", "type": "object",
                  "properties": {"choice": {"type": "string", "enum": choices}}, "required": ["choice"]}
        wrapped, tag = fence(request[:1500], "REQUEST")
        system = ("Pick the one tool action that best does the request, or none if no tool helps.\n"
                  + untrustedRule + "\nTools:\n" + "\n".join(lines))
        messages = [ChatMessage("system", system), ChatMessage("user", wrapped)]
        try:
            reply = await self.ai.askJson("intake", schema, messages, temperature=0.0, maxTokens=80)
        except AIUnavailable as error:
            log.info("tool pick fell back to rules: %s", error)
            return None
        return reply["choice"]

    #the template cards of an action, best word overlap with the request first
    def rankTemplates(self, toolId, actionId, request, context=None):
        context = context or {}
        requestWords = set(words(request + " " + context.get("subject", "")))
        text = " ".join(words(request))
        scored = []
        cards = self.registry.templatesFor(toolId, actionId)
        for i in range(len(cards)):
            card = cards[i]
            cardWords = set(words(card["title"] + " " + card["summary"]))
            score = 2.0 * keywordHits(requestWords, text, card["keywords"]) + len(requestWords & cardWords)
            scored.append((-score, i, card))
        scored.sort()
        ranked = []
        for item in scored:
            ranked.append(item[2])
        return ranked

    #the json schema the model fills, exact for every template: one branch per card, so the grammar of a small
    #model can only write the params of the template it picked, never unknown keys or values out of range
    def planSchema(self, cards):
        branches = []
        for card in cards:
            properties = {"template": {"type": "string", "const": card["id"]}, "params": card["schema"]}
            branches.append({"type": "object", "properties": properties, "required": ["template", "params"]})
        if len(branches) == 1:
            out = branches[0]
        else:
            out = {"type": "object", "anyOf": branches}
        return dict(out, title="ToolParams")

    #fill the params of one tool action for a request, one model call with one repair round
    async def planCall(self, toolId, actionId, request, context=None):
        context = context or {}
        action = self.registry.action(toolId, actionId)
        if action is None:
            return {"tool": toolId, "action": actionId, "error": "Unknown tool or action"}
        cards = self.rankTemplates(toolId, actionId, request, context)[:templateCards]
        ids = []
        for card in cards:
            ids.append(card["id"])
        key = self.memo.keyFor("plan", toolId, actionId, request, context.get("subject", ""), ids)
        known = self.memo.get(key)
        if known is not None:
            return json.loads(json.dumps(known))
        module = self.registry.runModule(toolId)
        if module is None:
            return {"tool": toolId, "action": actionId, "error": "The tool integration is broken"}
        checker = PlanCheck(self.registry, module, toolId, actionId, ids)
        manifest = self.registry.tool(toolId)
        guide = self.registry.toolGuide(toolId, actionId, ids)
        system = (f"You fill the parameters of the {manifest['name']} tool ({actionId}). Read the guide, pick the "
                  "best template and give its params as JSON. Never write code, only values the schema allows.\n"
                  + untrustedRule + "\n\n" + guide)
        wrapped, tag = fence(request[:3000], "REQUEST")
        user = wrapped
        if context.get("subject"):
            user = f"Subject: {str(context['subject'])[:200]}\n" + wrapped
        messages = [ChatMessage("system", system), ChatMessage("user", user)]
        try:
            reply = await self.ai.askJson("edit", self.planSchema(cards), messages, check=checker.run,
                                          temperature=0.1, maxTokens=1500)
        except AIUnavailable as error:
            return {"tool": toolId, "action": actionId, "error": str(error)[:300]}
        plan = {"tool": toolId, "action": actionId, "template": reply["template"], "params": reply["params"],
                "by": "model"}
        self.memo.put(key, plan)
        return json.loads(json.dumps(plan))
