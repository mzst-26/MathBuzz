#the plan call of a video, a lesson plan from the content, with the page structure as the fallback
import logging

from ...ai.errors import AIUnavailable
from ...ai.video_roles import planMessages
from ...ai.video_roles import planSchema
from ..video_facts import noteDirectives
from .check import planIssues
from .fallback import autoPlan
from ...assistants.prompting import assistantRules
from ...assistants.prompting import withRules
from ...assistants.specialists import runSpecialist

log = logging.getLogger("learnanything.videos")


#checks a plan of the model, the problems are sent back for one repair
class PlanCheck:

    def __init__(self, rec, facts, note):
        self.rec = rec
        self.facts = facts
        self.note = note

    def run(self, obj):
        return planIssues(self.rec, self.facts, obj, self.note)[:8]


#plan the video, the model first and the structure of the page when no valid plan came back
async def makePlan(ctx, rec, facts, avoid=None, note=""):
    found = rec.plans(facts.text[:3000], 1)
    examplePlan = None
    if found and isinstance(found[0], dict):
        examplePlan = found[0].get("plan")
    if not isinstance(examplePlan, dict):
        examplePlan = None
    facts.examplePlan = examplePlan
    #only recipes whose preconditions hold for this content are offered
    ok = facts.allowedRecipes(rec)
    anchors = []
    for a in facts.anchors():
        anchors.append(a["uid"])
    messages = planMessages(facts.scope, facts.moduleTitle, facts.unitTitle, facts.title, facts.sectionTitle,
                            facts.text, rec.catalogue(ids=ok), examplePlan, avoid or [], note, noteDirectives(note),
                            level=facts.level, steps=facts.steps(), anchors=anchors)
    rules = assistantRules(ctx.db, getattr(facts, "spaceId", None), "video")
    messages = withRules(messages, rules)
    heat = 0.4
    if avoid:
        heat = 0.75
    try:
        async def call(route):
            return await ctx.router.askJson("video_plan", planSchema(ok, facts.scope), messages,
                                            check=PlanCheck(rec, facts, note).run, temperature=heat, maxTokens=1400,
                                            models=route)

        target = {"id": getattr(facts, "sectionId", "") or facts.title, "title": facts.sectionTitle or facts.title}
        plan = await runSpecialist(ctx, getattr(facts, "spaceId", None), "video", target, None, call)
    except AIUnavailable as error:
        if ctx.router.status == "offline" or not ctx.router.has("tutor"):
            raise
        log.info("video plan fell back to the page structure: %s", error)
        fallback = autoPlan(rec, facts)
        if avoid:
            #a new version that could not be planned at least changes the order
            fallback["scenes"] = list(reversed(fallback["scenes"]))
        return fallback
    plan["hook"] = rec.speakable(plan["hook"])
    spoken = []
    for t in plan["takeaways"]:
        spoken.append(rec.speakable(t))
    plan["takeaways"] = spoken
    plan["by"] = "model"
    return plan
