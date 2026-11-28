#turns simple learning preferences and the computer into the size of a course and the models behind it
import logging
import math

from .module_drafts import teachingKinds
from ..learning.preferences import chunkValues
from ..learning.preferences import paceValues
from ..learning.preferences import withDefaults
from ..refine import resources

log = logging.getLogger("learnanything.planner")

try:
    #the tier table is written by another workstream, without it the built in choice below is used
    from .tiers import pickModel
except ImportError:
    pickModel = None

roles = ("blueprint", "outline", "section", "checks", "tutor", "refineExplain", "refineDesign", "refineCode", "judge",
         "summary", "research", "explainCheck", "embed")
#which kind of improver model each role uses when the tier table is not there
roleKinds = {"refineCode": "code", "refineDesign": "design", "checks": "checks", "judge": "judge",
             "refineExplain": "explain"}
#the writing roles take the strongest model that fits, unless the learner wants it fast
writingRoles = ("blueprint", "outline", "section", "tutor", "summary", "research")
qualityOfPace = {"quick": "fast", "steady": "balanced", "thorough": "best"}
modeOfQuality = {"fast": "light", "balanced": "balanced", "best": "thorough", "tiny": "light"}

unitsOfLength = {"short": 3, "standard": 6, "extensive": 9}
unitsOfDepth = {"overview": -1, "working": 0, "expert": 1}
sectionsOfDepth = {"overview": 2, "working": 4, "expert": 5}
sectionsOfPace = {"quick": -1, "steady": 0, "thorough": 1}
stepsOfChunk = {"small": 2, "medium": 3, "large": 4}
wordsOfChunk = {"small": 70, "medium": 110, "large": 160}
wordsOfDetail = {"light": 0.7, "balanced": 1.0, "rich": 1.4}
extraOfDepth = {"overview": 0, "working": 1, "expert": 2}
#reading speed and the time one check or figure takes, in the minutes of a learner
wordsPerMinute = 130.0
extrasPerStep = 0.75
tokensPerWord = 1.4
#the model writes more than the words a learner reads, JSON, figures and checks
writeFactor = 2.5
blueprintTokens = 1500
outlineTokens = 700
loadSeconds = 8.0
firstSection = "unit1-section1"


#billions of parameters of an installed model, 0 when it is not known
def paramsOfModel(models, name):
    for m in models:
        if m.name == name:
            if m.virtual:
                return 0.0
            return m.paramsB
    return None


#tokens a second a model of this size writes on a laptop, a demo model is instant
def speedOf(paramsB):
    if paramsB is None:
        return 30.0
    if paramsB == 0.0:
        return 400.0
    return max(4.0, 200.0 / (paramsB + 1.0))


#the memory and the installed models of this computer, nothing in it ever fails
async def readHardware(ctx):
    memory = resources.measureMemory()
    models = []
    try:
        models = await resources.localModels(ctx)
    except Exception:
        log.warning("installed models unknown", exc_info=True)
    return {"freeBytes": memory.available, "totalBytes": memory.total, "models": models}


#the free memory of the hardware, 0 when it is not known
def freeBytesOf(hardware):
    return int((hardware or {}).get("freeBytes") or 0)


#the installed models of the hardware
def modelsOf(hardware):
    return list((hardware or {}).get("models") or [])


#the model of every role from the built in choice, the improver planner picks for the quality asked
def fallbackModels(models, freeBytes, quality):
    out = {}
    if not models:
        return out
    memory = resources.Memory(max(freeBytes, 1), freeBytes, "planner")
    plan = resources.makePlan(models, memory, modeOfQuality[quality], keepFreeGb=1.0, ctxTokens=8192)
    for role in roles:
        if role == "embed":
            for m in models:
                if m.kind == "embed":
                    out[role] = m.name
                    break
            continue
        kind = roleKinds.get(role, "explain")
        if role in writingRoles and quality != "fast":
            kind = "design"
        chosen = plan.models.get(kind) or plan.models.get("explain")
        if chosen:
            out[role] = chosen
    return out


#the tiny section model and its larger fallback, both None when no tiny model is installed
def smallChoice(hardware):
    from .smallmode.models import chooseSmall
    names = []
    for m in modelsOf(hardware):
        names.append(m.name)
    return chooseSmall("section", names, freeBytesOf(hardware))


#the model of every role, the tier table first and the built in choice for any role it cannot fill
def chooseModels(hardware, quality):
    models = modelsOf(hardware)
    freeBytes = freeBytesOf(hardware)
    names = []
    for m in models:
        names.append(m.name)
    chosen = {}
    if pickModel is not None and names:
        for role in roles:
            try:
                tag = pickModel(role, names, freeBytes, quality)
            except Exception:
                #a broken tier table must never stop a course from being built
                log.warning("pickModel failed for %s", role, exc_info=True)
                tag = None
            if tag:
                chosen[role] = tag
    if len(chosen) < len(roles) and models:
        for role, tag in fallbackModels(models, freeBytes, quality).items():
            chosen.setdefault(role, tag)
    return chosen


#the quality, a slow computer with little free memory never gets best, tiny when the learner asked for it
def qualityFor(pace, hardware, wantTiny=False):
    if wantTiny:
        return "tiny"
    quality = qualityOfPace[pace]
    free = freeBytesOf(hardware)
    if free and free < 3 * resources.gb:
        quality = "fast"
    elif free and free < 8 * resources.gb and quality == "best":
        quality = "balanced"
    return quality


#the minutes a learner spends on one section
def sectionMinutes(steps, words):
    return steps * (words / wordsPerMinute + extrasPerStep)


#the minutes it takes the computer to write one section
def writeMinutes(steps, words, speed):
    tokens = steps * words * tokensPerWord * writeFactor
    return tokens / speed / 60.0


#what a learner can expect, minutes to the first lesson, in total and for each lesson
def estimate(units, sections, steps, words, speed, quality):
    slow = {"fast": 0.8, "balanced": 1.0, "best": 1.3, "tiny": 1.0}[quality]
    section = writeMinutes(steps, words, speed) * slow
    #a tiny model writes a section in about 15 short calls of about 150 tokens
    if quality == "tiny":
        section = 15 * 150 / speed / 60.0
    first = loadSeconds / 60.0 + (blueprintTokens + outlineTokens) / speed / 60.0 + section
    total = first + (units * (sections + 2) - 1) * section + units * outlineTokens / speed / 60.0
    study = sectionMinutes(steps, words) * sections
    return {"firstLessonMinutes": max(1, math.ceil(first)), "totalMinutes": max(1, math.ceil(total)),
            "minutesPerUnit": max(1, round(study)), "units": units}


#the hint of the learner profile for a field the learner did not state, or None
def hinted(given, hint, key, allowed):
    if key in given:
        return None
    value = str((hint or {}).get(key) or "").lower()
    if value in allowed:
        return value
    return None


#the plan of a build from the learning preferences, the computer and what is known of the learner
def planBuild(prefs, hardware, profileHint=None):
    given = dict(prefs or {})
    full = withDefaults(given)
    pace = hinted(given, profileHint, "pace", paceValues)
    if pace:
        full["pace"] = pace
    chunk = hinted(given, profileHint, "chunk", chunkValues)
    if chunk:
        full["chunk"] = chunk
    units = unitsOfLength[full["length"]] + unitsOfDepth[full["depth"]]
    units = max(3, min(10, units))
    steps = stepsOfChunk[full["chunk"]]
    words = int(round(wordsOfChunk[full["chunk"]] * wordsOfDetail[full["detail"]], -1))
    sections = sectionsOfDepth[full["depth"]] + sectionsOfPace[full["pace"]]
    #a unit should fit the minutes the learner has for one session
    perSection = sectionMinutes(steps, words)
    fits = int(full["sessionMinutes"] // perSection)
    sections = max(1, min(sections, max(fits, 1), 6))
    wantTiny = str(full.get("modelSize") or "").lower() == "tiny"
    quality = qualityFor(full["pace"], hardware, wantTiny)
    models = chooseModels(hardware, quality)
    smallFallback = ""
    if quality == "tiny":
        tinyTag, fallbackTag = smallChoice(hardware)
        #without a tiny model installed the plan quietly stays balanced
        if tinyTag is None:
            quality = "balanced"
            models = chooseModels(hardware, quality)
        else:
            smallFallback = fallbackTag or ""
    deeper = full["length"] != "short" and full["pace"] != "quick"
    extra = 0
    if deeper:
        extra = extraOfDepth[full["depth"]]
    speed = speedOf(paramsOfModel(modelsOf(hardware), models.get("section", "")))
    return {"units": units, "sectionsPerUnit": sections, "stepsPerSection": steps, "wordsPerStep": words,
            "quality": quality, "models": models, "firstReady": firstSection, "deeperLater": deeper,
            "extraSections": extra, "sessionMinutes": full["sessionMinutes"], "smallFallback": smallFallback,
            "estimate": estimate(units, sections, steps, words, speed, quality)}


#the lines that tell the model how big the units of this course are
def unitBudgetText(plan):
    if not plan:
        return ""
    return (f"\nThis learner asked for a course of about {plan['units']} units: plan at most {plan['units']} units, "
            f"fewer when the topic is small.")


#the lines that tell the model how big one unit is
def outlineBudgetText(plan):
    if not plan:
        return ""
    text = (f"\nSize of this page: {plan['sectionsPerUnit']} teaching sections, each with at most "
            f"{plan['stepsPerSection']} steps of about {plan['wordsPerStep']} words.")
    if plan.get("extraSections"):
        text += f" You may add up to {plan['extraSections']} more teaching sections for deeper study, after these."
    return text


#the sentence added to the focus of a section so its writer keeps to the words of a step
def focusBudget(plan, section):
    if section.get("kind") not in teachingKinds:
        return section.get("focus", "")
    base = (section.get("focus") or "").strip()
    note = f"Write {plan['stepsPerSection']} steps of about {plan['wordsPerStep']} words each."
    if "steps of about" in base:
        return base
    return (base + " " + note).strip()


#the units of a blueprint cut to the number the plan allows, the later units go
def trimUnits(bp, plan):
    if not plan:
        return bp
    units = bp.get("units") or []
    if len(units) > plan["units"]:
        bp["units"] = units[:plan["units"]]
    return bp


#the sections of an outline kept to the plan, the first teaching sections are the core path, a code section stays
#when there is one, sections past the core up to the extra count are marked supplementary and the rest are dropped
def applyOutlineBudget(outline, plan):
    if not plan:
        return outline
    teach = []
    rest = []
    for s in outline["sections"]:
        if s["kind"] in teachingKinds:
            teach.append(s)
        else:
            rest.append(s)
    core = teach[:plan["sectionsPerUnit"]]
    later = teach[plan["sectionsPerUnit"]:]
    for s in later:
        if s["kind"] == "code" and len(core) > 1:
            core[-1] = s
            later = []
            break
    extra = later[:plan.get("extraSections", 0)]
    sections = []
    for s in core:
        s["steps"] = list(s.get("steps") or [])[:plan["stepsPerSection"]]
        s["focus"] = focusBudget(plan, s)
        sections.append(s)
    sections.extend(rest)
    for s in extra:
        s["steps"] = list(s.get("steps") or [])[:plan["stepsPerSection"]]
        s["focus"] = focusBudget(plan, s)
        s["supplementary"] = True
        sections.append(s)
    outline["sections"] = sections
    return outline


#the models to try for a role of a task, the one the plan chose first, then the usual route
def routeModels(router, plan, role, task):
    tag = ((plan or {}).get("models") or {}).get(role)
    if not tag or tag not in getattr(router, "installed", []):
        return None
    route = [tag]
    for m in router.routeFor(task):
        if m not in route:
            route.append(m)
    return route
