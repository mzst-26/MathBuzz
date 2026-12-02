#one scene of a video, fill the planned recipe, let the critic review it, else build one from the page
import time

from ...ai.errors import AIUnavailable
from ...ai.video_roles import criticMaxTokens
from ...ai.video_roles import criticMessages
from ...ai.video_roles import criticSchema
from ...ai.video_roles import sceneMessages
from ...ai.video_roles import sceneSchema
from ..video_facts import noteDirectives
from ..video_facts import sectionText
from .adapter import walkSlots
from .check import sceneIssues
from .fallback import fallbackCandidates


#the content for the critic, short, the parts the scene is built on first then the rest of the section
def criticContent(facts, sc, maxChars=2500):
    uses = set(sc.get("uses") or [])
    first = []
    rest = []
    for u in facts.units:
        if u["uid"] in uses or u.get("step") in uses:
            first.append(u)
        else:
            rest.append(u)
    return sectionText(facts.lead, first + rest, maxChars)


#checks one filled scene, remembers why a try was rejected and keeps the checked fill
class SceneCheck:

    def __init__(self, rec, facts, rid, note, used, tries):
        self.rec = rec
        self.facts = facts
        self.rid = rid
        self.note = note
        self.used = used
        self.tries = tries
        self.fill = None

    def run(self, obj):
        why, f = sceneIssues(self.rec, self.facts, self.rid, obj, self.note)
        if not why and " ".join(f.says) in self.used:
            why = ["this scene says exactly what an earlier scene said"]
        if why:
            self.tries.append("; ".join(why[:4]))
            return why[:8]
        self.fill = f
        return []


#the review of the fast model on a scene that passed every check, a critic that cannot answer never blocks a scene
async def critique(ctx, rec, facts, sc, rid, f):
    labels = []
    for k, v in walkSlots(rec.schema(rid), f.slots or {}):
        if k in ("label", "num"):
            labels.append(v)
    messages = criticMessages(criticContent(facts, sc), str(sc.get("title") or ""), str(sc.get("idea") or ""), f.says,
                              labels)
    try:
        v = await ctx.router.askJson("video_critic", criticSchema(), messages, temperature=0.0,
                                     maxTokens=criticMaxTokens)
    except AIUnavailable as error:
        return {"redo": False, "notes": [], "log": f"critic: not available ({str(error)[:80]})"}
    wrong = []
    for x in v.get("wrong_claims") or []:
        if str(x).strip():
            wrong.append(str(x)[:160])
    invented = []
    for x in v.get("invented") or []:
        if str(x).strip():
            invented.append(str(x)[:160])
    wrong = wrong[:3]
    invented = invented[:3]
    teaches = v.get("teaches_idea") is not False
    redo = v.get("verdict") == "redo" or (not teaches and bool(wrong or invented))
    notes = []
    if not teaches:
        notes.append(f"it does not make the idea clear: {str(sc.get('idea') or '')[:160]}")
    for x in wrong:
        notes.append(f"wrong: {x}")
    for x in invented:
        notes.append(f"not in the content: {x}")
    verdict = "keep"
    if redo:
        verdict = "redo"
    text = f"critic: {verdict}"
    if notes:
        text += " (" + "; ".join(notes)[:300] + ")"
    return {"redo": redo, "notes": notes, "log": text}


#the result of a scene made by the model
def modelResult(ctx, rid, f, tries, started):
    return {"recipe": rid, "slots": f.slots, "says": f.says, "narration": " ".join(f.says), "source": "recipe",
            "issues": tries, "model": ctx.router.modelFor("tutor"), "ms": int((time.perf_counter() - started) * 1000)}


#fill the planned recipe with one repair in the router, then the critic, one refill on redo, then the page fallback
async def makeVideoScene(ctx, rec, facts, plan, i, note="", previous=None, used=None):
    sc = plan["scenes"][i]
    rid = facts.allowedRecipes(rec)[0]
    if sc.get("recipe") in set(facts.allowedRecipes(rec)):
        rid = sc.get("recipe")
    if used is None:
        used = set()
    started = time.perf_counter()
    schema = rec.schema(rid)
    tries = []
    if schema:
        text = " ".join([sc.get("title", ""), sc.get("idea", ""), facts.text[:1500]])
        examples = rec.examples(rid, text, 2)
        review = None
        for attempt in range(2):
            messages = sceneMessages(facts.scope, facts.moduleTitle, facts.unitTitle, facts.title, facts.sectionTitle,
                                     facts.text, plan, i, rid, rec.card(rid), examples, previous, note,
                                     noteDirectives(note), review)
            check = SceneCheck(rec, facts, rid, note, used, tries)
            heat = 0.45
            if previous or review:
                heat = 0.6
            try:
                await ctx.router.askJson("video_scene", sceneSchema(schema), messages, check=check.run,
                                         temperature=heat, maxTokens=1300)
            except AIUnavailable as error:
                tries.append(str(error)[:200])
                break
            f = check.fill
            verdict = await critique(ctx, rec, facts, sc, rid, f)
            tries.append(verdict["log"])
            if not verdict["redo"]:
                return modelResult(ctx, rid, f, tries, started)
            review = {"notes": verdict["notes"], "slots": f.slots}
    for frid, slots in fallbackCandidates(rec, facts, sc):
        #a fix edit must draw the flagged scene differently, never the same page fallback again
        if isinstance(previous, dict) and previous.get("recipe") == frid and previous.get("slots") == slots:
            continue
        why, f = sceneIssues(rec, facts, frid, slots)
        nar = " ".join(f.says)
        if why or nar in used:
            continue
        return {"recipe": frid, "slots": f.slots, "says": f.says, "narration": nar, "source": "fallback",
                "issues": tries, "model": None, "ms": int((time.perf_counter() - started) * 1000)}
    return None
