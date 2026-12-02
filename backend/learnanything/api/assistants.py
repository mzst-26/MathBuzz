#http api of the subject assistants, the list for the picker and the choice of one module
import re

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..assistants import store
from ..assistants import specialists
from ..assistants.load import loadProfiles
from ..assistants.select import mathsProfiles
from ..assistants.views import assistantList
from ..assistants.views import moduleView
from .http import httpError
from .http import readJson

idPattern = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
patternMessage = "String should match pattern '^[A-Za-z0-9_-]{1,80}$'"

choiceSchema = {
    "type": "object",
    "properties": {
        "profile": {"type": "string", "pattern": "^[a-z0-9.-]{1,40}$"},
        "secondary": {"anyOf": [{"type": "string", "pattern": "^[a-z0-9.-]{1,40}$"}, {"type": "null"}]},
        "exam": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
    },
    "additionalProperties": False,
    "minProperties": 1,
}


#the 422 answer for a module id that does not match the id pattern, none when it fits
def badModuleId(request):
    moduleId = request.path_params["moduleId"]
    if idPattern.match(moduleId):
        return None
    item = {"type": "string_pattern_mismatch", "loc": ["path", "moduleId"], "msg": patternMessage}
    return httpError(422, [item])


#the error answer when the space is missing or from before modules, none when it is a module
def moduleProblem(db, moduleId):
    row, profile = store.moduleRow(db, moduleId)
    if row is None:
        return httpError(404, "Module not found")
    if not profile.get("module"):
        return httpError(409, "legacy")
    return None


#problems with a choice the student sent, the ids must be real assistants
def choiceProblems(change, profiles):
    problems = []
    chosen = change.get("profile")
    if chosen is not None and chosen != "auto":
        found = profiles.get(chosen)
        if found is None or found["kind"] == "overlay" or chosen not in mathsProfiles:
            problems.append(f"Unknown assistant: {chosen}")
    secondary = change.get("secondary")
    if secondary is not None and secondary != "none":
        found = profiles.get(secondary)
        if found is None or found["kind"] != "subject" or secondary not in mathsProfiles:
            problems.append(f"Unknown collaborating specialist: {secondary}")
    return problems


#every assistant with what it does differently, its workflow and its tools
async def listAssistants(request):
    return JSONResponse(assistantList(None, getattr(request.app.state.ctx.router, "installed", [])))


#the assistant of one module and why it was picked
async def getModuleAssistant(request):
    problem = badModuleId(request)
    if problem is not None:
        return problem
    db = request.app.state.ctx.db
    moduleId = request.path_params["moduleId"]
    problem = moduleProblem(db, moduleId)
    if problem is not None:
        return problem
    pick = store.choiceForModule(db, moduleId)
    stored = store.readAssistant(db, moduleId) or {}
    return JSONResponse(moduleView(moduleId, pick, stored.get("override") or {}))


#the student changes the assistant, profile auto goes back to the automatic pick
async def setModuleAssistant(request):
    problem = badModuleId(request)
    if problem is not None:
        return problem
    db = request.app.state.ctx.db
    moduleId = request.path_params["moduleId"]
    problem = moduleProblem(db, moduleId)
    if problem is not None:
        return problem
    change, problem = await readJson(request, choiceSchema)
    if problem is not None:
        return problem
    problems = choiceProblems(change, loadProfiles())
    if problems:
        return httpError(422, "; ".join(problems))
    stored = store.writeOverride(db, moduleId, change)
    if stored is None:
        return httpError(404, "Module not found")
    db.logEvent(moduleId, "assistant_changed", change)
    pick = store.choiceForModule(db, moduleId)
    return JSONResponse(moduleView(moduleId, pick, stored.get("override") or {}))


#the identity of one step, the same specialist doing the same role on the same target with the same outcome
def stepKey(event):
    target = event.get("target") or {}
    return (event.get("specialist"), event.get("role"), target.get("id"), event.get("outcome"))


#consecutive repeats of one step become a single event, the last one kept with a count of how many it stands for
def collapseEvents(events):
    collapsed = []
    for event in events:
        if collapsed and stepKey(collapsed[-1]) == stepKey(event):
            count = collapsed[-1].get("count", 1) + 1
            collapsed[-1] = dict(event, count=count)
        else:
            collapsed.append(dict(event, count=1))
    return collapsed


#the specialist models of a module, whether each is installed, and the log of who did what
async def getSpecialists(request):
    spaceId = request.path_params["spaceId"]
    if not idPattern.match(spaceId):
        return httpError(404, "Module not found")
    ctx = request.app.state.ctx
    events = specialists.readEvents(ctx.db, spaceId)
    if events is None:
        return httpError(404, "Module not found")
    installed = getattr(ctx.router, "installed", [])
    return JSONResponse({"specialists": specialists.teamRoster(ctx.db, spaceId, installed),
                         "events": collapseEvents(events)})


routes = [
    Route("/api/spaces/{spaceId}/specialists", getSpecialists, methods=["GET"]),
    Route("/api/assistants", listAssistants, methods=["GET"]),
    Route("/api/modules/{moduleId}/assistant", getModuleAssistant, methods=["GET"]),
    Route("/api/modules/{moduleId}/assistant", setModuleAssistant, methods=["POST"]),
]
