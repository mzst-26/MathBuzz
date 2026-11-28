#scene visuals for unit pages, pick a recipe, fill it, check the slots, any failure leaves the step as it was
import logging

from ..ai.errors import AIUnavailable
from ..ai.errors import StructuredOutputError
from ..ai.scene_roles import fillMessages
from ..ai.scene_roles import pickMessages
from ..ai.scene_roles import pickSchema
from . import recipes
from ..modules.visuals import cleanScene
from ..modules.visuals import sceneIssues

log = logging.getLogger(__name__)
#routed to the tutor model, the default route of the router
sceneTask = "scene"
#the unit kind of each block type that a recipe may need
blockKinds = {"worked": "work", "equation": "eq", "table": "table"}
textTypes = ("md", "note", "worked", "warn")


#one field of a draft block or step, they may be objects or plain dicts
def fieldOf(item, name, default=""):
    if isinstance(item, dict):
        value = item.get(name, default)
    else:
        value = getattr(item, name, default)
    if value is None:
        return default
    return value


#the words of a draft step that a picture can draw on
def stepText(step):
    parts = []
    for b in fieldOf(step, "blocks", []):
        kind = fieldOf(b, "type")
        text = str(fieldOf(b, "text")).strip()
        if kind in textTypes and text:
            parts.append(text)
        elif kind == "equation":
            say = str(fieldOf(b, "say")).strip()
            tex = str(fieldOf(b, "tex")).strip()
            if say or tex:
                parts.append(f"Equation: {tex} (read: {say})")
    return "\n".join(parts)[:1500]


#the unit kinds the blocks of a step stand for, sorted
def stepKinds(step):
    kinds = set()
    for b in fieldOf(step, "blocks", []):
        kind = blockKinds.get(fieldOf(b, "type"), "")
        if kind:
            kinds.add(kind)
    return sorted(kinds)


#checks that the picked recipe is one of the recipes that fit the step
class PickCheck:

    def __init__(self, allowed):
        self.allowed = allowed

    def run(self, obj):
        if obj.get("recipe") in self.allowed:
            return []
        wrong = str(obj.get("recipe"))[:30]
        names = ", ".join(self.allowed)
        return [f"the recipe \"{wrong}\" does not fit this step's content; pick one of: {names}"]


#checks the slots of a scene, the problems are sent back to the model
class SlotCheck:

    def __init__(self, recipeId):
        self.recipeId = recipeId

    def run(self, obj):
        clean, issues = sceneIssues(self.recipeId, obj)
        if issues:
            return ["problems with the scene:\n- " + "\n- ".join(issues[:12])]
        return []


#make the scene visual of a step the draft flagged with a picture, or None when anything fails
async def makeScene(router, moduleTitle, heading, step, vlog):
    picture = str(fieldOf(step, "picture")).strip()
    if not picture:
        return None
    title = fieldOf(step, "title")
    text = stepText(step)
    #only recipes whose preconditions hold for the content of the step
    allowed = recipes.allowedRecipes(f"{title}\n{picture}\n{text}", stepKinds(step))
    try:
        messages = pickMessages(moduleTitle, heading, title, picture, text, allowed)
        pick = await router.askJson(sceneTask, pickSchema(allowed), messages, check=PickCheck(allowed).run,
                                    temperature=0.2, maxTokens=64)
        rid = str(pick.get("recipe", ""))
        if not recipes.recipe(rid):
            vlog.append(f"scene: unknown recipe {rid[:30]!r}")
            return None
        messages = fillMessages(rid, moduleTitle, heading, title, picture, text)
        slots = await router.askJson(sceneTask, recipes.slotSchema(rid, "SceneSlots"), messages,
                                     check=SlotCheck(rid).run, temperature=0.3, maxTokens=1600)
    except (AIUnavailable, StructuredOutputError) as error:
        vlog.append(f"scene for {str(title)[:40]!r} not made: {str(error)[:160]}")
        return None
    except Exception:
        #a picture never takes a section down
        log.exception("scene for step %r failed", str(title)[:40])
        return None
    return cleanScene(rid, slots, picture[:120], "", vlog)
