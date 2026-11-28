#the Memory view of the tutor, list, add, edit, pin, delete, forget everything, export and remember this
import json

from starlette.responses import JSONResponse
from starlette.responses import Response
from starlette.routing import Route

from ..tutor.feedback import rememberAnswer
from ..tutor.memory import kindLabels
from ..tutor.memory import memMax
from ..tutor.memory import memText
from ..tutor.memstore import MemoryStore
from .http import httpError
from .http import readJson
from .http import readQuery
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace
from .shared import nullable

listSchema = {"type": "object", "properties": {"q": {"type": "string", "maxLength": 200, "default": ""}}}
addSchema = {
    "type": "object",
    "properties": {
        #a helpful answer is only made from ratings and Remember this
        "kind": {"type": "string", "enum": ["preference", "fact-about-me", "note", "misconception"]},
        "text": {"type": "string", "minLength": 1, "maxLength": memText},
        "page": {"type": "string", "maxLength": 120, "default": ""},
        "step": {"type": "string", "maxLength": 120, "default": ""},
    },
    "required": ["kind", "text"],
}
changeSchema = {
    "type": "object",
    "properties": {
        "text": nullable({"type": "string", "minLength": 1, "maxLength": memText}),
        "pinned": nullable({"type": "boolean"}),
    },
}
rememberSchema = {"type": "object", "properties": {"message_id": {"type": "string"}}, "required": ["message_id"]}


#an item as the interface sees it
def publicItem(item):
    return {"id": item["id"], "kind": item["kind"], "label": kindLabels.get(item["kind"], item["kind"]),
            "text": item["text"], "source": item["source"], "page": item["page"], "step": item["step"],
            "used": item["used"], "pinned": item["pinned"], "created": item["created"], "last": item["last"],
            "shared": item["space_id"] is None}


#true when an item matches a search in its text or its kind label
def matches(item, query):
    low = query.lower()
    return low in item["text"].lower() or low in kindLabels.get(item["kind"], "").lower()


#the space of a request or the 404 answer
def spaceOr404(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return ctx, spaceId, missingSpace()
    return ctx, spaceId, None


#the memory a module sees, searched by text or kind, with the read only lines from My learning
async def listMemory(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    query, problem = readQuery(request, listSchema)
    if problem is not None:
        return problem
    store = MemoryStore(ctx.db)
    everything = store.listed(spaceId)
    items = []
    for item in everything:
        if not query["q"] or matches(item, query["q"]):
            items.append(publicItem(item))
    return JSONResponse({"items": items, "count": len(store.items(spaceId)), "matches": len(items), "cap": memMax,
                         "learner": store.learnerLines(spaceId)})


#add a memory from the form of the Memory view
async def addMemory(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, addSchema)
    if problem is not None:
        return problem
    item, added = MemoryStore(ctx.db).add(spaceId, {"kind": body["kind"], "text": body["text"], "source": "user",
                                                    "page": body["page"], "step": body["step"]})
    if item is None:
        return httpError(422, "Nothing could be saved: the text was empty or held a quiz answer.")
    return JSONResponse({"item": publicItem(item), "added": added})


#edit the text or the pin of a memory
async def changeMemory(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, changeSchema)
    if problem is not None:
        return problem
    item = MemoryStore(ctx.db).update(spaceId, request.path_params["memId"], body["text"], body["pinned"])
    if item is None:
        return httpError(404, "Memory not found")
    return JSONResponse({"item": publicItem(item)})


#delete one memory
async def deleteMemory(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    if not MemoryStore(ctx.db).delete(spaceId, request.path_params["memId"]):
        return httpError(404, "Memory not found")
    return JSONResponse({"ok": True})


#forget everything this module sees, the interface asks first
async def forgetMemory(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    count = MemoryStore(ctx.db).forget(spaceId)
    return JSONResponse({"ok": True, "deleted": count})


#the memory as a json file
async def exportMemory(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    items = []
    for item in MemoryStore(ctx.db).listed(spaceId):
        items.append(publicItem(item))
    body = json.dumps({"v": 1, "items": items}, indent=2, ensure_ascii=False)
    headers = {"Content-Disposition": 'attachment; filename="tutor-memory.json"'}
    return Response(body, media_type="application/json", headers=headers)


#Remember this under an answer, it becomes a helpful answer of its step
async def rememberMessage(request):
    ctx, spaceId, problem = spaceOr404(request)
    if problem is not None:
        return problem
    body, problem = await readJson(request, rememberSchema)
    if problem is not None:
        return problem
    item = rememberAnswer(ctx, spaceId, body["message_id"], "user")
    if item is None:
        return httpError(404, "Nothing to remember for this message")
    return JSONResponse({"item": publicItem(item)})


routes = [
    Route("/api/spaces/{spaceId}/tutor/memory", listMemory, methods=["GET"]),
    Route("/api/spaces/{spaceId}/tutor/memory", addMemory, methods=["POST"]),
    Route("/api/spaces/{spaceId}/tutor/memory/forget", forgetMemory, methods=["POST"]),
    Route("/api/spaces/{spaceId}/tutor/memory/export", exportMemory, methods=["GET"]),
    Route("/api/spaces/{spaceId}/tutor/memory/{memId}", changeMemory, methods=["PATCH"]),
    Route("/api/spaces/{spaceId}/tutor/memory/{memId}", deleteMemory, methods=["DELETE"]),
    Route("/api/spaces/{spaceId}/tutor/remember", rememberMessage, methods=["POST"]),
]
