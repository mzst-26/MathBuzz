#the recipe catalogue, cards, slot schemas, picture names and the example bank, read from learnanything/data
import copy
import json
import math
import re
from pathlib import Path

dataFolder = Path(__file__).resolve().parent.parent / "data"
webFolder = Path(__file__).resolve().parents[3] / "web"
#what has been read from disk, each piece is loaded once
cache = {}
#share of example topic words found in the content that makes it the same topic
sameTopic = 0.25
stopWords = set("a an the of to and or in on at for with by is are be this that it its as from we you they each "
                "one two three into than then so if not can will what how which when".split())


#the whole catalogue file, families, recipes, picture names, formula rules and calc cases
def catalogue():
    if "catalogue" not in cache:
        cache["catalogue"] = json.loads((dataFolder / "recipes.json").read_text("utf-8"))
    return cache["catalogue"]


#the example bank, filled examples and lesson plans used as style references
def exampleBank():
    if "bank" not in cache:
        try:
            cache["bank"] = json.loads((dataFolder / "recipe_examples.json").read_text("utf-8"))
        except (OSError, ValueError):
            cache["bank"] = {"examples": [], "plans": []}
    return cache["bank"]


#the recipes by id
def recipesById():
    if "byId" not in cache:
        found = {}
        for r in catalogue()["recipes"]:
            found[r["id"]] = r
        cache["byId"] = found
    return cache["byId"]


#every recipe id in catalogue order
def recipeIds():
    ids = []
    for r in catalogue()["recipes"]:
        ids.append(r["id"])
    return ids


#one recipe or None
def recipe(recipeId):
    return recipesById().get(recipeId)


#the recipe families
def families():
    return list(catalogue()["families"])


#true when a recipe fits any of the teaching moves
def hasAnyMove(r, want):
    if not want:
        return True
    return bool(want & set(r["moves"]))


#the recipe catalogue for a prompt, by family, short cuts each use to its first clause
def catalogueText(moves=None, ids=None, short=False):
    want = set(moves or [])
    out = []
    for fam in catalogue()["families"]:
        lines = []
        for r in catalogue()["recipes"]:
            if r["family"] != fam or not hasAnyMove(r, want):
                continue
            if ids is not None and r["id"] not in ids:
                continue
            use = r["use"]
            if short:
                use = re.sub(r"\s*\([^()]*\)", "", use).strip()
            lines.append(f"- {r['id']} [{', '.join(r['moves'])}]: {use}")
        if lines:
            out.append(fam.upper() + "\n" + "\n".join(lines))
    return "\n".join(out)


#the card of one recipe, what a model reads before filling it
def recipeCard(recipeId):
    r = recipe(recipeId)
    if r is None:
        return ""
    return r["card"]


#the slot json schema of a recipe with a title, a copy so callers may change it
def slotSchema(recipeId, title=None):
    r = recipe(recipeId)
    if r is None:
        return None
    found = json.loads(json.dumps(r["schema"]))
    if title is None:
        title = "Scene_" + re.sub(r"[^A-Za-z0-9]", "_", recipeId)
    found["title"] = title
    return found


#the picture names, flat first then the 3d ones
def artNames():
    if "art" not in cache:
        art = catalogue().get("art") or {}
        flat = list(art.get("flat") or [])
        cache["art"] = (flat, set(flat), set(art.get("3d") or []))
    return cache["art"]


#the lower case words of a text
def wordsOf(text):
    found = []
    for w in re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip().split(" "):
        if w:
            found.append(w)
    return found


#how many parts of a picture name match the wanted words
def artHits(name, want):
    hit = 0
    for x in name.split("-"):
        if x in want:
            hit += 1
            continue
        for y in want:
            if len(y) > 3 and x.startswith(y):
                hit += 1
                break
    return hit


#sort key for scored pictures, best first then the shorter name
def artOrder(item):
    return (-item[1], len(item[0]))


#a picture name resolved to a library name, or a miss with the nearest names (same rules as the kit)
def findArt(name, style=""):
    flat, flatSet, solid = artNames()
    n = "-".join(wordsOf(name))
    if not n:
        return {"miss": True, "near": []}
    if n in flatSet or n in solid:
        prefix = "flat:"
        if style == "3d" and n in solid:
            prefix = "3d:"
        return {"key": prefix + n, "name": n}
    want = set(wordsOf(name))
    scored = []
    for k in flat:
        hit = artHits(k, want)
        if hit:
            scored.append((k, hit / (len(k.split("-")) + 0.5)))
    scored.sort(key=artOrder)
    if scored:
        best = scored[0][0]
        exact = 0
        for x in best.split("-"):
            if x in want:
                exact += 1
        if scored[0][1] >= 0.6 or exact >= len(want):
            return {"key": "flat:" + best, "name": best}
    near = []
    for item in scored[:5]:
        near.append(item[0])
    return {"miss": True, "near": near}


#a bag of stemmed words with counts
def wordBag(text):
    bag = {}
    for w in re.sub(r"[^a-z0-9\s]", " ", str(text or "").lower()).split():
        if len(w) < 3 or w in stopWords:
            continue
        k = re.sub(r"(ing|es|s|ed)$", "", w)
        bag[k] = bag.get(k, 0) + 1
    return bag


#how much two word bags overlap
def bagScore(a, b):
    total = 0.0
    for k in a:
        if k in b:
            total += min(a[k], b[k]) * (1 + min(4, len(k)) / 4)
    return total / math.sqrt(1 + sum(b.values()))


#the words of an example or plan used to match it
def textOf(x):
    return " ".join([str(x.get("topic", "")), str(x.get("title", "")), str(x.get("lecture", "")),
                     json.dumps(x.get("slots") or x.get("plan") or "")])


#every example and plan with its word bag, built once
def bags():
    if "bags" not in cache:
        bank = exampleBank()
        examples = []
        for e in bank.get("examples", []):
            examples.append((e, wordBag(textOf(e))))
        plans = []
        for p in bank.get("plans", []):
            plans.append((p, wordBag(textOf(p))))
        cache["bags"] = (examples, plans)
    return cache["bags"]


#sort key for scored items, best score first
def scoreOrder(item):
    return -item[1]


#the k filled examples of this recipe closest to the text, other recipes are never returned
def nearestExamples(recipeId, text, k=1):
    q = wordBag(text)
    scored = []
    for e, bag in bags()[0]:
        if e.get("recipe") == recipeId:
            scored.append((e, bagScore(q, bag)))
    scored.sort(key=scoreOrder)
    out = []
    for item in scored[:k]:
        out.append(item[0])
    return out


#the k example plans closest to the text
def nearestPlans(text, k=1):
    q = wordBag(text)
    scored = []
    for p, bag in bags()[1]:
        scored.append((p, bagScore(q, bag)))
    scored.sort(key=scoreOrder)
    out = []
    for item in scored[:k]:
        out.append(item[0])
    return out


#the share of the topic words of an example that the text also uses, 1.0 is the same topic
def topicOverlap(x, text):
    keys = set(wordBag(f"{x.get('topic', '')} {x.get('title', '')}"))
    if not keys:
        return 0.0
    return len(keys & set(wordBag(text))) / len(keys)


#sort key for style candidates, best wording match first and the id breaks ties
def styleOrder(item):
    return (-item[2], str(item[0].get("id", "")))


#sort key when every candidate is on the same topic, the least overlapping first
def leastOverlapOrder(item):
    return (item[1], str(item[0].get("id", "")))


#examples to show for style, never one about the same topic as the text, a small model copies those word for word
def stylePick(items, text, k):
    q = wordBag(text)
    scored = []
    for x, bag in items:
        scored.append((x, topicOverlap(x, text), bagScore(q, bag)))
    other = []
    for item in scored:
        if item[1] < sameTopic:
            other.append(item)
    other.sort(key=styleOrder)
    if not other:
        other = sorted(scored, key=leastOverlapOrder)
    out = []
    for item in other[:k]:
        out.append(item[0])
    return out


#whole example plans about a different topic than the text
def stylePlans(text, k=1):
    return stylePick(bags()[1], text, k)


#filled examples of this recipe from other topics
def styleExamples(recipeId, text, k=1):
    items = []
    for e, bag in bags()[0]:
        if e.get("recipe") == recipeId:
            items.append((e, bag))
    return stylePick(items, text, k)


#every filled example of a recipe
def examplesFor(recipeId):
    out = []
    for e, bag in bags()[0]:
        if e.get("recipe") == recipeId:
            out.append(e)
    return out


#a deep copy of the slots of the first example of a recipe, handy as a known good fill
def goodSlots(recipeId):
    return copy.deepcopy(examplesFor(recipeId)[0]["slots"])
