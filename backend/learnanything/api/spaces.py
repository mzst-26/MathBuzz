#learning spaces, list, create, rename, delete, export and the background jobs of a space
import json
import time

from starlette.responses import JSONResponse
from starlette.responses import Response
from starlette.routing import Route

from ..core.ids import newId
from ..core.ids import now
from ..ingest.pipeline import Ingestor
from .http import readJson
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace
from .shared import nullable
from .shared import spacePublic

spaceSchema = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "maxLength": 120, "default": "New space"},
        "goal": {"type": "string", "maxLength": 2000, "default": ""},
    },
}
spacePatchSchema = {
    "type": "object",
    "properties": {
        "title": nullable({"type": "string", "maxLength": 120}),
        "goal": nullable({"type": "string", "maxLength": 2000}),
        "level": nullable({"type": "string", "enum": ["beginner", "intermediate", "advanced", "unknown"]}),
    },
}
#the tables of a space export as (key, query)
exportQueries = [
    ("documents", "SELECT id, filename, kind, size, pages, title, summary, status, created_at FROM documents "
                  "WHERE space_id=?"),
    ("concepts", "SELECT id, key, name, summary, difficulty, importance, bloom, origin, status, position "
                 "FROM concepts WHERE space_id=?"),
    ("edges", "SELECT src, dst, kind, weight FROM concept_edges WHERE space_id=?"),
    ("mastery", "SELECT concept_id, theta, attempts, correct, streak, exposures, card_json, due_at FROM mastery "
                "WHERE space_id=?"),
    ("misconceptions", "SELECT * FROM misconceptions WHERE space_id=?"),
    ("messages", "SELECT role, kind, content, concept_id, created_at FROM messages WHERE space_id=? "
                 "ORDER BY created_at"),
    ("questions", "SELECT id, concept_id, qtype, prompt, data_json, bloom, difficulty FROM questions "
                  "WHERE space_id=?"),
    ("attempts", "SELECT question_id, concept_id, response, score, confidence, created_at FROM attempts "
                 "WHERE space_id=?"),
    ("strategies", "SELECT strategy, alpha, beta FROM strategy_stats WHERE space_id=?"),
    ("units", "SELECT id, position, title, short, kind, summary, status, studied, page_json FROM units "
              "WHERE space_id=? ORDER BY position"),
    ("goals", "SELECT id, title, kind, description, weight, due_at, status, unit_ids_json FROM goals "
              "WHERE space_id=?"),
    ("step_events", "SELECT unit_id, step_id, kind, value, text, verdict, created_at FROM step_events "
                    "WHERE space_id=?"),
    ("exercise_attempts", "SELECT exercise_id, code, passed, ran, score, created_at FROM exercise_attempts "
                          "WHERE space_id=?"),
]


#every space, the newest first
async def listSpaces(request):
    ctx = ctxOf(request)
    found = []
    for row in ctx.db.all("SELECT * FROM spaces ORDER BY updated_at DESC"):
        found.append(spacePublic(ctx, row))
    return JSONResponse(found)


#make a new space
async def createSpace(request):
    ctx = ctxOf(request)
    body, problem = await readJson(request, spaceSchema)
    if problem is not None:
        return problem
    spaceId = newId()
    sql = "INSERT INTO spaces(id, title, goal, created_at, updated_at) VALUES (?,?,?,?,?)"
    ctx.db.execute(sql, (spaceId, body["title"].strip() or "New space", body["goal"].strip(), now(), now()))
    return JSONResponse(spacePublic(ctx, findSpace(ctx, spaceId)))


#one space
async def getSpace(request):
    ctx = ctxOf(request)
    row = findSpace(ctx, request.path_params["spaceId"])
    if row is None:
        return missingSpace()
    return JSONResponse(spacePublic(ctx, row))


#rename a space, change its goal or the level of the student
async def patchSpace(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, spacePatchSchema)
    if problem is not None:
        return problem
    row = findSpace(ctx, spaceId)
    if row is None:
        return missingSpace()
    profile = json.loads(row["profile_json"] or "{}")
    if body["level"]:
        profile["level"] = body["level"]
    title = (body["title"] or "").strip() or row["title"]
    goal = row["goal"]
    if body["goal"] is not None:
        goal = body["goal"]
    sql = "UPDATE spaces SET title=?, goal=?, profile_json=?, updated_at=? WHERE id=?"
    ctx.db.execute(sql, (title, goal, json.dumps(profile), now(), spaceId))
    return JSONResponse(spacePublic(ctx, findSpace(ctx, spaceId)))


#delete a space with its files, its jobs stop
async def deleteSpace(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    sql = ("UPDATE jobs SET status='cancelled', updated_at=? WHERE space_id=? "
           "AND status IN ('queued','running')")
    ctx.db.execute(sql, (now(), spaceId))
    ingestor = Ingestor(ctx)
    for doc in ctx.db.all("SELECT * FROM documents WHERE space_id=?", (spaceId,)):
        ingestor.filePath(doc).unlink(missing_ok=True)
    ctx.db.execute("DELETE FROM spaces WHERE id=?", (spaceId,))
    ctx.db.execute("DELETE FROM events WHERE space_id=?", (spaceId,))
    ctx.retriever.vectors.invalidate(spaceId)
    return JSONResponse({"ok": True})


#everything the app knows about a space as a json file, the student owns the data
async def exportSpace(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    space = findSpace(ctx, spaceId)
    if space is None:
        return missingSpace()
    data = {"exported_at": time.time(), "space": space}
    for key, sql in exportQueries:
        data[key] = ctx.db.all(sql, (spaceId,))
    body = json.dumps(data, default=str, indent=1)
    safe = ""
    for char in space["title"]:
        if char.isalnum() or char in " -_":
            safe += char
    safe = safe[:40].strip() or "space"
    headers = {"Content-Disposition": f'attachment; filename="learn-anything-{safe}.json"'}
    return Response(body, media_type="application/json", headers=headers)


#the running and the recent jobs of a space
async def listJobs(request):
    ctx = ctxOf(request)
    sql = ("SELECT id, kind, ref_id, status, progress, message, error, updated_at FROM jobs "
           "WHERE space_id=? AND (status IN ('queued','running') OR updated_at > ?) ORDER BY created_at")
    return JSONResponse(ctx.db.all(sql, (request.path_params["spaceId"], time.time() - 30)))


routes = [
    Route("/api/spaces", listSpaces, methods=["GET"]),
    Route("/api/spaces", createSpace, methods=["POST"]),
    Route("/api/spaces/{spaceId}", getSpace, methods=["GET"]),
    Route("/api/spaces/{spaceId}", patchSpace, methods=["PATCH"]),
    Route("/api/spaces/{spaceId}", deleteSpace, methods=["DELETE"]),
    Route("/api/spaces/{spaceId}/export", exportSpace, methods=["GET"]),
    Route("/api/spaces/{spaceId}/jobs", listJobs, methods=["GET"]),
]
