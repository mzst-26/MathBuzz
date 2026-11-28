#the one call that writes a section of a unit with smallmode, grounded the way the normal section writer is
import logging

from ...modules.grounding import researchSources
from ..errors import AIUnavailable
from ..errors import RuntimeUnavailable
from ..fence import fence
from ..tiers import isTiny
from .draft import draftSection
from .draft import supports
from .ground import contextText
from .ground import rawPassages
from .runner import MicroRunner
from .runner import SmallStats

log = logging.getLogger("learnanything.smallmode")


#the concepts of a section, the first two of the unit when it names none
def conceptsOfSection(concepts, s):
    mine = []
    for c in concepts:
        if c["key"] in s.get("concepts", []):
            mine.append(c)
    if not mine:
        mine = concepts[:2]
    return mine


#the course neighbourhood of a section as plain lines, empty when the knowledge graph has none
def courseLines(db, unit, s):
    try:
        from ...knowledge import contextFor
        return contextText(contextFor(db, unit["id"], s["id"], 1400))
    except Exception:
        log.warning("section context failed for %s", s.get("id"), exc_info=True)
        return ""


#write one section like SectionDrafting.draftSection does, gen is the unit generator, tiny and fallback are tags
async def draftSectionSmall(gen, unit, s, concepts, instructions, tiny, fallback=None, plan=None):
    mine = conceptsOfSection(concepts, s)
    passages = rawPassages(await gen.passages(unit, s))
    context = courseLines(gen.db, unit, s)
    sources = researchSources(gen.db, unit["space_id"])
    stats = SmallStats()
    fallbackTags = []
    if fallback:
        fallbackTags.append(fallback)
    runner = MicroRunner(gen.ctx.router, [tiny], fallbackTags, stats)
    rule = ""
    if instructions:
        rule = "The student asked: " + fence(str(instructions)[:300], "STUDENT")[0]
    draft = await draftSection(runner, s, mine, passages, context, sources, plan, rule=rule)
    gen.db.logEvent(unit["space_id"], "smallmode", {"unit": unit["id"], "section": s["id"], "tiny": tiny,
                                                    "fallback": fallback or "", "stats": stats.asDict()})
    return draft


#true when the plan of the module chose smallmode for the section writer and its model is installed
def useSmallmode(gen, module, s):
    plan = module.get("plan") or {}
    tiny = (plan.get("models") or {}).get("section")
    if plan.get("quality") != "tiny" or not tiny or not isTiny(tiny) or not supports(s.get("kind", "teach")):
        return False
    return tiny in getattr(gen.ctx.router, "installed", [])


#the module with a plan whose section writer is the larger fallback model, used when smallmode could not finish
def withoutTiny(module):
    plan = dict(module.get("plan") or {})
    models = dict(plan.get("models") or {})
    if plan.get("smallFallback"):
        models["section"] = plan["smallFallback"]
    else:
        models.pop("section", None)
    plan["models"] = models
    other = dict(module)
    other["plan"] = plan
    return other


#the teaching section writer of a unit, smallmode when the plan asks for it, else or after a failure the normal draft
async def draftTeaching(gen, unit, module, outline, s, index, concepts, lang, instructions, before=None, after=None,
                        previousUnit=""):
    if useSmallmode(gen, module, s):
        plan = module["plan"]
        size = {"wordsPerStep": plan.get("wordsPerStep"), "stepsPerSection": plan.get("stepsPerSection")}
        try:
            return await draftSectionSmall(gen, unit, s, concepts, instructions, plan["models"]["section"],
                                           plan.get("smallFallback") or None, size)
        except RuntimeUnavailable:
            raise
        except AIUnavailable as error:
            log.warning("smallmode failed for %s, the normal writer takes over: %s", s.get("id"), error)
            module = withoutTiny(module)
    return await gen.draftSection(unit, module, outline, s, index, concepts, lang, instructions, before=before,
                                  after=after, previousUnit=previousUnit)
