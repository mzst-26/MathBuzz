#http api of the learning preferences, the choices with plain words and a preview of what a choice means
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..ai.planner import planBuild
from ..ai.planner import readHardware
from ..learning.preferences import cleanPreferences
from ..learning.preferences import defaultPreferences
from ..learning.preferences import maxMinutes
from ..learning.preferences import minMinutes
from .http import httpError
from .http import readJson
from .shared import ctxOf

#the questions a learner answers, each choice with a label and one short explanation, no model names anywhere
choiceText = [
    {"key": "pace", "label": "How quickly do you want to learn?",
     "help": "Quicker means shorter lessons, ready sooner.",
     "options": [
         {"value": "quick", "label": "Quickly", "help": "The essentials first, and your first lesson is ready fast."},
         {"value": "steady", "label": "Steadily", "help": "A balanced pace with time to practise."},
         {"value": "thorough", "label": "Carefully", "help": "Take your time, with more care and practice."}]},
    {"key": "length", "label": "How long should the course be?", "help": "The number of units in the course.",
     "options": [
         {"value": "short", "label": "Short", "help": "A few units on the core ideas."},
         {"value": "standard", "label": "Standard", "help": "A full course of about six units."},
         {"value": "extensive", "label": "Extensive", "help": "A long course that covers the topic widely."}]},
    {"key": "depth", "label": "How deeply do you want to understand it?", "help": "How far each unit goes.",
     "options": [
         {"value": "overview", "label": "Overview", "help": "Enough to follow the ideas and talk about them."},
         {"value": "working", "label": "Working knowledge", "help": "Enough to use it on your own problems."},
         {"value": "expert", "label": "Expert", "help": "The details, the edge cases and the reasons why."}]},
    {"key": "chunk", "label": "How much do you want to see at once?", "help": "The size of each step in a lesson.",
     "options": [
         {"value": "small", "label": "A little at a time", "help": "Short steps, one idea each."},
         {"value": "medium", "label": "A medium amount", "help": "A few ideas in each step."},
         {"value": "large", "label": "A lot at once", "help": "Longer steps that go further together."}]},
    {"key": "detail", "label": "How much detail do you like?", "help": "How much each explanation says.",
     "options": [
         {"value": "light", "label": "Light", "help": "Short and to the point."},
         {"value": "balanced", "label": "Balanced", "help": "Clear explanations with an example."},
         {"value": "rich", "label": "Rich", "help": "Full explanations with extra examples."}]},
    {"key": "modelSize", "label": "How heavy can the work be for this computer?",
     "help": "Lighter work suits older laptops, lessons may be a little simpler.",
     "options": [
         {"value": "auto", "label": "Automatic", "help": "Chosen from what this computer can do."},
         {"value": "tiny", "label": "Lightest (for older laptops)",
          "help": "Very small helpers that run on almost any computer."}]},
]
minutesText = {"key": "sessionMinutes", "label": "How long is one study session?",
               "help": "A unit is planned to fit about this many minutes.", "min": minMinutes, "max": maxMinutes,
               "step": 5, "default": defaultPreferences["sessionMinutes"]}


#the choices, their defaults and the plain words for every one
async def getPreferences(request):
    return JSONResponse({"defaults": dict(defaultPreferences), "fields": choiceText, "sessionMinutes": minutesText})


#the time as a few plain words
def minutesWords(n):
    if n <= 1:
        return "about a minute"
    return f"about {n} minutes"


#what the plan means for the learner, in plain words and without any technical detail
def previewOf(plan):
    est = plan["estimate"]
    first = est["firstLessonMinutes"]
    units = plan["units"]
    unitWord = "units"
    if units == 1:
        unitWord = "unit"
    summary = f"About {first} minutes to the first lesson, {units} {unitWord}."
    if first <= 1:
        summary = f"About a minute to the first lesson, {units} {unitWord}."
    return {"firstLessonMinutes": first, "units": units, "minutesPerUnit": est["minutesPerUnit"],
            "totalMinutes": est["totalMinutes"], "summary": summary,
            "detail": f"Each unit takes {minutesWords(est['minutesPerUnit'])} to study. The whole course is ready "
                      f"in {minutesWords(est['totalMinutes'])}, and you can start before that."}


#the preview of a choice of learning preferences
async def previewPreferences(request):
    schema = {"type": "object", "properties": {"prefs": {"type": "object", "default": {}}}, "default": {}}
    body, problem = await readJson(request, schema)
    if problem is not None:
        return problem
    prefs, errors = cleanPreferences(body.get("prefs") or {})
    if errors:
        return httpError(422, errors[0])
    hardware = await readHardware(ctxOf(request))
    plan = planBuild(prefs, hardware, None)
    answer = previewOf(plan)
    answer["preferences"] = prefs
    return JSONResponse(answer)


routes = [
    Route("/api/preferences", getPreferences, methods=["GET"]),
    Route("/api/preferences/preview", previewPreferences, methods=["POST"]),
]
