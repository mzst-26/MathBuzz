#everything that can be wrong with a filled scene or a plan, an empty list means it can be stored
import re

from ..video_numbers import Allowed
from ..video_numbers import answerHits
from ..video_numbers import badNumbers
from ..video_numbers import echoesNote
from ..video_numbers import fluency
from ..video_numbers import normWords
from ..video_numbers import numberTokens
from ..video_numbers import sharesRun
from ..video_numbers import symbolsOf
from ...ai.video_roles import moves
from .adapter import walkSlots

debris = re.compile(r"<\||\|>|</?think>|```|https?://|www\.|<[a-z!/][^>]*>", re.I)
greeting = re.compile(r"\b(in this video|hello|welcome|hi everyone)\b", re.I)
#recipes whose scene is built on a worked example or an equation, with the step it is in as uses
anchorRecipes = ("worked-calc", "formula-callouts", "equation-parts", "words-to-symbols", "discounted-return",
                 "weighted-sum", "bayes-update", "count-to-prob", "nudge-update", "running-mean", "table-read")
needsText = {"formula-callouts": "it needs an equation in the content",
             "equation-parts": "it needs an equation in the content",
             "words-to-symbols": "it needs an equation in the content", "table-read": "it needs a table in the content",
             "worked-calc": "it needs a calculation or numbers in the content",
             "discounted-return": "it needs discounting and numbers in the content",
             "count-to-prob": "it needs at least two counts of things in the content",
             "confusion-matrix": "it needs a classifier's counts in the content",
             "bayes-update": "it needs priors, likelihoods or conditional probabilities in the content",
             "running-mean": "it needs an average and numbers in the content"}


#why a recipe does not fit the content
def needs(rid):
    return needsText.get(rid, "the content is not about what it shows")


#the texts of one kind of leaf of a filled scene
def leavesOf(leaves, kind):
    out = []
    for k, v in leaves:
        if k == kind:
            out.append(v)
    return out


#problems with the length of the narration
def lengthIssues(f, facts, words):
    out = []
    n = max(1, len(f.says))
    lo = max(8, 4 * n)
    each = 32
    if facts.scope == "step":
        each = 36
    hi = each * n
    if words < lo:
        out.append(f"narration too short ({words} words, need at least {lo})")
    if words > hi:
        out.append(f"narration too long ({words} words, at most {hi})")
    for i in range(len(f.says)):
        if len(f.says[i].split()) > 48:
            out.append(f"spoken line {i + 1} is too long (one or two short sentences)")
    return out


#problems with the numbers, inputs must be content numbers or small counts, then the results are allowed
def numberIssues(f, facts, nums, labels, narration):
    small = Allowed().plus(range(13))
    withSmall = facts.allowed.plus(small.values)
    badIn = []
    for v in nums:
        badIn.extend(badNumbers(v, withSmall))
    allowed = facts.allowed.plus(f.computed)
    bad = badIn + badNumbers(narration, allowed) + badNumbers("\n".join(labels), allowed.plus(small.values))
    if bad:
        return ["numbers that are not in the content: " + ", ".join(list(dict.fromkeys(bad))[:6])
                + " (use only the content's numbers)"]
    return []


#problems with the words, symbols, debris, repeats, fluency, greetings and the note
def wordIssues(facts, narration, labels, words, note):
    out = []
    unknown = []
    for c in symbolsOf("\n".join(labels)):
        if c not in facts.symbols and c not in "×−→·":
            unknown.append(c)
    if unknown:
        out.append("symbols the content does not use: " + " ".join(sorted(set(unknown))))
    if re.search(r"_[A-Za-z0-9{(]|\^|\\[a-z]+", narration):
        out.append("narration contains written maths (say symbols in words)")
    everything = "\n".join([narration, *labels])
    if debris.search(everything):
        out.append("chat debris, markup or a link in the text")
    if re.search(r"(\b\w+\b)(?:\s+\1\b){3,}", narration, re.I):
        out.append("a word is repeated over and over")
    fl = fluency(narration, facts.source)
    if fl["garbled"] > 0.08:
        out.append("garbled words in the narration")
    if words > 12 and fl["grounded"] < 0.35:
        out.append("the narration is not about this content")
    if greeting.search(narration):
        out.append('no greetings or "in this video"')
    if note and echoesNote(everything, note):
        out.append("it repeats the student's feedback words: never quote the feedback, follow it")
    return out


#problems with the page questions, a scene must not solve or ask them
def questionIssues(f, facts, rid, narration, labels, nums):
    out = []
    if facts.answers:
        hits = answerHits(numberTokens("\n".join([narration, *labels, *nums])), f.computed, facts.answers)
        if hits:
            out.append("it works out the answer to one of the page's own questions (" + ", ".join(hits[:3])
                       + "): never solve the page's questions; use the content's own example and numbers")
    if rid == "check-question" and facts.checks:
        mine = [narration, *labels]
        pageOpts = set()
        for c in facts.checks:
            n = normWords(c)
            if 1 <= len(n.split()) <= 6:
                pageOpts.add(n)
        same = []
        for x in labels:
            if normWords(x) and normWords(x) in pageOpts:
                same.append(x)
        if sharesRun("\n".join(mine), facts.checks) or len(same) >= 2:
            out.append("it asks one of the page's own questions again: ask a different question about the idea")
    return out


#everything wrong with a filled scene, empty means it can be stored, with the checked fill
def sceneIssues(rec, facts, rid, slots, note=""):
    f = rec.fill(rid, slots)
    issues = list(f.issues)
    chosen = slots
    if f.slots is not None:
        chosen = f.slots
    leaves = walkSlots(rec.schema(rid), chosen)
    nums = leavesOf(leaves, "num")
    labels = leavesOf(leaves, "label")
    stripped = []
    for s in f.says:
        stripped.append(s.strip())
    narration = " ".join(stripped)
    words = len(narration.split())
    issues.extend(lengthIssues(f, facts, words))
    issues.extend(numberIssues(f, facts, nums, labels, narration))
    issues.extend(wordIssues(facts, narration, labels, words, note))
    issues.extend(questionIssues(f, facts, rid, narration, labels, nums))
    return list(dict.fromkeys(issues)), f


#problems with the title, move and recipe of one planned scene
def planSceneIssues(rec, scenes, i, ids, ok):
    x = scenes[i]
    why = []
    if not isinstance(x, dict):
        return [f"scene {i + 1} is not an object"]
    if x.get("recipe") not in ids:
        why.append(f'scene {i + 1}: "{x.get("recipe")}" is not a recipe from the list')
    elif x.get("recipe") not in ok:
        why.append(f'scene {i + 1}: the recipe "{x.get("recipe")}" does not fit this content ({needs(x["recipe"])}); '
                   f"use only these recipes: {', '.join(ok)}")
    t = str(x.get("title") or "")
    if ":" in t:
        why.append(f"scene {i + 1}: the title must be a plain phrase without a colon")
    if len(t.split()) > 7:
        why.append(f"scene {i + 1}: the title is too long (at most 6 words)")
    if x.get("move") not in moves:
        why.append(f"scene {i + 1}: move must be one of {', '.join(moves)}")
    before = None
    if i:
        before = scenes[i - 1]
    if isinstance(before, dict) and x.get("recipe") == before.get("recipe") and x.get("recipe") != "key-point":
        why.append(f"scenes {i} and {i + 1} use the same recipe: pick a different one for one of them")
    return why


#the plan of a model, every text field of it is checked because its words reach the scene prompts
def planText(plan):
    scenes = []
    if isinstance(plan.get("scenes"), list):
        scenes = plan["scenes"]
    tk = []
    if isinstance(plan.get("takeaways"), list):
        tk = plan["takeaways"]
    parts = []
    for k in ("learner_question", "key_insight", "misconception", "example", "hook"):
        parts.append(str(plan.get(k) or ""))
    for t in tk:
        parts.append(str(t))
    for x in scenes:
        if isinstance(x, dict):
            parts.append(f"{x.get('title', '')}\n{x.get('idea', '')}")
    return "\n".join(parts)


#the scenes must be built on the own steps of the content and on its worked example or equation
def coverageIssues(facts, scenes):
    why = []
    stepOf = facts.stepOf()
    steps = facts.steps()
    uses = []
    for x in scenes:
        mine = []
        for u in x.get("uses") or []:
            if isinstance(u, str) and u in stepOf:
                mine.append(u)
        uses.append(mine)
    covered = set()
    for us in uses:
        for u in us:
            if stepOf.get(u):
                covered.add(stepOf[u])
    hit = len(covered & set(steps))
    if steps and 2 * hit < len(steps):
        why.append(f"the scenes are built on only {hit} of the content's {len(steps)} steps: map the scenes to the "
                   "steps in order and put each step's [id] in uses, so at least half of the steps are covered")
    anchors = facts.anchors()
    if anchors:
        ids = set()
        stepIds = set()
        for a in anchors:
            ids.add(a["uid"])
            stepIds.add(str(a.get("step") or ""))
        stepIds.discard("")
        built = False
        for i in range(len(scenes)):
            us = set(uses[i])
            if us & ids or (scenes[i].get("recipe") in anchorRecipes and us & stepIds):
                built = True
        if not built:
            names = set()
            for a in anchors:
                if a["kind"] == "work":
                    names.add("worked example")
                else:
                    names.add("equation")
            why.append(f"no scene is built on the content's own {' and '.join(sorted(names))} "
                       f"({', '.join(sorted(ids)[:4])}): add a scene that uses it, with its own numbers")
    return why


#problems with a plan from the planner
def planIssues(rec, facts, plan, note=""):
    scenes = plan.get("scenes")
    if not isinstance(scenes, list):
        return ["not the plan JSON"]
    why = []
    lo, hi = facts.sceneRange()
    if not lo <= len(scenes) <= hi:
        why.append(f"need {lo} to {hi} scenes")
    ids = set(rec.ids())
    ok = facts.allowedRecipes(rec)
    for i in range(len(scenes)):
        why.extend(planSceneIssues(rec, scenes, i, ids, ok))
    titles = []
    plain = []
    for x in scenes:
        if isinstance(x, dict):
            titles.append(str(x.get("title", "")).lower().strip())
            plain.append(x)
    if len(set(titles)) < len(titles):
        why.append("two scenes have the same title")
    why.extend(coverageIssues(facts, plain))
    why.extend(rec.speakIssues(str(plan.get("hook") or ""), "hook"))
    tk = plan.get("takeaways") or []
    if not 2 <= len(tk) <= 3:
        why.append("give two or three takeaways")
    for i in range(len(tk)):
        why.extend(rec.speakIssues(str(tk[i]), f"takeaway {i + 1}"))
    text = planText(plan)
    bad = badNumbers(text, facts.allowed)
    if bad:
        why.append("numbers not in the content: " + ", ".join(bad[:4]))
    if debris.search(text):
        why.append("chat debris, markup or a link in the plan")
    if note and echoesNote(text, note):
        why.append("repeats the student's feedback words")
    if facts.examplePlan and sharesRun(text, [planText(facts.examplePlan)], 8):
        why.append("you copied the example plan: write a plan for THIS section using its own example and numbers")
    if fluency(str(plan.get("hook") or ""), facts.source)["grounded"] < 0.3:
        why.append("the hook is not about this content")
    return why
