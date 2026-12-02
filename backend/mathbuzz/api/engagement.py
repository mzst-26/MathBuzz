#the Engagement Centre, insights, the learner profile with corrections, the timeline, feedback and privacy controls
import json

from starlette.responses import JSONResponse
from starlette.responses import Response
from starlette.routing import Route

from ..engagement import correctProfile
from ..engagement import deleteLearnerData
from ..engagement import exportLearnerData
from ..engagement import insights
from ..engagement import learnerProfile
from ..engagement import pruneExpired
from ..engagement import record
from ..engagement import saveFeedback
from ..engagement import studySessions
from ..engagement import timeline
from ..engagement.privacy import deleteGroups
from ..engagement.store import eventKinds
from ..engagement.store import retentionChoices
from ..engagement.store import retentionDays
from ..engagement.store import setRetentionDays
from ..engagement.store import targetKinds
from .http import httpError
from .http import readJson
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace

eventSchema = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": eventKinds},
        "payload": {"type": "object", "default": {}},
    },
    "required": ["kind"],
}
feedbackSchema = {
    "type": "object",
    "properties": {
        "target": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": targetKinds},
                "id": {"type": "string", "minLength": 1, "maxLength": 120},
                "unitId": {"type": "string", "maxLength": 120, "default": ""},
                "conceptId": {"type": "string", "maxLength": 120, "default": ""},
            },
            "required": ["kind", "id"],
        },
        "verdict": {"type": "string", "enum": ["up", "down"]},
        "note": {"type": "string", "maxLength": 300, "default": ""},
    },
    "required": ["target", "verdict"],
}
correctSchema = {
    "type": "object",
    "properties": {
        "conceptId": {"type": "string", "minLength": 1},
        "state": {"type": "string", "enum": ["understood", "struggling", "gap", "clear"]},
    },
    "required": ["conceptId", "state"],
}
settingsSchema = {"type": "object", "properties": {"retentionDays": {"type": "integer", "enum": retentionChoices}},
                  "required": ["retentionDays"]}
deleteSchema = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": deleteGroups + eventKinds},
        "confirm": {"type": "boolean", "default": False},
    },
}


#the space of a request or the 404 answer
def spaceOr404(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return ctx, spaceId, missingSpace()
    return ctx, spaceId, None


#the learner profile
async def getProfile(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    return JSONResponse(learnerProfile(ctx.db, spaceId))


#the insights
async def getInsights(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    return JSONResponse(insights(ctx.db, spaceId))


#the timeline
async def getTimeline(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    return JSONResponse({"items": timeline(ctx.db, spaceId)})


#record one learning event
async def postEvent(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, eventSchema)
    if problem is not None:
        return problem
    record(ctx.db, spaceId, body["kind"], body["payload"])
    return JSONResponse({"ok": True})


#the study sessions of study mode, newest first
async def getStudy(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    return JSONResponse({"sessions": studySessions(ctx.db, spaceId)})


#thumbs up or down with an optional note on one output
async def postFeedback(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, feedbackSchema)
    if problem is not None:
        return problem
    saved = saveFeedback(ctx.db, spaceId, body["target"], body["verdict"], body["note"])
    if saved is None:
        return httpError(422, "That feedback could not be saved.")
    return JSONResponse({"ok": True, "feedback": saved})


#the learner says what the profile got wrong about a concept
async def postCorrection(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, correctSchema)
    if problem is not None:
        return problem
    done = correctProfile(ctx.db, spaceId, body["conceptId"], body["state"])
    if done is None:
        return httpError(404, "Concept not found")
    return JSONResponse({"ok": True, "correction": done})


#the retention setting and the choices, it applies to every module
async def getSettings(request):
    ctx = ctxOf(request)
    return JSONResponse({"retentionDays": retentionDays(ctx.db), "choices": retentionChoices,
                         "groups": deleteGroups})


#change the retention and apply it at once
async def putSettings(request):
    ctx = ctxOf(request)
    body, problem = await readJson(request, settingsSchema)
    if problem is not None:
        return problem
    setRetentionDays(ctx.db, body["retentionDays"])
    removed = pruneExpired(ctx.db)
    return JSONResponse({"retentionDays": retentionDays(ctx.db), "removed": removed})


#everything stored about the learner in this module as a json file
async def exportData(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body = json.dumps(exportLearnerData(ctx.db, spaceId), indent=2, ensure_ascii=False)
    headers = {"Content-Disposition": 'attachment; filename="learner-data.json"'}
    return Response(body, media_type="application/json", headers=headers)


#delete all learner data of this module or one kind, the request must say it was confirmed
async def deleteData(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, deleteSchema)
    if problem is not None:
        return problem
    if not body["confirm"]:
        return httpError(409, "Deleting needs confirmation.")
    removed = deleteLearnerData(ctx.db, spaceId, body.get("kind"))
    return JSONResponse({"ok": True, "deleted": removed})


routes = [
    Route("/api/spaces/{spaceId}/engagement/profile", getProfile, methods=["GET"]),
    Route("/api/spaces/{spaceId}/engagement/insights", getInsights, methods=["GET"]),
    Route("/api/spaces/{spaceId}/engagement/timeline", getTimeline, methods=["GET"]),
    Route("/api/spaces/{spaceId}/engagement/events", postEvent, methods=["POST"]),
    Route("/api/spaces/{spaceId}/engagement/study", getStudy, methods=["GET"]),
    Route("/api/spaces/{spaceId}/engagement/feedback", postFeedback, methods=["POST"]),
    Route("/api/spaces/{spaceId}/engagement/correct", postCorrection, methods=["POST"]),
    Route("/api/spaces/{spaceId}/engagement/export", exportData, methods=["GET"]),
    Route("/api/spaces/{spaceId}/engagement/delete", deleteData, methods=["POST"]),
    Route("/api/engagement/settings", getSettings, methods=["GET"]),
    Route("/api/engagement/settings", putSettings, methods=["PUT"]),
]
