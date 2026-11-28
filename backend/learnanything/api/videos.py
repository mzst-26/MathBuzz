#http api of explainer videos, the same security middleware as every route
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..modules.common import ModuleError
from ..orchestrator.videos import VideoService
from ..orchestrator.videos import noteMax
from .http import httpError
from .http import readJson

idText = {"type": "string", "maxLength": 80, "pattern": "^[A-Za-z0-9_-]+$"}
videoSchema = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "scope": {"type": "string", "enum": ["section", "step"], "default": "section"},
        "section_id": {"type": "string", "minLength": 1, "maxLength": 80, "pattern": "^[A-Za-z0-9_-]+$"},
        "step_id": {"anyOf": [idText, {"type": "null"}], "default": None},
        "kind": {"type": "string", "enum": ["new", "edit"], "default": "new"},
        "mode": {"anyOf": [{"type": "string", "enum": ["fix", "new"]}, {"type": "null"}], "default": None},
        "base_version": {"anyOf": [{"type": "integer", "minimum": 1, "maximum": 100000}, {"type": "null"}],
                         "default": None},
        "scene_index": {"anyOf": [{"type": "integer", "minimum": 0, "maximum": 50}, {"type": "null"}],
                        "default": None},
        "note": {"type": "string", "maxLength": noteMax, "default": ""},
    },
    "required": ["section_id"],
}
feedbackSchema = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "rating": {"type": "string", "enum": ["up", "down"]},
        "note": {"type": "string", "maxLength": noteMax, "default": ""},
    },
    "required": ["rating"],
}


#the service of this request
def serviceOf(request):
    return VideoService(request.app.state.ctx)


#the error answer of a service error, a plain 400 is a 422 for the student
def serviceError(error):
    status = error.status
    if status == 400:
        status = 422
    return httpError(status, error.message)


#make a video, answered at once while the job runs
async def makeVideo(request):
    body, problem = await readJson(request, videoSchema)
    if problem is not None:
        return problem
    try:
        found = serviceOf(request).create(request.path_params["unitId"], body)
    except ModuleError as error:
        return serviceError(error)
    return JSONResponse(found, status_code=202)


#the videos of a unit by section and step
async def listVideos(request):
    try:
        found = serviceOf(request).listVideos(request.path_params["unitId"])
    except ModuleError as error:
        return serviceError(error)
    return JSONResponse(found)


#one video with its plan and scenes
async def getVideo(request):
    try:
        found = serviceOf(request).view(request.path_params["videoId"])
    except ModuleError as error:
        return serviceError(error)
    return JSONResponse(found)


#stop a video
async def cancelVideo(request):
    try:
        found = serviceOf(request).cancel(request.path_params["videoId"])
    except ModuleError as error:
        return serviceError(error)
    return JSONResponse(found)


#a thumb up or down on a finished video
async def videoFeedback(request):
    body, problem = await readJson(request, feedbackSchema)
    if problem is not None:
        return problem
    try:
        found = serviceOf(request).feedback(request.path_params["videoId"], body["rating"], body["note"])
    except ModuleError as error:
        return serviceError(error)
    return JSONResponse(found)


routes = [
    Route("/api/units/{unitId}/videos", makeVideo, methods=["POST"]),
    Route("/api/units/{unitId}/videos", listVideos, methods=["GET"]),
    Route("/api/videos/{videoId}", getVideo, methods=["GET"]),
    Route("/api/videos/{videoId}/cancel", cancelVideo, methods=["POST"]),
    Route("/api/videos/{videoId}/feedback", videoFeedback, methods=["POST"]),
]
