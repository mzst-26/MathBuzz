#http api of the background improver, units and modules are checked like the other module routes
import re

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..modules.common import ModuleError
from ..refine.service import RefineService
from .http import httpError
from .http import readJson
from .http import readQuery

idPattern = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
patternMessage = "String should match pattern '^[A-Za-z0-9_-]{1,80}$'"

settingsSchema = {
    "type": "object",
    "properties": {
        "enabled": {"anyOf": [{"type": "boolean"}, {"type": "null"}], "default": None},
        "mode": {"anyOf": [{"type": "string", "enum": ["light", "balanced", "thorough"]}, {"type": "null"}],
                 "default": None},
        "keep_free_gb": {"anyOf": [{"type": "number", "minimum": 1, "maximum": 256}, {"type": "null"}],
                         "default": None},
    },
    "additionalProperties": False,
}

viewingSchema = {
    "type": "object",
    "properties": {"viewing": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,80}$"}},
}


#the 422 answer for a path value that does not match the id pattern, none when it does
def badPath(request, names):
    for name in names:
        if not idPattern.match(request.path_params[name]):
            item = {"type": "string_pattern_mismatch", "loc": ["path", name], "msg": patternMessage}
            return httpError(422, [item])
    return None


#the answer for an error of the modules area, a bad request is a 422 as before
def moduleProblem(error):
    status = error.status
    if status == 400:
        status = 422
    return httpError(status, error.message)


#the status of the improver
async def refineStatus(request):
    service = RefineService(request.app.state.ctx)
    return JSONResponse(await service.status())


#change the settings of the improver
async def refineSettings(request):
    body, problem = await readJson(request, settingsSchema)
    if problem is not None:
        return problem
    patch = {}
    for key in body:
        if body[key] is not None:
            patch[key] = body[key]
    settings, text = RefineService(request.app.state.ctx).saveSettings(patch)
    if text:
        return httpError(422, text)
    return JSONResponse(settings)


#the revisions of every section of a unit, viewing is the section on the screen
async def unitRevisions(request):
    bad = badPath(request, ["unit_id"])
    if bad is not None:
        return bad
    query, problem = readQuery(request, viewingSchema)
    if problem is not None:
        return problem
    service = RefineService(request.app.state.ctx)
    try:
        return JSONResponse(service.unitRevisions(request.path_params["unit_id"], query.get("viewing")))
    except ModuleError as error:
        return moduleProblem(error)


#the versions of one section
async def sectionRevisions(request):
    bad = badPath(request, ["unit_id", "section_id"])
    if bad is not None:
        return bad
    service = RefineService(request.app.state.ctx)
    try:
        return JSONResponse(service.revisions(request.path_params["unit_id"], request.path_params["section_id"]))
    except ModuleError as error:
        return moduleProblem(error)


#go back to an earlier version of a section
async def restoreRevision(request):
    bad = badPath(request, ["unit_id", "section_id"])
    if bad is not None:
        return bad
    text = request.path_params["rev"]
    if not text.isdigit() and not (text.startswith("-") and text[1:].isdigit()):
        return httpError(422, [{"type": "int_parsing", "loc": ["path", "rev"], "msg": "Input should be an integer"}])
    rev = int(text)
    if rev < 0 or rev > 100000:
        return httpError(422, [{"type": "greater_than_equal", "loc": ["path", "rev"],
                                "msg": "Input should be between 0 and 100000"}])
    service = RefineService(request.app.state.ctx)
    try:
        result = await service.restore(request.path_params["unit_id"], request.path_params["section_id"], rev)
        return JSONResponse(result)
    except ModuleError as error:
        return moduleProblem(error)


#after going back to an earlier version the section is left alone until the student asks for improvements
async def allowImprove(request):
    bad = badPath(request, ["unit_id", "section_id"])
    if bad is not None:
        return bad
    service = RefineService(request.app.state.ctx)
    try:
        return JSONResponse(service.allowImprove(request.path_params["unit_id"], request.path_params["section_id"]))
    except ModuleError as error:
        return moduleProblem(error)


#the learner asks for a section to be improved, the part they pointed at and their note go to the improver
improveRequestSchema = {
    "type": "object",
    "properties": {
        "stepId": {"anyOf": [{"type": "string", "maxLength": 80}, {"type": "null"}], "default": None},
        "blockIndex": {"anyOf": [{"type": "integer", "minimum": 0, "maximum": 1000}, {"type": "null"}],
                       "default": None},
        "kind": {"type": "string", "maxLength": 20, "default": "text"},
        "text": {"type": "string", "maxLength": 600, "default": ""},
        "note": {"type": "string", "maxLength": 300, "default": ""},
    },
}


async def improveRequest(request):
    bad = badPath(request, ["unit_id", "section_id"])
    if bad is not None:
        return bad
    body, problem = await readJson(request, improveRequestSchema)
    if problem is not None:
        return problem
    service = RefineService(request.app.state.ctx)
    try:
        return JSONResponse(service.requestImprovement(request.path_params["unit_id"],
                                                       request.path_params["section_id"], body))
    except ModuleError as error:
        return moduleProblem(error)


#the accepted improvements of a module
async def moduleImprovements(request):
    bad = badPath(request, ["module_id"])
    if bad is not None:
        return bad
    service = RefineService(request.app.state.ctx)
    try:
        return JSONResponse(service.improvements(request.path_params["module_id"]))
    except ModuleError as error:
        return moduleProblem(error)


routes = [
    Route("/api/refine/status", refineStatus, methods=["GET"]),
    Route("/api/refine/settings", refineSettings, methods=["POST"]),
    Route("/api/units/{unit_id}/revisions", unitRevisions, methods=["GET"]),
    Route("/api/units/{unit_id}/sections/{section_id}/revisions", sectionRevisions, methods=["GET"]),
    Route("/api/units/{unit_id}/sections/{section_id}/revisions/allow-improve", allowImprove, methods=["POST"]),
    Route("/api/units/{unit_id}/sections/{section_id}/revisions/{rev}/restore", restoreRevision, methods=["POST"]),
    Route("/api/modules/{module_id}/improvements", moduleImprovements, methods=["GET"]),
    Route("/api/units/{unit_id}/sections/{section_id}/improve-request", improveRequest, methods=["POST"]),
]
