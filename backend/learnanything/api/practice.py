#questions and answers, hints, self grading, explaining back and the progress of the student
import time

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..ai.errors import AIUnavailable
from ..core.coord import activity
from ..orchestrator.learner import Learner
from ..orchestrator.learner import dueReviews
from ..orchestrator.practice import AlreadyAnswered
from ..orchestrator.practice import Practice
from .http import httpError
from .http import readJson
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace
from .shared import nullable

questionsSchema = {
    "type": "object",
    "properties": {
        "purpose": {"type": "string", "enum": ["practice", "review", "probe", "remediate"], "default": "practice"},
        "n": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
        "probe_for": nullable({"type": "string"}),
    },
}
answerSchema = {
    "type": "object",
    "properties": {
        "response": {"type": "string", "maxLength": 8000},
        "confidence": nullable({"type": "integer", "minimum": 1, "maximum": 3}),
        "hints_used": {"type": "integer", "minimum": 0, "maximum": 5, "default": 0},
        "elapsed_ms": nullable({"type": "integer", "minimum": 0}),
    },
    "required": ["response"],
}
selfGradeSchema = {
    "type": "object",
    "properties": {"level": {"type": "string", "enum": ["correct", "partial", "incorrect"]}},
    "required": ["level"],
}
explainSchema = {
    "type": "object",
    "properties": {"explanation": {"type": "string", "minLength": 1, "maxLength": 4000}},
    "required": ["explanation"],
}


#new questions for a concept
async def makeQuestions(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, questionsSchema)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    try:
        found = await Practice(ctx).generate(spaceId, request.path_params["conceptId"], body["purpose"], body["n"],
                                             body["probe_for"])
    except KeyError:
        return httpError(404, "Concept not found")
    except AIUnavailable as error:
        return httpError(503, str(error))
    return JSONResponse(found)


#grade an answer
async def answerQuestion(request):
    ctx = ctxOf(request)
    body, problem = await readJson(request, answerSchema)
    if problem is not None:
        return problem
    #an answer is student activity, so the background improver waits
    activity.touch("answer")
    try:
        result = await Practice(ctx).answer(request.path_params["questionId"], body["response"], body["confidence"],
                                            body["hints_used"], body["elapsed_ms"])
    except KeyError:
        return httpError(404, "Question not found")
    except AlreadyAnswered:
        return httpError(409, "This question has already been answered.")
    return JSONResponse(result)


#the hint of a question
async def questionHint(request):
    try:
        hint = Practice(ctxOf(request)).hint(request.path_params["questionId"])
    except KeyError:
        return httpError(404, "Question not found")
    return JSONResponse({"hint": hint})


#the student judges an answer the grader was unsure about
async def selfGrade(request):
    body, problem = await readJson(request, selfGradeSchema)
    if problem is not None:
        return problem
    try:
        result = Practice(ctxOf(request)).selfGrade(request.path_params["attemptId"], body["level"])
    except KeyError:
        return httpError(404, "Attempt not found")
    except AlreadyAnswered:
        return httpError(409, "This answer has already been graded.")
    return JSONResponse(result)


#the student explains an answer back, feedback only
async def explainBack(request):
    body, problem = await readJson(request, explainSchema)
    if problem is not None:
        return problem
    try:
        result = await Practice(ctxOf(request)).explainBack(request.path_params["questionId"], body["explanation"])
    except KeyError:
        return httpError(404, "Question not found")
    return JSONResponse(result)


#accuracy per confidence level
def calibration(attempts):
    found = {}
    for level in (1, 2, 3):
        scores = []
        for attempt in attempts:
            if attempt["confidence"] == level:
                scores.append(attempt["score"])
        accuracy = None
        if scores:
            accuracy = round(sum(scores) / len(scores), 3)
        found[str(level)] = {"n": len(scores), "accuracy": accuracy}
    return found


#the sort key of an activity day
def dayKey(item):
    return item["day"]


#answers and accuracy of the last thirty days
def activityDays(attempts):
    days = {}
    for attempt in attempts:
        day = time.strftime("%Y-%m-%d", time.localtime(attempt["created_at"]))
        item = days.setdefault(day, {"day": day, "answers": 0, "score": 0.0})
        item["answers"] += 1
        item["score"] += attempt["score"]
    found = []
    for item in sorted(days.values(), key=dayKey):
        found.append({"day": item["day"], "answers": item["answers"],
                      "accuracy": round(item["score"] / item["answers"], 3)})
    return found[-30:]


#the sort key of a concept state by due time
def dueKey(state):
    return state.dueAt or 0


#how the student is doing, counts, accuracy, calibration, activity, wrong beliefs and reviews
async def progress(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    learner = Learner(ctx.db)
    states = learner.states(spaceId)
    counts = {}
    for state in states:
        counts[state.state] = counts.get(state.state, 0) + 1
    sql = "SELECT score, confidence, created_at FROM attempts WHERE space_id=? ORDER BY created_at"
    attempts = ctx.db.all(sql, (spaceId,))
    sql = ("SELECT m.id, m.description, m.status, m.count, c.name AS concept FROM misconceptions m "
           "LEFT JOIN concepts c ON c.id=m.concept_id WHERE m.space_id=? AND m.status IN ('active','resolved') "
           "ORDER BY m.status, m.count DESC")
    misconceptions = ctx.db.all(sql, (spaceId,))
    strategies = {}
    stats = learner.strategyStats(spaceId)
    for name in stats:
        alpha, beta = stats[name]
        strategies[name] = {"alpha": alpha, "beta": beta, "mean": round(alpha / (alpha + beta), 3)}
    accuracy = None
    if attempts:
        total = 0.0
        for attempt in attempts:
            total += attempt["score"]
        accuracy = round(total / len(attempts), 3)
    upcoming = []
    for state in states:
        if state.state == "mastered" and state.dueAt:
            upcoming.append(state)
    upcoming.sort(key=dueKey)
    due = []
    for state in dueReviews(states):
        due.append(state.public())
    soon = []
    for state in upcoming[:8]:
        soon.append({"id": state.id, "name": state.name, "due_at": state.dueAt,
                     "retrievability": state.retrievability})
    concepts = []
    for state in states:
        concepts.append(state.public())
    return JSONResponse({
        "counts": counts, "total": len(states), "answers": len(attempts), "accuracy": accuracy,
        "calibration": calibration(attempts), "activity": activityDays(attempts), "misconceptions": misconceptions,
        "strategies": strategies, "due": due, "upcoming": soon, "concepts": concepts,
    })


routes = [
    Route("/api/spaces/{spaceId}/concepts/{conceptId}/questions", makeQuestions, methods=["POST"]),
    Route("/api/questions/{questionId}/answer", answerQuestion, methods=["POST"]),
    Route("/api/questions/{questionId}/hint", questionHint, methods=["GET"]),
    Route("/api/attempts/{attemptId}/self-grade", selfGrade, methods=["POST"]),
    Route("/api/questions/{questionId}/explain", explainBack, methods=["POST"]),
    Route("/api/spaces/{spaceId}/progress", progress, methods=["GET"]),
]
