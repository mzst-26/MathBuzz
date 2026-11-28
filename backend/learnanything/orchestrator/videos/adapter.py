#the adapter between the video code and orchestrator/recipes.py, plus a walk over the leaves of a filled scene
import logging

from .. import recipes as recipesModule

log = logging.getLogger("learnanything.videos")


#what checking one filled scene found, the problems, the spoken lines and the numbers its code computes
class Fill:

    def __init__(self, issues, says, computed=None, slots=None):
        self.issues = issues
        self.says = says
        self.computed = computed or []
        self.slots = slots


#the recipes the videos use, a thin layer so the videos keep working when a return value changes shape
class Recipes:

    def __init__(self, mod=None):
        if mod is None:
            mod = recipesModule
        self.mod = mod
        self.ok = mod is not None

    def ids(self):
        return list(self.mod.recipeIds())

    def catalogue(self, ids=None):
        if ids is not None:
            return str(self.mod.catalogueText(ids=ids))
        return str(self.mod.catalogueText())

    #the recipes whose preconditions hold for this content
    def allowed(self, text, kinds=()):
        return list(self.mod.allowedRecipes(text, kinds))

    def card(self, rid):
        return str(self.mod.recipeCard(rid))

    def schema(self, rid):
        found = self.mod.slotSchema(rid)
        if found:
            return dict(found)
        return None

    #filled examples of this recipe from other topics, a same topic example gets copied with its numbers
    def examples(self, rid, text, k=2):
        try:
            return list(self.mod.styleExamples(rid, text, k))[:k]
        except Exception:
            #the example bank is a help and never a requirement
            return []

    #whole example plans about a different topic than the text
    def plans(self, text, k=1):
        try:
            return list(self.mod.stylePlans(text, k))[:k]
        except Exception:
            return []

    def computed(self, rid, slots):
        try:
            return list(self.mod.computedNumbers(rid, slots))
        except Exception:
            return []

    def speakable(self, text, part=False):
        from ..speak import speakable
        return str(speakable(text, part=part))

    def speakIssues(self, text, where="a spoken line", part=False):
        from ..speak import speakIssues
        return list(speakIssues(text, where, part=part))

    #check the slots, return the problems, the cleaned slots and the spoken lines in reading order
    def fill(self, rid, slots):
        try:
            clean, issues = self.mod.validateSlots(rid, slots)
        except Exception as error:
            return Fill([f"could not check the recipe: {str(error)[:120]}"], [], [], None)
        if clean is None:
            return Fill(list(issues) or ["not a JSON object"], [], [], None)
        says = []
        for x in self.mod.spokenLines(rid, clean):
            if str(x).strip():
                says.append(x)
        problems = []
        for i in issues:
            problems.append(str(i))
        for n in self.mod.unfilledPlaceholders(rid, clean):
            found = False
            for i in problems:
                if "{" + n + "}" in i:
                    found = True
            if not found:
                problems.append(f"{{{n}}} could not be filled with a value the recipe computes (check the numbers it "
                                "computes from)")
        return Fill(problems, says, self.computed(rid, clean), clean)


#the leaves of a slot object as pairs of kind and value, kind is say, num, pic or label
def walkSlots(schema, o, key=""):
    out = []
    schema = schema or {}
    props = schema.get("properties") or {}
    if isinstance(o, dict):
        for k in o:
            out.extend(walkSlots(props.get(k), o[k], k))
    elif isinstance(o, list):
        for x in o:
            out.extend(walkSlots(schema.get("items"), x, key))
    elif isinstance(o, (str, int, float)) and not isinstance(o, bool):
        s = str(o)
        if key.startswith("say"):
            out.append(("say", s))
        elif schema.get("pattern") or isinstance(o, (int, float)):
            out.append(("num", s))
        elif key in ("pic", "art", "icon", "style") or key.endswith("_pic") or "enum" in schema:
            out.append(("pic", s))
        else:
            out.append(("label", s))
    return out
