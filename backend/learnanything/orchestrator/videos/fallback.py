#scenes and plans built by code from the own content of the page, used when the model gave nothing valid
import re

from ..video_numbers import clip
from ..video_numbers import splitSentences

texWords = [(r"\\times", "×"), (r"\\cdot", "·"), (r"\\div", "÷"), (r"\\approx", "≈"), (r"\\le(q)?\b", "≤"),
            (r"\\ge(q)?\b", "≥"), (r"\\left|\\right", ""), (r"\\,|\;|\\!|~", " ")]
#the order in which the kinds of unit are tried for a recipe, by group of recipes
tableFirst = ("table-read", "q-table", "confusion-matrix", "compare-two")
equationFirst = ("equation-parts", "formula-callouts", "words-to-symbols")
workFirst = ("worked-calc", "weighted-sum", "count-to-prob", "running-mean")


#latex in page text turned into readable label text
def texText(s):
    t = str(s or "")
    for a, b in texWords:
        t = re.sub(a, b, t)
    for i in range(3):
        t = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", t)
        t = re.sub(r"\\(?:mathbf|mathrm|text|textbf|operatorname|mathit|boldsymbol)\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\([A-Za-z]+)", r"\1", t).replace("$", "").replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", t).strip()


#the whole sentences of a text that can be read aloud
def sentencesOf(rec, text):
    out = []
    for x in splitSentences(texText(text)):
        s = rec.speakable(x)
        n = len(s.split())
        if 4 <= n <= 32 and not rec.speakIssues(s):
            out.append(s)
    return out


#the order of unit kinds to try for the recipe a scene was planned with
def kindOrder(want):
    if want in equationFirst:
        return ["eq", "work", "table", "step"]
    if want in workFirst:
        return ["work", "table", "eq", "step"]
    if want not in tableFirst:
        return ["step", "work", "eq", "table"]
    return ["table", "eq", "work", "step"]


#scenes built by code from the content, best first, as pairs of recipe id and slots
def fallbackCandidates(rec, facts, sc):
    used = []
    for u in facts.units:
        if u["uid"] in (sc.get("uses") or []):
            used.append(u)
    pools = [facts.units]
    if used:
        pools = [used, facts.units]
    out = []
    order = kindOrder(sc.get("recipe", ""))
    for pool in pools:
        for kind in order:
            for u in pool:
                if u["kind"] != kind:
                    continue
                s = fallbackSlots(rec, u, sc, facts)
                if s:
                    out.append(s)
    return out


#a table scene, one row at a time
def tableScene(rec, u):
    cols = []
    for c in u.get("columns", [])[:4]:
        cols.append(clip(texText(c), 16))
    rows = []
    for r in u.get("rows", []):
        if len(r) >= len(cols):
            rows.append(r[:len(cols)])
    rows = rows[:5]
    if len(cols) < 2 or len(rows) < 2:
        return None
    outCols = []
    for c in cols:
        outCols.append({"name": c or "-"})
    outRows = []
    for r in rows:
        cells = []
        for c in r:
            cells.append({"v": clip(texText(c), 18) or "-"})
        first = cols[0].lower() or "the first column"
        line = f"In this row, {first} is {texText(r[0])}"
        if len(r) > 1:
            line += f" and {cols[1].lower()} is {texText(r[1])}"
        outRows.append({"cells": cells, "say": rec.speakable(line + ".")})
    return "table-read", {
        "columns": outCols, "rows": outRows,
        "say_intro": "Here is the table from the page, one row at a time.",
        "say_end": "Compare the rows to see the pattern in the table."}


#an equation scene, part by part from the term meanings of the page
def equationScene(rec, u):
    terms = []
    for t in u.get("terms") or []:
        if t.get("term") and t.get("meaning"):
            terms.append(t)
    terms = terms[:3]
    tex = str(u.get("text") or "").strip().strip("$")
    if len(terms) < 2 or not tex or len(tex) > 90:
        return None
    said = sentencesOf(rec, u.get("say") or "")
    icons = ["key", "data", "gauge"]
    parts = []
    for i in range(len(terms)):
        t = terms[i]
        name = rec.speakable(texText(t["term"]), part=True) or "this part"
        meaning = texText(t["meaning"]).rstrip(".")
        parts.append({"icon": icons[i], "part": clip(texText(t["term"]), 14), "means": clip(texText(t["meaning"]), 40),
                      "say": rec.speakable(f"Here, {name} is {meaning}")})
    end = "Read the equation once more, one part at a time."
    if said:
        end = said[0]
    return "formula-callouts", {"formula": tex, "parts": parts,
                                "say_formula": "Here is the rule from the page, written as an equation.",
                                "say_end": end}


#a worked example scene as a key point
def workScene(rec, u):
    said = sentencesOf(rec, u.get("say") or "") or sentencesOf(rec, u.get("text") or "")
    if not said:
        return None
    detail = clip(texText(u.get("text") or ""), 60).rstrip("…")
    second = "Work through it on paper, one line at a time."
    if len(said) > 1:
        second = said[1]
    return "key-point", {"pic": "calculator", "headline": "The worked example", "detail": detail,
                         "say_main": said[0], "say_detail": second}


#a step scene as a key point in the own sentences of the page
def stepScene(rec, u, sc):
    ss = sentencesOf(rec, u.get("text") or "")
    if not ss:
        return None
    detail = ""
    for x in ss[1:]:
        if len(x) <= 60:
            detail = x
            break
    head = clip(re.sub(r"[:;]", "", str(sc.get("title") or "The key idea")), 44).rstrip("…").strip()
    second = "Hold on to this idea before the next step."
    if len(ss) > 1:
        second = ss[1]
    return "key-point", {"pic": "light-bulb", "headline": head or clip(u.get("title") or "The key idea", 44),
                         "detail": detail.rstrip("."), "say_main": ss[0], "say_detail": second}


#one scene built from one unit, or None when the unit cannot make one
def fallbackSlots(rec, u, sc, facts):
    k = u["kind"]
    if k == "table":
        return tableScene(rec, u)
    if k == "eq":
        return equationScene(rec, u)
    if k == "work":
        return workScene(rec, u)
    if k == "step":
        return stepScene(rec, u, sc)
    return None


#the steps with text, in order
def stepsWithText(facts):
    out = []
    for u in facts.units:
        if u["kind"] == "step" and u.get("text"):
            out.append(u)
    return out


#the first unit of a kind, or None
def firstUnit(facts, kind, needTerms=False):
    for u in facts.units:
        if u["kind"] == kind and (not needTerms or len(u.get("terms") or []) >= 2):
            return u
    return None


#a step title without its number and colon
def stepTitle(st, fallback):
    t = re.sub(r"^(step|tool)\s*\d+\s*[:.–-]\s*", "", st.get("title") or fallback, flags=re.I).replace(":", "")
    return clip(t, 48)


#the planner job without a model, a plan from the structure of the page
def autoPlan(rec, facts):
    lo, hi = facts.sceneRange()
    scenes = []
    steps = stepsWithText(facts)
    for st in steps[:2]:
        scenes.append({"title": stepTitle(st, "The idea"), "move": "picture", "recipe": "key-point",
                       "idea": clip(st["text"], 200), "uses": [st["uid"]]})
    t = firstUnit(facts, "table")
    if t:
        scenes.append({"title": "The table from the page", "move": "example", "recipe": "table-read",
                       "idea": "Read the table row by row.", "uses": [t["uid"]]})
    e = firstUnit(facts, "eq", True)
    if e:
        scenes.append({"title": "The equation, part by part", "move": "notation", "recipe": "formula-callouts",
                       "idea": "Read the equation one part at a time.", "uses": [e["uid"]]})
    w = firstUnit(facts, "work")
    if w:
        scenes.append({"title": "The worked example", "move": "numbers", "recipe": "key-point",
                       "idea": "Work through the example one line at a time.", "uses": [w["uid"]]})
    for st in steps[2:]:
        if len(scenes) >= lo:
            break
        scenes.append({"title": clip((st.get("title") or "Next").replace(":", ""), 48), "move": "mechanism",
                       "recipe": "key-point", "idea": clip(st["text"], 200), "uses": [st["uid"]]})
    if not scenes:
        scenes.append({"title": clip(facts.title.replace(":", ""), 48) or "The key idea", "move": "summary",
                       "recipe": "key-point", "idea": "The key idea of this part.", "uses": []})
    lead = sentencesOf(rec, facts.lead)
    if lead:
        hook = lead[0]
    else:
        hook = rec.speakable(f"This part is about {texText(facts.title).lower() or 'one idea'}.")
    tk = []
    for st in steps:
        for s in sentencesOf(rec, st["text"])[:1]:
            if len(s) <= 160:
                tk.append(s)
    tk = tk[:3]
    filler = ["Each step builds on the one before it.", "Try explaining the idea back in your own words."]
    while len(tk) < 2:
        tk.append(filler[len(tk)])
    return {"learner_question": "", "key_insight": "", "misconception": "", "example": "", "hook": clip(hook, 250),
            "scenes": scenes[:hi], "takeaways": tk, "by": "page"}
