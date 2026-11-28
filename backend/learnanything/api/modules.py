#the http api of the module system (docs/MODULE_SYSTEM.md sections 4 and 6), the same security middleware as every route
import json
import logging

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..ai.errors import AIUnavailable
from ..core.coord import activity
from ..modules.common import ModuleError
from ..modules.service import ModuleService
from ..orchestrator.exercises import Exercises
from .http import eventLine
from .http import eventStream
from .http import httpError
from .http import readJson
from .http import readQuery
from .http import validationError

log = logging.getLogger("learnanything.api")
streamFailed = "Something went wrong while answering. Check the terminal for details."

creatorInSchema = {"type": "object", "properties": {"text": {"type": "string", "minLength": 1, "maxLength": 4000}},
                   "required": ["text"]}
tokenInSchema = {"type": "object", "properties": {"token": {"type": "string", "minLength": 1, "maxLength": 200}},
                 "required": ["token"]}
regenerateInSchema = {"type": "object", "properties": {
    "instructions": {"type": "string", "maxLength": 2000, "default": ""},
    "section_id": {"anyOf": [{"type": "string", "maxLength": 80}, {"type": "null"}], "default": None},
}}
studiedInSchema = {"type": "object", "properties": {"studied": {"type": "boolean"}}, "required": ["studied"]}
rateInSchema = {"type": "object", "properties": {"rating": {"type": "string", "enum": ["got", "shaky", "lost"]}},
                "required": ["rating"]}
#rev is the version of the section on screen, minus one is the version without revision metadata
explainInSchema = {"type": "object", "properties": {
    "text": {"type": "string", "minLength": 1, "maxLength": 4000},
    "rev": {"anyOf": [{"type": "integer", "minimum": -1, "maximum": 100000}, {"type": "null"}], "default": None},
}, "required": ["text"]}
hintInSchema = {"type": "object", "properties": {
    "text": {"type": "string", "maxLength": 4000, "default": ""},
    "level": {"type": "integer", "minimum": 1, "maximum": 3},
    "rev": {"anyOf": [{"type": "integer", "minimum": -1, "maximum": 100000}, {"type": "null"}], "default": None},
}, "required": ["level"]}
feedbackInSchema = {"type": "object", "properties": {"value": {"enum": [-1, 1]}}, "required": ["value"]}
codeInSchema = {"type": "object", "properties": {"code": {"type": "string", "maxLength": 20000}}, "required": ["code"]}
viewingSchema = {"type": "object", "properties": {"viewing": {"type": "string", "maxLength": 80}}}


#the module service of a request
def serviceOf(request):
    return ModuleService(request.app.state.ctx)


#the error answer of a module error, a 400 is answered as 422 like before
def moduleProblem(error):
    status = error.status
    if status == 400:
        status = 422
    return httpError(status, error.message)


#a stream of creator events as server sent events, an error event instead of a broken stream, then the end
async def creatorEvents(events):
    try:
        async for event in events:
            yield eventLine(event)
    except AIUnavailable as error:
        yield eventLine({"type": "error", "text": str(error)})
    except Exception:
        #the stream must always end cleanly for the browser
        log.exception("stream failed")
        yield eventLine({"type": "error", "text": streamFailed})
    yield eventLine({"type": "end"})


async def listModules(request):
    return JSONResponse(serviceOf(request).cards())


#a new module from a request, preferences and files
async def createModule(request):
    ctx = request.app.state.ctx
    form = await request.form()
    text = form.get("request", "")
    prefsText = form.get("prefs", "{}")
    if not isinstance(text, str) or len(text) > 4000:
        return validationError([{"loc": ["request"], "msg": "String should have at most 4000 characters"}])
    if not isinstance(prefsText, str) or len(prefsText) > 2000:
        return validationError([{"loc": ["prefs"], "msg": "String should have at most 2000 characters"}])
    try:
        prefs = json.loads(prefsText or "{}")
    except ValueError:
        prefs = None
    if not isinstance(prefs, dict):
        return httpError(422, "prefs must be a JSON object")
    limit = ctx.settings.maxUploadMb * 1024 * 1024
    files = []
    for f in form.getlist("files")[:20]:
        if isinstance(f, str):
            continue
        files.append((f.filename or "upload", await f.read(limit + 1)))
    try:
        return JSONResponse(serviceOf(request).create(text, prefs, files))
    except ModuleError as error:
        return moduleProblem(error)


#a read view of a module by its id, the view is a method name of the service
async def moduleRead(request, view):
    try:
        return JSONResponse(view(request.path_params["moduleId"]))
    except ModuleError as error:
        return moduleProblem(error)


async def getModule(request):
    return await moduleRead(request, serviceOf(request).moduleView)


async def moduleGraph(request):
    return await moduleRead(request, serviceOf(request).graph)


async def moduleLearning(request):
    return await moduleRead(request, serviceOf(request).learning)


async def creatorHistory(request):
    return await moduleRead(request, serviceOf(request).creatorHistory)


#the module section queue, 0 is being written now
async def moduleQueue(request):
    return await moduleRead(request, serviceOf(request).queueView)


#one turn of the creator chat as an event stream
async def creator(request):
    body, problem = await readJson(request, creatorInSchema)
    if problem is not None:
        return problem
    svc = serviceOf(request)
    moduleId = request.path_params["moduleId"]
    try:
        svc.space(moduleId)
    except ModuleError as error:
        return moduleProblem(error)
    return eventStream(creatorEvents(svc.creator(moduleId, body["text"].strip())))


#the learners answer when research found too little to build the module from
async def provideContext(request):
    body, problem = await readJson(request, creatorInSchema)
    if problem is not None:
        return problem
    try:
        return JSONResponse(serviceOf(request).provideContext(request.path_params["moduleId"], body["text"]))
    except ModuleError as error:
        return moduleProblem(error)


#try a failed build again
async def retryBuild(request):
    try:
        return JSONResponse(serviceOf(request).retryBuild(request.path_params["moduleId"]))
    except ModuleError as error:
        return moduleProblem(error)


async def creatorConfirm(request):
    body, problem = await readJson(request, tokenInSchema)
    if problem is not None:
        return problem
    try:
        return JSONResponse(await serviceOf(request).confirm(request.path_params["moduleId"], body["token"]))
    except ModuleError as error:
        return moduleProblem(error)


async def creatorCancel(request):
    body, problem = await readJson(request, tokenInSchema)
    if problem is not None:
        return problem
    try:
        return JSONResponse(serviceOf(request).cancel(request.path_params["moduleId"], body["token"]))
    except ModuleError as error:
        return moduleProblem(error)


async def convert(request):
    try:
        return JSONResponse(serviceOf(request).convert(request.path_params["moduleId"]), status_code=202)
    except ModuleError as error:
        return moduleProblem(error)


#the unit page, viewing is the section the student is looking at and the queue continues from there
async def getUnit(request):
    query, problem = readQuery(request, viewingSchema)
    if problem is not None:
        return problem
    try:
        return JSONResponse(serviceOf(request).unitDetail(request.path_params["unitId"], query.get("viewing")))
    except ModuleError as error:
        return moduleProblem(error)


#move a planned or failed section to the front of the queue, 409 when it is already written
async def writeNow(request):
    try:
        out = await serviceOf(request).writeNow(request.path_params["unitId"], request.path_params["sectionId"])
        return JSONResponse(out)
    except ModuleError as error:
        return moduleProblem(error)


async def regenerate(request):
    body, problem = await readJson(request, regenerateInSchema)
    if problem is not None:
        return problem
    try:
        out = await serviceOf(request).regenerate(request.path_params["unitId"], body["instructions"],
                                                  body["section_id"])
        return JSONResponse(out)
    except ModuleError as error:
        return moduleProblem(error)


async def studied(request):
    body, problem = await readJson(request, studiedInSchema)
    if problem is not None:
        return problem
    try:
        return JSONResponse(serviceOf(request).setStudied(request.path_params["unitId"], body["studied"]))
    except ModuleError as error:
        return moduleProblem(error)


async def rate(request):
    body, problem = await readJson(request, rateInSchema)
    if problem is not None:
        return problem
    try:
        out = serviceOf(request).rate(request.path_params["unitId"], request.path_params["stepId"], body["rating"])
        return JSONResponse(out)
    except ModuleError as error:
        return moduleProblem(error)


#check my explanation of a step
async def explain(request):
    body, problem = await readJson(request, explainInSchema)
    if problem is not None:
        return problem
    if not body["text"].strip():
        return httpError(422, "Write your explanation first.")
    try:
        out = await serviceOf(request).explain(request.path_params["unitId"], request.path_params["stepId"],
                                               body["text"], body["rev"])
        return JSONResponse(out)
    except ModuleError as error:
        return moduleProblem(error)


#a hint of level 1 to 3 for an explanation of a step
async def explainHint(request):
    body, problem = await readJson(request, hintInSchema)
    if problem is not None:
        return problem
    try:
        out = await serviceOf(request).explainHint(request.path_params["unitId"], request.path_params["stepId"],
                                                   body["text"], body["level"], body["rev"])
        return JSONResponse(out)
    except ModuleError as error:
        return moduleProblem(error)


#thumbs up or down on a check my explanation verdict
async def checkFeedback(request):
    body, problem = await readJson(request, feedbackInSchema)
    if problem is not None:
        return problem
    try:
        return JSONResponse(serviceOf(request).checkFeedback(request.path_params["checkId"], body["value"]))
    except ModuleError as error:
        return moduleProblem(error)


async def checkExercise(request):
    body, problem = await readJson(request, codeInSchema)
    if problem is not None:
        return problem
    try:
        activity.touch("exercise")
        out = await Exercises(request.app.state.ctx).check(request.path_params["exerciseId"], body["code"])
        return JSONResponse(out)
    except ModuleError as error:
        return moduleProblem(error)


async def exerciseHint(request):
    try:
        return JSONResponse({"hint": Exercises(request.app.state.ctx).hint(request.path_params["exerciseId"])})
    except ModuleError as error:
        return moduleProblem(error)


async def exerciseSolution(request):
    try:
        return JSONResponse(Exercises(request.app.state.ctx).solution(request.path_params["exerciseId"]))
    except ModuleError as error:
        return moduleProblem(error)


routes = [
    Route("/api/modules", listModules, methods=["GET"]),
    Route("/api/modules", createModule, methods=["POST"]),
    Route("/api/modules/{moduleId}", getModule, methods=["GET"]),
    Route("/api/modules/{moduleId}/graph", moduleGraph, methods=["GET"]),
    Route("/api/modules/{moduleId}/learning", moduleLearning, methods=["GET"]),
    Route("/api/modules/{moduleId}/creator", creatorHistory, methods=["GET"]),
    Route("/api/modules/{moduleId}/creator", creator, methods=["POST"]),
    Route("/api/modules/{moduleId}/creator/confirm", creatorConfirm, methods=["POST"]),
    Route("/api/modules/{moduleId}/creator/cancel", creatorCancel, methods=["POST"]),
    Route("/api/modules/{moduleId}/convert", convert, methods=["POST"]),
    Route("/api/modules/{moduleId}/context", provideContext, methods=["POST"]),
    Route("/api/modules/{moduleId}/retry", retryBuild, methods=["POST"]),
    Route("/api/modules/{moduleId}/queue", moduleQueue, methods=["GET"]),
    Route("/api/units/{unitId}", getUnit, methods=["GET"]),
    Route("/api/units/{unitId}/sections/{sectionId}/write-now", writeNow, methods=["POST"]),
    Route("/api/units/{unitId}/regenerate", regenerate, methods=["POST"]),
    Route("/api/units/{unitId}/studied", studied, methods=["POST"]),
    Route("/api/units/{unitId}/steps/{stepId}/rate", rate, methods=["POST"]),
    Route("/api/units/{unitId}/steps/{stepId}/explain", explain, methods=["POST"]),
    Route("/api/units/{unitId}/steps/{stepId}/explain-hint", explainHint, methods=["POST"]),
    Route("/api/explain-checks/{checkId}/feedback", checkFeedback, methods=["POST"]),
    Route("/api/exercises/{exerciseId}/check", checkExercise, methods=["POST"]),
    Route("/api/exercises/{exerciseId}/hint", exerciseHint, methods=["GET"]),
    Route("/api/exercises/{exerciseId}/solution", exerciseSolution, methods=["GET"]),
]
