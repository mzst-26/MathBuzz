#fake replies for the scene pick and the scene slots of unit pages
import re

from ...orchestrator import recipes
from .words import betweenMarkers

#the replies of this file by schema title
responders = {}


#the text of a line that starts with a prefix, or an empty text
def lineAfter(text, prefix):
    m = re.search(r"^" + re.escape(prefix) + r"\s*(.*)$", text, re.M)
    if m:
        return m.group(1).strip()
    return ""


#the allowed recipes of the pick schema, or None when all of them are allowed
def allowedOf(schema):
    properties = (schema or {}).get("properties") or {}
    return (properties.get("recipe") or {}).get("enum")


#true when a recipe may be picked
def mayPick(recipeId, allowed):
    if not allowed:
        return True
    return recipeId in allowed


#pick a recipe for the flagged step by a few keyword rules, only recipes the schema allows, else key-point
def scenePick(request):
    user = request["user"]
    text = betweenMarkers(user).lower()
    allowed = allowedOf(request.get("schema"))
    if ("discount" in text or "gamma" in text) and mayPick("discounted-return", allowed):
        return {"recipe": "discounted-return"}
    if "input" in text and ("output" in text or "rule" in text) and mayPick("black-box", allowed):
        return {"recipe": "black-box"}
    if ("loop" in text or "repeat" in text) and mayPick("cycle", allowed):
        return {"recipe": "cycle"}
    return {"recipe": "key-point"}


#real filled slots from the example bank, the nearest example of the requested recipe
def sceneSlots(request):
    user = request["user"]
    rid = lineAfter(user, "Recipe:") or "key-point"
    text = betweenMarkers(user)
    found = recipes.nearestExamples(rid, text, 1)
    if not found:
        found = recipes.nearestExamples("key-point", user, 1)
    if not found:
        return {}
    return dict(found[0]["slots"])


responders["ScenePick"] = scenePick
responders["SceneSlots"] = sceneSlots
