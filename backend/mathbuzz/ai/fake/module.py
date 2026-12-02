#fake replies for writing a module, they read the plain lines the module prompts carry and return rich valid drafts
import re

from .sections import codeSection
from .sections import sectionOne
from .sections import sectionThree
from .sections import sectionTwo
from .words import keywords

skipWords = {"want", "like", "need", "help", "please", "coursework", "module", "course", "using", "make"}
extraWords = ["foundations", "methods", "models", "practice", "analysis", "evaluation", "design", "theory",
              "algorithms", "applications", "examples", "systems"]


#the text inside the fence with this label, or an empty text
def fenced(text, label):
    match = re.search(r"<<<(" + label + r"-[0-9a-f]{8})\n(.*?)\n\1>>>", text, re.S)
    if match:
        return match.group(2)
    return ""


#the main words of a text, longer than three letters
def mainWords(text, n):
    out = []
    for k in keywords(text, n * 3):
        if len(k) > 3 and k not in skipWords:
            out.append(k)
    return out[:n]


#the text of a line that starts with a prefix, or an empty text
def lineAfter(text, prefix):
    match = re.search(r"^" + re.escape(prefix) + r"\s*(.*)$", text, re.M)
    if match:
        return match.group(1).strip()
    return ""


#the concept keys and names in the concepts fence
def conceptsOf(user):
    return re.findall(r"^- ([a-z0-9\-]+): ([^.\n]+)", fenced(user, "CONCEPTS"), re.M)


#the code language the prompt names
def codeLanguageOf(user):
    match = re.search(r"Code language: ([a-z0-9+#]+)", user)
    if match:
        return match.group(1)
    return ""


#the two concepts of a fake unit
def unitConcepts(i, a, b, previous):
    ka = f"{a}-u{i + 1}"
    kb = f"{b}-u{i + 1}"
    return [{"key": ka, "name": f"{a.capitalize()} basics", "summary": f"What {a} means and when it is used.",
             "prerequisites": previous[-1:], "misconceptions": [f"Thinking {a} and {b} are the same thing"]},
            {"key": kb, "name": f"Using {b}", "summary": f"How to apply {b} to a small example.",
             "prerequisites": [ka], "misconceptions": [f"Applying {b} without checking its assumptions"]}]


#a blueprint of five units from the words of the request and the materials
def blueprintText(user):
    request = fenced(user, "REQUEST")
    docs = fenced(user, "DOCUMENTS")
    docPages = []
    for p in re.findall(r"^\[\d+\] .+? \((\d+) pages\)", docs, re.M):
        docPages.append(int(p))
    prefs = lineAfter(user, "Today is").split("Student preferences:")[-1]
    match = re.search(r"code_language=([a-z0-9+#]+)", prefs)
    lang = "python"
    if match:
        lang = match.group(1)
    if lang == "none":
        lang = ""
    kws = mainWords(request + "\n" + docs, 10)
    topic = " ".join(kws[:2]).strip() or "the topic"
    words = []
    for w in kws + extraWords:
        if w not in words:
            words.append(w)
    titles = [f"{topic.capitalize()}: the big picture", f"{words[1].capitalize()} step by step",
              f"Working with {words[2]}", f"{words[3].capitalize()} and {words[4]}", f"Lab: {topic} in practice"]
    units = []
    previous = []
    for i in range(len(titles)):
        t = titles[i]
        a = words[(2 * i) % len(words)]
        b = words[(2 * i + 1) % len(words)]
        concepts = unitConcepts(i, a, b, previous)
        previous = [concepts[1]["key"]]
        d = -1
        pages = 0
        if docPages:
            d = i % len(docPages)
            pages = docPages[d]
        short = "Lab"
        kind = "lab"
        if i < 4:
            short = t.split(":")[0][:24]
        if i != 4:
            kind = "lesson"
        start = 0
        if pages:
            start = 1
        units.append({"title": t, "short": short, "kind": kind, "summary": f"Unit {i + 1}: {t.lower()}.",
                      "concepts": concepts, "goals": [0], "document": d, "page_start": start, "page_end": pages})
    due = re.search(r"\b(20\d\d-\d\d-\d\d)\b", request)
    kind = "milestone"
    if "exam" in request.lower():
        kind = "exam"
    dueText = ""
    if due:
        dueText = due.group(1)
    goal = {"title": f"Explain and apply {topic}", "kind": kind,
            "description": f"Answer questions on {topic} and use it on a new problem.", "due": dueText, "weight": 0}
    materials = ""
    if docPages:
        materials = " and materials"
    return {"title": topic.title()[:60], "subtitle": f"From first ideas to {words[3]} in practice",
            "lead": f"Learn {topic} from plain words to worked examples and code. Built from your request{materials}.",
            "level": "intermediate", "code_language": lang, "goals": [goal], "units": units}


#an outline of three teaching sections, a code section when there is a language, a cheat sheet and a quiz
def outlineText(user):
    module = fenced(user, "MODULE")
    match = re.search(r"^Unit \d+: (.+?) \((?:lesson|lab)\)$", module, re.M)
    unitTitle = "This unit"
    if match:
        unitTitle = match.group(1)
    cs = conceptsOf(user) or [("idea", "The idea")]
    lang = codeLanguageOf(user)
    k = []
    n = []
    for key, name in cs:
        k.append(key)
        n.append(name)
    secs = [
        {"id": "big-idea", "nav": "The big idea", "kind": "teach",
         "heading": f"{n[0]} turns a vague question into one you can compute", "lead": "Plain words first.",
         "focus": f"What {n[0]} is, with a small numeric example.", "concepts": k[:1], "page_start": 1,
         "page_end": 1, "visual_hint": "cycle",
         "steps": [f"What {n[0].lower()} means in plain words", "The rule as an equation, with one worked example"]},
        {"id": "weighting", "nav": "Weighting", "kind": "teach",
         "heading": "Later terms count less, so the total stays finite", "lead": "From one example to the formula.",
         "focus": "A discounted sum, worked by hand.", "concepts": k[-1:], "page_start": 1, "page_end": 2,
         "visual_hint": "plot with a slider",
         "steps": ["A discounted sum, worked by hand", "What changes as gamma changes"]},
        {"id": "in-steps", "nav": "In small steps", "kind": "teach",
         "heading": f"{n[-1]} is a loop of small, checkable updates", "lead": "The method as staged code.",
         "focus": "Walk through the update code stage by stage.", "concepts": k, "page_start": 2, "page_end": 2,
         "visual_hint": "code with stages", "steps": ["The sum as a loop", "Predict the total, then check it"]},
    ]
    if lang:
        secs.append({"id": "code", "nav": "Code walkthrough", "kind": "code",
                     "heading": f"In {lang.capitalize()}: the discounted sum, line by line",
                     "lead": "The idea as code you can run, then write it yourself.", "focus": "Code + exercise.",
                     "concepts": k[-1:], "page_start": 0, "page_end": 0, "visual_hint": "process"})
    secs.append({"id": "cheatsheet", "nav": "Cheat sheet", "kind": "cheatsheet", "heading": "Cheat sheet"})
    secs.append({"id": "quiz", "nav": "Quiz", "kind": "quiz", "heading": "Check yourself"})
    return {"title": unitTitle, "lead": f"What {unitTitle.lower()} is for, built from plain words to a worked "
                                        f"example and code. By the end you can compute one by hand.",
            "tags": ["reinforcement-learning", "markov-decision-processes"], "sections": secs}


#the draft of the section the prompt asks for
def draftFor(user):
    index = int(lineAfter(user, "Write section").rstrip(".") or 1)
    kind = lineAfter(user, "Section kind:") or "teach"
    cs = conceptsOf(user) or [("idea", "The idea")]
    keys = (lineAfter(user, "Concept keys:") or cs[0][0]).split(", ")
    name = dict(cs).get(keys[0], cs[0][1])
    key = keys[0]
    lang = codeLanguageOf(user) or "python"
    if kind == "code":
        return codeSection(key, name, lang)
    if index == 2:
        return sectionTwo(key, name)
    if index >= 3:
        return sectionThree(key, name, lang)
    return sectionOne(key, name)


#a section draft with a summary, a draft that knows earlier sections refers back to them
def sectionText(user):
    d = draftFor(user)
    head = lineAfter(user, "Heading:")
    d["summary"] = ""
    if head:
        d["summary"] = f"Taught that {head[0].lower() + head[1:]}."
    if "<<<EARLIER-" in user:
        for st in d["steps"]:
            for b in st["blocks"]:
                if b.get("type") == "md":
                    b["text"] = "Building on the section before: " + b["text"]
                    return d
    return d


#a cheat sheet with a row per concept and two formula rows
def cheatsheetText(user):
    cs = conceptsOf(user) or [("idea", "The idea")]
    rows = []
    for key, name in cs:
        rows.append([name, f"What {name.lower()} means and how to use it", "When the question asks about it"])
    rows.append(["Discounted sum", "$G = \\sum_k \\gamma^k r_k$", "Adding terms that matter less later"])
    rows.append(["Discount", "$0 \\le \\gamma \\le 1$", "Choosing how far ahead to look"])
    return {"columns": ["Idea", "Formula or fact", "Use it when"], "rows": rows}


#a plan with every field at its default and the action given
def planOf(action, reply, **fields):
    plan = {"action": action, "unit": 0, "goal": 0, "section": "", "title": "", "summary": "", "instructions": "",
            "pref_key": "", "pref_value": "", "goal_kind": "milestone", "goal_due": "", "concepts": [], "reply": reply}
    plan.update(fields)
    return plan


#a new unit on a topic with one concept
def addUnitPlan(topic):
    title = topic[:1].upper() + topic[1:]
    key = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:40] or "new-topic"
    concept = {"key": key, "name": title, "summary": f"What {topic} is and how to use it.", "prerequisites": [],
               "misconceptions": [f"Confusing {topic} with a simpler idea"]}
    return planOf("add_unit", f"I'll add a unit on {topic} at the end of the module and write it now.", title=title,
                  summary=f"A unit on {topic}.", concepts=[concept])


#the edit the student asks for, by a few patterns
def editPlanText(user):
    req = fenced(user, "STUDENT").strip()
    low = req.lower()
    m = re.search(r"add (?:a )?unit (?:on|about) (.+)", req, re.I)
    if m:
        return addUnitPlan(m.group(1).strip().rstrip("."))
    m = re.search(r"(?:remove|delete) unit (\d+)", low)
    if m:
        return planOf("remove_unit", f"I've removed unit {m.group(1)}.", unit=int(m.group(1)))
    m = re.search(r"(?:remove|delete) goal (\d+)", low)
    if m:
        return planOf("remove_goal", f"I've removed goal {m.group(1)}.", goal=int(m.group(1)))
    m = re.search(r"rename unit (\d+) to (.+)", req, re.I)
    if m:
        return planOf("update_unit", "Renamed the unit.", unit=int(m.group(1)), title=m.group(2).strip().rstrip("."))
    m = re.search(r"move goal (\d+) to (20\d\d-\d\d-\d\d)", low)
    if m:
        return planOf("update_goal", f"Goal {m.group(1)} is now due on {m.group(2)}.", goal=int(m.group(1)),
                      goal_due=m.group(2))
    m = re.search(r"add (?:a )?goal:?\s*(.+)", req, re.I)
    if m:
        return goalPlan(m.group(1).strip().rstrip("."), low)
    m = re.search(r"use (matlab|python|r|julia|javascript|java|c\+\+)\b", low)
    if m:
        lang = m.group(1)
        shown = lang
        if lang == "matlab":
            shown = lang.upper()
        return planOf("set_pref", f"From now on, code will be in {shown}.", pref_key="code_language", pref_value=lang)
    m = re.search(r"rename (?:the module )?to (.+)", req, re.I)
    if m:
        return planOf("rename_module", "Renamed the module.", title=m.group(1).strip().rstrip("."))
    return rewritePlan(req, low)


#a new goal, an exam when the request says so
def goalPlan(title, low):
    due = re.search(r"\b(20\d\d-\d\d-\d\d)\b", title)
    kind = "milestone"
    if "exam" in low:
        kind = "exam"
    dueText = ""
    if due:
        dueText = due.group(1)
    return planOf("add_goal", f"I've added the goal: {title}.", title=title[:80], goal_kind=kind, goal_due=dueText)


#a rewrite of a unit or one of its sections, else an answer
def rewritePlan(req, low):
    m = re.search(r"(?:simpler|regenerate|rewrite|redo).*?unit (\d+)", low)
    if not m:
        m = re.search(r"unit (\d+).*(?:simpler|regenerate|rewrite|redo)", low)
    if not m:
        return planOf("answer", "This module is built from your request. Ask me to add a unit, change a section or "
                                "add a goal.")
    unit = int(m.group(1))
    sec = re.search(r"section ([a-z0-9\-]+)", low)
    if sec:
        return planOf("regenerate_section", f"I'll rewrite that section of unit {unit}.", unit=unit,
                      section=sec.group(1), instructions=req)
    return planOf("regenerate_unit", f"I'll rewrite unit {unit} with that in mind.", unit=unit, instructions=req)


def moduleBlueprint(request):
    return blueprintText(request["user"])


def unitOutline(request):
    return outlineText(request["user"])


def sectionDraft(request):
    return sectionText(request["user"])


def cheatSheetDraft(request):
    return cheatsheetText(request["user"])


def editPlan(request):
    return editPlanText(request["user"])


#the replies of this file by schema title
responders = {"ModuleBlueprint": moduleBlueprint, "UnitOutline": unitOutline, "SectionDraft": sectionDraft,
              "CheatSheetDraft": cheatSheetDraft, "EditPlan": editPlan}
