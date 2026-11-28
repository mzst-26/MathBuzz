#the conversation with the tutor, the messages, a chat turn, a lesson and thumbs up or down
#the model picker, Compare, Draw it and memory routes live in tutor_models.py and tutor_memory.py
import json

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..tutor import Tutor
from ..tutor.adapt import reasonIds
from ..tutor.selection import cleanSelection
from .tutor_memory import routes as memoryRoutes
from .tutor_models import routes as modelRoutes
from .http import httpError
from .http import readJson
from .http import readQuery
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace
from .shared import nullable
from .shared import streamEvents

messagesSchema = {
    "type": "object",
    "properties": {"limit": {"type": "integer", "default": 200}},
}
#a part of the module page the student selected, the server checks and cuts it again (tutor/selection.py)
selectionSchema = {
    "type": "object",
    "properties": {
        "unitId": {"type": "string", "maxLength": 80},
        "sectionId": {"type": "string", "maxLength": 80},
        "stepId": {"type": "string", "maxLength": 80},
        "blockIndex": {"type": "integer"},
        "kind": {"type": "string", "maxLength": 20},
        "text": {"type": "string", "maxLength": 20000},
        "specSummary": {"type": "string", "maxLength": 2000},
        "action": {"type": "string", "maxLength": 20},
    },
}
chatSchema = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "minLength": 1, "maxLength": 8000},
        "mode": {"type": "string", "enum": ["guide", "explain", "quiz"], "default": "guide"},
        "concept_id": nullable({"type": "string"}),
        #the module step the ask dock is opened on
        "context": nullable({"type": "string", "maxLength": 4000}),
        #a teaching strategy named by a quick button of the ask dock, unknown values are ignored
        "strategy": nullable({"type": "string", "maxLength": 40}),
        #an installed model the student picked, null or empty is Auto
        "model": nullable({"type": "string", "maxLength": 200}),
        #a quick action chip of the module, its prompt stays on the server
        "chip": nullable({"type": "string", "maxLength": 80}),
        #the unit and the step title the dock is on, they place memory
        "page": {"type": "string", "maxLength": 120, "default": ""},
        "step": {"type": "string", "maxLength": 120, "default": ""},
        "selection": nullable(selectionSchema),
    },
    "required": ["text"],
}
feedbackSchema = {
    "type": "object",
    "properties": {
        "message_id": {"type": "string"},
        "value": {"type": "integer", "enum": [-1, 1]},
        #why an answer was not helpful, they adjust the model after three of the same
        "reasons": nullable({"type": "array", "items": {"type": "string", "enum": reasonIds()}, "maxItems": 5}),
        "note": {"type": "string", "maxLength": 300, "default": ""},
    },
    "required": ["message_id", "value"],
}
lessonSchema = {
    "type": "object",
    "properties": {"strategy": nullable({"type": "string"})},
}


#the saved messages of a space, creator messages are not part of the chat
async def listMessages(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    query, problem = readQuery(request, messagesSchema)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    sql = ("SELECT * FROM (SELECT * FROM messages WHERE space_id=? AND kind != 'creator' "
           "ORDER BY created_at DESC LIMIT ?) ORDER BY created_at")
    found = []
    for row in ctx.db.all(sql, (spaceId, min(query["limit"], 500))):
        found.append({"id": row["id"], "role": row["role"], "kind": row["kind"], "content": row["content"],
                      "concept_id": row["concept_id"], "meta": json.loads(row["meta_json"] or "{}"),
                      "created_at": row["created_at"]})
    return JSONResponse(found)


#one chat turn, the answer streams back as server sent events
async def chat(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, chatSchema)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    selection, text = cleanSelection(body["selection"])
    if text:
        return httpError(422, [{"type": "value_error", "loc": ["body", "selection"], "msg": text}])
    events = Tutor(ctx).turn(spaceId, body["text"].strip(), body["mode"], body["concept_id"], body["context"],
                             body["strategy"], body["model"], body["chip"], body["page"], body["step"], selection)
    return streamEvents(events)


#thumbs up or down on an answer
async def feedback(request):
    body, problem = await readJson(request, feedbackSchema)
    if problem is not None:
        return problem
    try:
        result = Tutor(ctxOf(request)).feedback(request.path_params["spaceId"], body["message_id"], body["value"],
                                                body["reasons"], body["note"])
    except KeyError:
        return httpError(404, "Message not found")
    answer = {"ok": True}
    answer.update(result)
    return JSONResponse(answer)


#a lesson on a concept, it streams back as server sent events
async def lesson(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, lessonSchema)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    return streamEvents(Tutor(ctx).lesson(spaceId, request.path_params["conceptId"], body["strategy"]))


routes = [
    Route("/api/spaces/{spaceId}/messages", listMessages, methods=["GET"]),
    Route("/api/spaces/{spaceId}/chat", chat, methods=["POST"]),
    Route("/api/spaces/{spaceId}/feedback", feedback, methods=["POST"]),
    Route("/api/spaces/{spaceId}/concepts/{conceptId}/lesson", lesson, methods=["POST"]),
]
routes.extend(modelRoutes)
routes.extend(memoryRoutes)
