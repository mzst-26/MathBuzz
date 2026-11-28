#the concept map, planning, editing the map and the wrong beliefs of the student
import json

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..core.ids import now
from ..orchestrator.curriculum import Curriculum
from ..orchestrator.learner import Learner
from ..tutor import Tutor
from .http import httpError
from .http import readJson
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace
from .shared import nullable

planSchema = {
    "type": "object",
    "properties": {"goal": nullable({"type": "string", "maxLength": 2000})},
}
conceptPatchSchema = {
    "type": "object",
    "properties": {
        "name": nullable({"type": "string", "maxLength": 120}),
        "summary": nullable({"type": "string", "maxLength": 600}),
        "importance": nullable({"type": "number", "minimum": 0, "maximum": 1}),
    },
}
mergeSchema = {
    "type": "object",
    "properties": {"keep": {"type": "string"}, "drop": {"type": "string"}},
    "required": ["keep", "drop"],
}
edgeSchema = {
    "type": "object",
    "properties": {
        "src": {"type": "string"},
        "dst": {"type": "string"},
        "present": {"type": "boolean", "default": True},
    },
    "required": ["src", "dst"],
}


#an active concept or None
def findConcept(ctx, conceptId):
    return ctx.db.one("SELECT * FROM concepts WHERE id=? AND status='active'", (conceptId,))


#the concept map of a space, with the edges, the wrong beliefs and the next step
async def conceptMap(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    states = Learner(ctx.db).states(spaceId)
    sql = "SELECT src, dst, weight FROM concept_edges WHERE space_id=? AND kind='prereq'"
    edges = ctx.db.all(sql, (spaceId,))
    sql = ("SELECT id, concept_id, description, status, count FROM misconceptions WHERE space_id=? "
           "AND status IN ('active','resolved') ORDER BY created_at DESC")
    misconceptions = ctx.db.all(sql, (spaceId,))
    sql = ("SELECT s.concept_id, COUNT(*) AS n FROM concept_sources s JOIN concepts c ON c.id=s.concept_id "
           "WHERE c.space_id=? GROUP BY s.concept_id")
    sourceCounts = {}
    for row in ctx.db.all(sql, (spaceId,)):
        sourceCounts[row["concept_id"]] = row["n"]
    concepts = []
    for state in states:
        item = state.public()
        item["sources"] = sourceCounts.get(state.id, 0)
        item["misconceptions"] = []
        for misconception in misconceptions:
            if misconception["concept_id"] == state.id:
                item["misconceptions"].append(misconception)
        concepts.append(item)
    return JSONResponse({"concepts": concepts, "edges": edges, "next": Curriculum(ctx).nextStep(spaceId)})


#start planning the concepts of a goal as a background job
async def planSpace(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, planSchema)
    if problem is not None:
        return problem
    space = findSpace(ctx, spaceId)
    if space is None:
        return missingSpace()
    goal = (body["goal"] or space["goal"] or space["title"]).strip()
    if body["goal"]:
        ctx.db.execute("UPDATE spaces SET goal=?, updated_at=? WHERE id=?", (goal, now(), spaceId))
    level = json.loads(space["profile_json"] or "{}").get("level", "unknown")
    jobId = Tutor(ctx).startPlan(spaceId, goal, level)
    return JSONResponse({"job_id": jobId})


#what the student should do next
async def nextStep(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    return JSONResponse(Curriculum(ctx).nextStep(spaceId))


#rename a concept or change its summary and importance
async def patchConcept(request):
    ctx = ctxOf(request)
    conceptId = request.path_params["conceptId"]
    body, problem = await readJson(request, conceptPatchSchema)
    if problem is not None:
        return problem
    concept = ctx.db.one("SELECT * FROM concepts WHERE id=?", (conceptId,))
    if not concept:
        return httpError(404, "Concept not found")
    summary = concept["summary"]
    if body["summary"] is not None:
        summary = body["summary"]
    importance = concept["importance"]
    if body["importance"] is not None:
        importance = body["importance"]
    ctx.db.execute("UPDATE concepts SET name=?, summary=?, importance=? WHERE id=?",
                   (body["name"] or concept["name"], summary, importance, conceptId))
    return JSONResponse({"ok": True})


#remove a concept from the map
async def deleteConcept(request):
    ctx = ctxOf(request)
    conceptId = request.path_params["conceptId"]
    if findConcept(ctx, conceptId) is None:
        return httpError(404, "Concept not found")
    Curriculum(ctx).removeConcept(conceptId)
    return JSONResponse({"ok": True})


#fold one concept into another of the same space
async def mergeConcepts(request):
    ctx = ctxOf(request)
    body, problem = await readJson(request, mergeSchema)
    if problem is not None:
        return problem
    keep = findConcept(ctx, body["keep"])
    if keep is None:
        return httpError(404, "Concept not found")
    drop = findConcept(ctx, body["drop"])
    if drop is None:
        return httpError(404, "Concept not found")
    if keep["space_id"] != drop["space_id"] or keep["id"] == drop["id"]:
        return httpError(400, "Only two different concepts from the same space can be merged.")
    Curriculum(ctx).mergeConcepts(body["keep"], body["drop"])
    return JSONResponse({"ok": True})


#add or remove a prerequisite edge
async def setEdge(request):
    ctx = ctxOf(request)
    body, problem = await readJson(request, edgeSchema)
    if problem is not None:
        return problem
    src = findConcept(ctx, body["src"])
    if src is None:
        return httpError(404, "Concept not found")
    dst = findConcept(ctx, body["dst"])
    if dst is None:
        return httpError(404, "Concept not found")
    if src["space_id"] != dst["space_id"]:
        return httpError(400, "Both concepts must be in the same space.")
    Curriculum(ctx).setPrerequisite(body["src"], body["dst"], body["present"])
    return JSONResponse({"ok": True})


#the student says a wrong belief is gone
async def resolveMisconception(request):
    ctx = ctxOf(request)
    sql = "UPDATE misconceptions SET status='resolved', resolved_at=? WHERE id=?"
    cursor = ctx.db.execute(sql, (now(), request.path_params["mid"]))
    if cursor.rowcount == 0:
        return httpError(404, "Misconception not found")
    return JSONResponse({"ok": True})


routes = [
    Route("/api/spaces/{spaceId}/map", conceptMap, methods=["GET"]),
    Route("/api/spaces/{spaceId}/plan", planSpace, methods=["POST"]),
    Route("/api/spaces/{spaceId}/next", nextStep, methods=["GET"]),
    Route("/api/concepts/merge", mergeConcepts, methods=["POST"]),
    Route("/api/concepts/{conceptId}", patchConcept, methods=["PATCH"]),
    Route("/api/concepts/{conceptId}", deleteConcept, methods=["DELETE"]),
    Route("/api/edges", setEdge, methods=["POST"]),
    Route("/api/misconceptions/{mid}/resolve", resolveMisconception, methods=["POST"]),
]
