#fake replies for explainer videos, a plan, a scene filled from the page content and a critic that keeps
#test switches on the provider, videoBadPlan and videoBadScenes give invalid replies and videoCriticRedo
#makes the critic ask for a redo, true is always and a number is that many times, videoDelay is in provider.py
import re

from ...orchestrator import recipes
from ...orchestrator.speak import speakIssues
from ...orchestrator.speak import speakable

unitLine = re.compile(r"^\[([A-Za-z0-9_-]+)\]\s*(.*)$")
#the start of a unit text and the kind it stands for, the last one that fits wins
kindStarts = (("eq", "equation: "), ("work", "worked example: "), ("table", "table "),
              ("check", "question the page asks"), ("code", "code:"), ("figure", "figure on the page: "))
#test switches, each has a camel case name and the old snake case name
switchNames = {"videoBadPlan": "video_bad_plan", "videoBadScenes": "video_bad_scenes",
               "videoCriticRedo": "video_critic_redo"}


#the text inside the fence with a label
def fencedText(text, label):
    m = re.search(r"<<<(" + label + r"-[0-9a-f]{8})\n(.*?)\n\1>>>", text, re.S)
    if m:
        return m.group(2)
    return ""


#a switch a test set on the provider, under its camel case or its old name
def switchOf(provider, name, default):
    value = getattr(provider, name, None)
    if value is None:
        value = getattr(provider, switchNames[name], None)
    if value is None:
        return default
    return value


#the kind of a unit from the text after its id
def kindOf(rest):
    kind = "step"
    for k, start in kindStarts:
        if rest.startswith(start):
            kind = k
    return kind


#the terms of an equation unit as pairs of term and meaning
def termPairs(text):
    pairs = []
    if not text:
        return pairs
    for x in text.split("; "):
        if " = " in x:
            pairs.append(tuple(x.split(" = ", 1)))
    return pairs


#fill the extra fields of each unit, a step has a title and a body, an equation has tex, say and terms
def finishUnit(u):
    if u["kind"] == "step":
        u["title"] = ""
        if u["text"].startswith("step: "):
            u["title"] = u["text"][6:]
        body = " ".join(u["lines"]).strip()
        if not body and not u["title"]:
            body = u["text"]
        u["body"] = body
    if u["kind"] == "eq":
        m = re.match(r"equation: (.*?)(?:\s{2}\(read aloud: (.*?)\))?(?:\s{2}\(terms: (.*)\))?$", u["text"])
        if m:
            u["tex"] = m.group(1)
            u["say"] = m.group(2) or ""
            u["terms"] = termPairs(m.group(3))
        else:
            u["tex"] = u["text"][10:]
            u["say"] = ""
            u["terms"] = []
    if u["kind"] == "work":
        m = re.match(r"worked example: (.*?)(?:\s{2}\(read aloud: (.*?)\))?$", u["text"])
        if m:
            u["body"] = m.group(1)
            u["say"] = m.group(2) or ""
        else:
            u["body"] = u["text"]
            u["say"] = ""
    if u["kind"] == "check":
        u["body"] = u["text"].split("): ", 1)[-1]


#the units of the content as the planner prompt shows them, one per bracketed id
def parseUnits(content):
    units = []
    cur = None
    for line in content.splitlines():
        m = unitLine.match(line)
        if m:
            cur = {"uid": m.group(1), "kind": kindOf(m.group(2)), "text": m.group(2), "lines": []}
            units.append(cur)
        elif cur is not None:
            cur["lines"].append(line)
    for u in units:
        finishUnit(u)
    return units


#maths and markup turned into plain text
def cleanText(s):
    s = re.sub(r"\$([^$]*)\$", r"\1", s or "")
    s = re.sub(r"\\(times|cdot)", "×", s)
    s = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", s)
    return re.sub(r"[{}\\]", "", s).replace("**", "")


#the whole sentences of a text that can be read aloud
def sentencesOf(text):
    out = []
    for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", cleanText(text)):
        s = speakable(x.strip())
        if 4 <= len(s.split()) <= 30 and not speakIssues(s):
            out.append(s)
    return out


#a title cut to a few words without its step number
def shortTitle(t, words=6):
    t = re.sub(r"^(step|tool|stage)\s*[\w.]*\s*[:.–-]\s*", "", cleanText(t), flags=re.I).replace(":", " ")
    return " ".join(t.split()[:words]).strip(" ,.") or "The idea"


#the units of one kind
def ofKind(units, kind):
    out = []
    for u in units:
        if u["kind"] == kind:
            out.append(u)
    return out


#the first unit of a kind that passes a test of its terms, or None
def firstOf(units, kind, needTerms=False):
    for u in units:
        if u["kind"] != kind:
            continue
        if needTerms and len(u.get("terms") or []) < 2:
            continue
        return u
    return None


#the recipes a plan may use, from the schema of the plan call
def planRecipes(schema):
    items = ((schema or {}).get("properties", {}).get("scenes", {}).get("items", {}))
    found = items.get("properties", {}).get("recipe", {}).get("enum")
    return found or ["key-point"]


#builds the scenes of a fake plan
class PlanBuilder:

    def __init__(self, enum):
        self.enum = enum
        self.scenes = []

    def has(self, recipe):
        return recipe in self.enum

    #the general scene of this plan, key-point, or the first offered recipe when a maths video has no key-point
    def general(self):
        if self.has("key-point"):
            return "key-point"
        for rid in ("equation-parts", "formula-callouts", "words-to-symbols", "table-read"):
            if self.has(rid):
                return rid
        return self.enum[0]

    def add(self, title, move, recipe, idea, uses):
        last = None
        if self.scenes:
            last = self.scenes[-1]["recipe"]
        if recipe == "key-point":
            recipe = self.general()
            #a maths plan never repeats a recipe in a row, the next offered one is used instead
            if recipe == last and recipe != "key-point":
                for other in self.enum:
                    if other != last:
                        recipe = other
                        break
        if self.has(recipe) and (last is None or last != recipe or recipe == "key-point"):
            self.scenes.append({"title": title, "move": move, "recipe": recipe, "idea": idea, "uses": uses})


#no two scenes in a row with the same recipe (key-point may repeat), a repeat takes another offered recipe
def spreadRecipes(scenes, enum):
    for i in range(1, len(scenes)):
        rid = scenes[i]["recipe"]
        if rid == "key-point" or rid != scenes[i - 1]["recipe"]:
            continue
        after = ""
        if i + 1 < len(scenes):
            after = scenes[i + 1]["recipe"]
        for other in enum:
            if other not in (rid, after):
                scenes[i]["recipe"] = other
                break


#the topic of the first step as a short phrase
def topicOf(steps):
    first = "this idea"
    if steps and steps[0].get("title"):
        first = steps[0]["title"]
    topic = shortTitle(first, 5)
    topic = re.sub(r"^(what|how|why)\s+|\s+(means|is|works)$", "", topic, flags=re.I).strip()
    return topic or "this idea"


#the first sentence of a step body, or a default text
def firstSentence(st, default):
    found = sentencesOf(st["body"])
    if found:
        return found[0][:200]
    return default


#the key point scenes of the first steps, enough of them to cover at least half
def addStepScenes(builder, steps, topic, stepScope):
    need = (len(steps) + 1) // 2
    first = 2
    if stepScope:
        first = 1
    for st in steps[:max(first, need)]:
        title = shortTitle(st["title"] or topic)
        builder.add(title, "picture", "key-point", firstSentence(st, f"The idea of {topic}."), [st["uid"]])


#the plan a fake planner writes for the content
def makePlan(user, schema, bad=False):
    if bad:
        return {"scenes": "not a plan"}
    units = parseUnits(fencedText(user, "CONTENT"))
    stepScope = "ONE STEP" in user
    builder = PlanBuilder(planRecipes(schema))
    steps = ofKind(units, "step")
    eq = firstOf(units, "eq", True)
    table = firstOf(units, "table")
    work = firstOf(units, "work")
    check = firstOf(units, "check")
    topic = topicOf(steps)
    lo, hi = (3, 6)
    if stepScope:
        lo, hi = (1, 3)
    if not stepScope and builder.has("problem-hook"):
        uses = []
        if steps:
            uses = [steps[0]["uid"]]
        builder.add("The question to answer", "question", "problem-hook", f"Why we need {topic.lower()} at all.", uses)
    addStepScenes(builder, steps, topic, stepScope)
    if eq and builder.has("formula-callouts"):
        builder.add("The equation, part by part", "notation", "formula-callouts",
                    "What each part of the equation means.", [eq["uid"]])
    elif table and builder.has("table-read"):
        builder.add("Reading the table", "example", "table-read", "What the table shows, row by row.", [table["uid"]])
    anyEq = firstOf(units, "eq")
    if work:
        builder.add("The worked example", "numbers", "key-point", "The page's worked example, one step at a time.",
                    [work["uid"]])
    elif anyEq and not eq:
        builder.add("The equation from the page", "notation", "key-point", "What the page's equation says.",
                    [anyEq["uid"]])
    scenes = builder.scenes
    if check and not stepScope and builder.has("check-question") and len(scenes) < hi:
        builder.add("Check yourself", "summary", "check-question", "A question to answer before reading on.",
                    [check["uid"]])
    keyPoints = 0
    for x in scenes:
        if x["recipe"] == builder.general():
            keyPoints += 1
    for st in steps[keyPoints:]:
        if len(scenes) >= lo:
            break
        builder.add(shortTitle(st["title"] or "Next idea"), "mechanism", "key-point",
                    firstSentence(st, "The next idea."), [st["uid"]])
    fillerTitles = ["The big picture", "Why it matters", "Putting it together"]
    while len(scenes) < lo:
        filler = builder.general()
        if scenes and filler != "key-point":
            filler = builder.enum[len(scenes) % len(builder.enum)]
            if filler == scenes[-1]["recipe"]:
                filler = builder.enum[(len(scenes) + 1) % len(builder.enum)]
        scenes.append({"title": fillerTitles[len(scenes) % 3], "move": "summary", "recipe": filler,
                       "idea": f"How {topic.lower()} fits together.", "uses": []})
    while len(scenes) > hi:
        drop = scenes[-1]
        for x in scenes:
            if x["recipe"] in ("problem-hook", "check-question"):
                drop = x
                break
        scenes.remove(drop)
    if "This is a NEW version" in user and len(scenes) > 1:
        if stepScope:
            scenes = list(reversed(scenes))
        else:
            scenes = [scenes[0]] + list(reversed(scenes[1:]))
    spreadRecipes(scenes, builder.enum)
    seen = set()
    for s in scenes:
        while s["title"].lower() in seen:
            s["title"] = (s["title"] + " again")[:48]
        seen.add(s["title"].lower())
    takeaways = []
    for st in steps:
        for s in sentencesOf(st["body"])[:1]:
            if len(s) <= 160:
                takeaways.append(s)
    takeaways = takeaways[:3]
    fillerTakeaways = ["Each step builds on the one before it.", "Try explaining the idea back in your own words."]
    while len(takeaways) < 2:
        takeaways.append(fillerTakeaways[len(takeaways)])
    return {"learner_question": f"What is {topic.lower()} and how is it used?",
            "key_insight": f"{topic} in plain words first.", "misconception": "",
            "example": "the page's own example", "hook": f"What is {topic.lower()}, and why does it matter here?",
            "scenes": scenes, "takeaways": takeaways}


#the slots of the nearest filled example of a recipe, a help for the shape of the fill
def exampleSlots(recipe, text):
    found = recipes.nearestExamples(recipe, text, 1)
    if found:
        return found[0].get("slots") or {}
    return {}


#fills the slots of a recipe by walking its json schema, with sentences and labels of the content
class Filler:

    def __init__(self, units, uses, offset):
        used = []
        for u in units:
            if u["uid"] in uses:
                used.append(u)
        if not used:
            used = units
        rest = []
        for u in units:
            if u not in used:
                rest.append(u)
        pool = []
        for u in used + rest:
            if u["kind"] == "step":
                pool.extend(sentencesOf(u.get("body", "")))
            elif u["kind"] in ("work", "eq"):
                pool.extend(sentencesOf(u.get("say", "")))
        self.says = pool or ["This part of the page builds one idea step by step."]
        self.si = offset
        labels = []
        for u in units:
            if u["kind"] == "step" and u.get("title"):
                labels.append(shortTitle(u["title"], 3))
        for u in units:
            for term, meaning in u.get("terms") or []:
                labels.append(cleanText(meaning))
        kept = []
        for x in labels:
            if x:
                kept.append(x)
        self.labels = kept or ["The idea", "The example", "The result"]
        self.li = 0
        #the questions of the page are not facts, never their numbers
        nums = []
        for u in units:
            if u["kind"] != "check":
                nums.extend(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", cleanText(u["text"])))
        self.nums = nums or ["1", "2"]
        self.ni = 0
        eqs = ofKind(units, "eq")
        self.tex = ""
        if eqs:
            self.tex = eqs[0]["tex"]
        self.terms = []
        for u in eqs:
            for term, meaning in u.get("terms") or []:
                self.terms.append(term)

    def say(self):
        s = self.says[self.si % len(self.says)]
        self.si += 1
        return s

    def label(self, n):
        s = self.labels[self.li % len(self.labels)]
        self.li += 1
        if len(s) > n:
            return s[:n].rsplit(" ", 1)[0]
        return s

    def num(self):
        s = self.nums[self.ni % len(self.nums)]
        self.ni += 1
        return s

    def listValue(self, key, sch, ex):
        items = sch.get("items", {})
        lo = sch.get("minItems", 1)
        hi = sch.get("maxItems", 3)
        have = lo
        if isinstance(ex, list) and ex:
            have = len(ex)
        n = max(lo, min(hi, have))
        out = []
        for i in range(n):
            item = None
            if isinstance(ex, list) and i < len(ex):
                item = ex[i]
            out.append(self.value(key, items, item))
        return out

    def objectValue(self, sch, ex):
        out = {}
        for k in sch.get("properties", {}):
            item = None
            if isinstance(ex, dict):
                item = (ex or {}).get(k)
            out[k] = self.value(k, sch["properties"][k], item)
        return out

    def value(self, key, sch, ex):
        if "enum" in sch:
            if ex in sch["enum"]:
                return ex
            return sch["enum"][0]
        if sch.get("type") == "array":
            return self.listValue(key, sch, ex)
        if sch.get("type") == "object":
            return self.objectValue(sch, ex)
        mx = int(sch.get("maxLength", 40))
        if key.startswith("say"):
            return self.say()
        if sch.get("pattern"):
            return self.num()
        if key in ("pic", "art") or key.endswith("_pic"):
            if isinstance(ex, str) and ex:
                return ex
            return "light-bulb"
        if key == "expr":
            first = self.num()
            second = self.num()
            return f"{first} × {second}"
        if key in ("formula", "tex") and self.tex and len(self.tex) <= mx:
            return self.tex
        if key in ("sym", "part") and self.terms:
            return cleanText(self.terms[self.li % len(self.terms)])[:mx]
        if key == "question":
            return f"Which of these is {self.label(30).lower()}?"[:mx]
        return self.label(mx)


#the first match of a pattern in the prompt, or a default group
def groupOf(pattern, user, default):
    m = re.search(pattern, user, re.M)
    if m:
        return m.group(1)
    return default


#the slots a fake model writes for one scene
def makeScene(user, schema, bad=False):
    if bad:
        return {"say_main": "Bad"}
    recipe = groupOf(r"^Recipe: ([a-z0-9-]+)$", user, "key-point")
    uses = re.findall(r"[A-Za-z0-9_-]+", groupOf(r"^Build it on these parts of the content: (.+)\.$", user, ""))
    idx = int(groupOf(r"^Fill scene (\d+)\b", user, "1")) - 1
    units = parseUnits(fencedText(user, "CONTENT"))
    offset = idx * 2
    if "The earlier version of this scene" in user:
        offset += 3
    filler = Filler(units, uses, offset)
    example = exampleSlots(recipe, user[-1500:])
    return filler.value("", schema or {"type": "object", "properties": {}}, example)


#the review of the fast model, keep unless a test asked for a redo
def makeCritic(provider):
    n = switchOf(provider, "videoCriticRedo", 0)
    if n:
        if not isinstance(n, bool):
            name = "videoCriticRedo"
            if getattr(provider, "videoCriticRedo", None) is None:
                name = "video_critic_redo"
            setattr(provider, name, n - 1)
        return {"teaches_idea": False, "wrong_claims": ["it says the opposite of the content"],
                "invented": ["ten immediate rewards"], "verdict": "redo"}
    return {"teaches_idea": True, "wrong_claims": [], "invented": [], "verdict": "keep"}


#the reply to one video call by schema title, the provider keeps the delay of each call
def respond(title, user, schema, provider):
    if title == "VideoCritic":
        return makeCritic(provider)
    if title == "VideoPlan":
        return makePlan(user, schema, bad=switchOf(provider, "videoBadPlan", False))
    return makeScene(user, schema, bad=switchOf(provider, "videoBadScenes", False))


#the fake provider calls this with the request dict of one video call
def videoReply(request):
    return respond(request["title"], request["user"], request["schema"], request["provider"])


responders = {"VideoPlan": videoReply, "VideoScene": videoReply, "VideoCritic": videoReply}
