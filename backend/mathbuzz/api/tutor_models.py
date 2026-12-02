#the tutor model picker, the Models scoreboard, adjustments, Compare, Draw it and the quick actions
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..tutor import Tutor
from ..tutor.adapt import AdaptStore
from ..tutor.compare import Compare
from ..tutor.drawit import drawFailed
from ..tutor.drawit import drawFor
from ..tutor.models import autoLine
from ..tutor.models import chatModels
from ..tutor.models import displayName
from ..tutor.models import modelCard
from ..tutor.models import pickAuto
from ..tutor.prep import answerModel
from ..tutor.quick import publicChips
from ..tutor.ratings import RatingStore
from .http import httpError
from .http import readJson
from .http import readQuery
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace
from .shared import nullable
from .shared import streamEvents

modelText = {"type": "string", "maxLength": 200}
boardQuerySchema = {
    "type": "object",
    "properties": {"model": {"type": "string", "maxLength": 200, "default": ""}},
}
resetSchema = {"type": "object", "properties": {"model": modelText}, "required": ["model"]}
voteSchema = {
    "type": "object",
    "properties": {"vote": {"type": "string", "enum": ["A", "B", "both", "neither"]}},
    "required": ["vote"],
}
compareSchema = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "minLength": 1, "maxLength": 8000},
        "mode": {"type": "string", "enum": ["guide", "explain", "quiz"], "default": "guide"},
        "concept_id": nullable({"type": "string"}),
        "context": nullable({"type": "string", "maxLength": 4000}),
        "strategy": nullable({"type": "string", "maxLength": 40}),
        "model": nullable(modelText),
        "chip": nullable({"type": "string", "maxLength": 80}),
        "page": {"type": "string", "maxLength": 120, "default": ""},
        "step": {"type": "string", "maxLength": 120, "default": ""},
    },
    "required": ["text"],
}
drawSchemaIn = {
    "type": "object",
    "properties": {
        "focus": {"type": "string", "maxLength": 1200, "default": ""},
        "context": nullable({"type": "string", "maxLength": 4000}),
        "model": nullable(modelText),
        "page": {"type": "string", "maxLength": 120, "default": ""},
        "step": {"type": "string", "maxLength": 120, "default": ""},
    },
}


#the installed chat models for the picker, the default and the model Auto uses now
async def listModels(request):
    ctx = ctxOf(request)
    cards = []
    ids = []
    for info in chatModels(ctx.router):
        cards.append(modelCard(info))
        ids.append(info.name)
    board = RatingStore(ctx.db).board(ids)
    default = ctx.router.modelFor("tutor")
    auto = pickAuto(board, ids, default)
    return JSONResponse({"models": cards, "default": default, "auto": auto, "auto_name": displayName(auto or ""),
                         "compare_ok": len(ids) >= 2})


#one row of the Models table
def boardRow(stats, modelId, inUse, autoId, pinned):
    return {"id": modelId, "name": displayName(modelId), "in_use": modelId == inUse,
            "auto_pick": modelId == autoId and not pinned, "up": stats["up"], "n": stats["n"],
            "rate": stats["rate"], "games": stats["games"], "win_rate": stats["winRate"], "elo": stats["elo"],
            "speed": stats["speed"], "score": stats["score"], "ratings": stats["ratings"]}


#the Models view, the scoreboard of the installed models, the Auto line and the automatic adjustments
async def board(request):
    ctx = ctxOf(request)
    query, problem = readQuery(request, boardQuerySchema)
    if problem is not None:
        return problem
    ids = []
    for info in chatModels(ctx.router):
        ids.append(info.name)
    pinned = query["model"]
    if pinned not in ids:
        pinned = ""
    found = RatingStore(ctx.db).board(ids)
    auto = pickAuto(found, ids, ctx.router.modelFor("tutor"))
    inUse = pinned or auto
    rows = []
    for modelId in found["order"]:
        if modelId in ids:
            rows.append(boardRow(found["models"][modelId], modelId, inUse, auto, pinned))
    adjustments = []
    for item in AdaptStore(ctx.db).allRules():
        if item["model"] in ids:
            item["name"] = displayName(item["model"])
            adjustments.append(item)
    return JSONResponse({"models": rows, "auto": auto, "in_use": inUse, "auto_line": autoLine(found, auto, pinned),
                         "adjustments": adjustments})


#forget the automatic adjustments of one model
async def resetAdapt(request):
    body, problem = await readJson(request, resetSchema)
    if problem is not None:
        return problem
    AdaptStore(ctxOf(request).db).reset(body["model"])
    return JSONResponse({"ok": True})


#the quick action chips of a module
async def quickActions(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    return JSONResponse({"chips": publicChips(ctx.db, spaceId)})


#one question to two models, the answers stream back as A and B without the model names
async def compare(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, compareSchema)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    runner = Compare(Tutor(ctx))
    events = runner.run(spaceId, body["text"].strip(), body["mode"], body["concept_id"], body["context"],
                        body["strategy"], body["model"], body["chip"], body["page"], body["step"])
    return streamEvents(events)


#the vote of a Compare, answers with the model names
async def vote(request):
    body, problem = await readJson(request, voteSchema)
    if problem is not None:
        return problem
    runner = Compare(Tutor(ctxOf(request)))
    result, problem = runner.vote(request.path_params["compareId"], body["vote"])
    if result is None:
        status = 404
        if problem == "This Compare already has a vote":
            status = 409
        return httpError(status, problem)
    return JSONResponse(result)


#Draw it, one chart about the step or the question, validated on the server
async def draw(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, drawSchemaIn)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    tutor = Tutor(ctx)
    model = answerModel(ctx, body["model"])
    result, problem = await drawFor(ctx, tutor.store, spaceId, body["focus"], body["context"], model, body["page"],
                                    body["step"])
    if result is None:
        status = 503
        if problem == drawFailed:
            status = 422
        return httpError(status, problem)
    return JSONResponse(result)


routes = [
    Route("/api/tutor/models", listModels, methods=["GET"]),
    Route("/api/tutor/board", board, methods=["GET"]),
    Route("/api/tutor/adapt/reset", resetAdapt, methods=["POST"]),
    Route("/api/tutor/compare/{compareId}/vote", vote, methods=["POST"]),
    Route("/api/spaces/{spaceId}/tutor/quick", quickActions, methods=["GET"]),
    Route("/api/spaces/{spaceId}/tutor/compare", compare, methods=["POST"]),
    Route("/api/spaces/{spaceId}/tutor/draw", draw, methods=["POST"]),
]
