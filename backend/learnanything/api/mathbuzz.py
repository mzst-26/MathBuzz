#mathbuzz routes, adaptive diagnostic, learning path, graded quizzes and hints
import asyncio

import json
import time

from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..mathbuzz import bkt, diagnostic, grade, hardware, hint, recommend, store
from .http import httpError, readJson

sessions = {}
langs = {"type": "string", "enum": ["en", "es"], "default": "en"}
startSchema = {"type": "object", "properties": {"goal": {"type": ["string", "null"]}, "lang": langs}}
answerSchema = {"type": "object", "properties": {"sessionId": {"type": "string"}, "questionId": {"type": "string"},
                                                  "answer": {"type": "string"}},
                "required": ["sessionId", "questionId", "answer"]}
checkSchema = {"type": "object", "properties": {"questionId": {"type": "string"}, "answer": {"type": "string"},
                                                "lang": langs},
               "required": ["questionId", "answer"]}
hintSchema = {"type": "object", "properties": {"questionId": {"type": "string"}, "answer": {"type": "string"},
                                                "lang": langs}, "required": ["questionId", "answer"]}
feedbackSchema = {"type": "object", "properties": {"questionId": {"type": "string"}, "hint": {"type": "string"},
                                                   "model": {"type": ["string", "null"]}, "helpful": {"type": "boolean"}},
                  "required": ["questionId", "hint", "helpful"]}


#point the store at the app data folder
def prep(request):
    ctx = getattr(request.app.state, "ctx", None)
    if ctx is not None and store.dataDir is None:
        store.setDataDir(ctx.settings.dataDir)


def lang(request):
    value = request.query_params.get("lang", "en")
    return value if value in ("en", "es") else "en"


def fullMastery(state):
    out = {s: bkt.prior for s in diagnostic.skillsById()}
    out.update(state.get("mastery", {}))
    return out


async def getSkills(request):
    code = lang(request)
    out = []
    for s in diagnostic.skillsById().values():
        out.append({"id": s["id"], "title": s["title"][code], "idea": s["idea"][code], "prereqs": s["prereqs"],
                    "widget": s["widget"],
                    "tasks": [{"text": t["text"][code], "target": t["target"]} for t in s["tasks"]]})
    return JSONResponse({"skills": out})


async def startDiagnostic(request):
    body, problem = await readJson(request, startSchema)
    if problem is not None:
        return problem
    body = body or {}
    goal = body.get("goal")
    if goal is not None and goal not in diagnostic.skillsById():
        return httpError(404, "Unknown skill")
    session = diagnostic.Diagnostic(goal, body.get("lang", "en"))
    question = session.nextQuestion()
    sessions[session.id] = session
    while len(sessions) > 50:
        sessions.pop(next(iter(sessions)))
    return JSONResponse({"sessionId": session.id, "question": diagnostic.publicQuestion(question, session.lang),
                         "progress": session.progress()})


async def answerDiagnostic(request):
    prep(request)
    body, problem = await readJson(request, answerSchema)
    if problem is not None:
        return problem
    session = sessions.get(body["sessionId"])
    if session is None:
        return httpError(404, "Unknown session")
    current = session.current
    if current is None or current["id"] != body["questionId"]:
        return httpError(409, "That is not the current question")
    correct = grade.isCorrect(body["answer"], current["answer"], current["kind"], form=current.get("form"))
    question = session.answer(current["id"], correct)
    out = {"correct": correct, "done": question is None, "progress": session.progress()}
    if question is not None:
        out["question"] = diagnostic.publicQuestion(question, session.lang)
    else:
        out["path"] = session.result()
        out["mastery"] = {k: round(v, 3) for k, v in session.mastery.items()}
        store.save({"mastery": session.mastery, "goal": session.goal, "direct": session.direct})
        sessions.pop(session.id, None)
    return JSONResponse(out)


async def getState(request):
    prep(request)
    state = store.load()
    if not state.get("mastery"):
        return JSONResponse({"path": [], "mastery": {}, "goal": state.get("goal")})
    mastery = fullMastery(state)
    return JSONResponse({"path": diagnostic.path(mastery, state.get("goal"), lang(request), state.get("direct")),
                         "mastery": mastery, "goal": state.get("goal")})


#the saved progress as a json download
#the fundamentals a module builds on that the learner has not shown yet
async def getRecommend(request):
    prep(request)
    moduleId = request.query_params.get("moduleId", "")
    if not moduleId:
        return httpError(422, "moduleId is required")
    return JSONResponse(recommend.recommend(request.app.state.ctx.db, moduleId, store.load()))


async def exportProgress(request):
    prep(request)
    body = json.dumps(store.load(), indent=2, ensure_ascii=False)
    headers = {"Content-Disposition": 'attachment; filename="mathbuzz-progress.json"'}
    return Response(body, media_type="application/json", headers=headers)


#delete the saved progress of this learner
async def deleteProgress(request):
    prep(request)
    store.remove()
    return JSONResponse({"ok": True})


async def getQuiz(request):
    skill = request.path_params["skillId"]
    skills = diagnostic.skillsById()
    if skill not in skills:
        return httpError(404, "Unknown skill")
    code = lang(request)
    pool = sorted(skills[skill]["questions"], key=lambda q: q["difficulty"])
    picks = pool[:1] + pool[len(pool) // 2:len(pool) // 2 + 1] + pool[-1:]
    picks = list({q["id"]: q for q in picks}.values())
    for q in pool:
        if len(picks) < 3 and q not in picks:
            picks.append(q)
    return JSONResponse({"questions": [diagnostic.publicQuestion(q, code) for q in picks[:3]]})


async def checkAnswer(request):
    prep(request)
    body, problem = await readJson(request, checkSchema)
    if problem is not None:
        return problem
    q = diagnostic.questionsById().get(body["questionId"])
    if q is None:
        return httpError(404, "Unknown question")
    correct = grade.isCorrect(body["answer"], q["answer"], q["kind"], form=q.get("form"))
    state = store.load()
    mastery = fullMastery(state)
    direct = state.setdefault("direct", {})
    bkt.observe(diagnostic.skillsById(), mastery, q["skill"], correct, q["kind"], direct)
    state["mastery"] = mastery
    store.save(state)
    out = {"correct": correct, "mastery": mastery, "path": diagnostic.path(mastery, state.get("goal"), direct=direct)}
    if correct:
        out["steps"] = q["steps"][body.get("lang", "en")]
    return JSONResponse(out)


async def postHint(request):
    body, problem = await readJson(request, hintSchema)
    if problem is not None:
        return problem
    q = diagnostic.questionsById().get(body["questionId"])
    if q is None:
        return httpError(404, "Unknown question")
    result = await asyncio.to_thread(hint.makeHint, q, body["answer"], body.get("lang", "en"))
    return JSONResponse(result)


async def postHintFeedback(request):
    prep(request)
    body, problem = await readJson(request, feedbackSchema)
    if problem is not None:
        return problem
    if body["questionId"] not in diagnostic.questionsById():
        return httpError(404, "Unknown question")
    store.addFeedback({"questionId": body["questionId"], "hint": body["hint"][:500], "model": body.get("model"),
                       "helpful": body["helpful"], "at": int(time.time())})
    return JSONResponse({"ok": True})


async def getAnswer(request):
    q = diagnostic.questionsById().get(request.path_params["questionId"])
    if q is None:
        return httpError(404, "Unknown question")
    return JSONResponse({"answer": q["answer"], "steps": q["steps"][lang(request)]})


async def getHardware(request):
    return JSONResponse(await asyncio.to_thread(hardware.report))


routes = [
    Route("/api/mathbuzz/hardware", getHardware, methods=["GET"]),
    Route("/api/mathbuzz/skills", getSkills, methods=["GET"]),
    Route("/api/mathbuzz/diagnostic/start", startDiagnostic, methods=["POST"]),
    Route("/api/mathbuzz/diagnostic/answer", answerDiagnostic, methods=["POST"]),
    Route("/api/mathbuzz/state", getState, methods=["GET"]),
    Route("/api/mathbuzz/state", deleteProgress, methods=["DELETE"]),
    Route("/api/mathbuzz/recommend", getRecommend, methods=["GET"]),
    Route("/api/mathbuzz/export", exportProgress, methods=["GET"]),
    Route("/api/mathbuzz/quiz/{skillId}", getQuiz, methods=["GET"]),
    Route("/api/mathbuzz/check", checkAnswer, methods=["POST"]),
    Route("/api/mathbuzz/hint", postHint, methods=["POST"]),
    Route("/api/mathbuzz/hint/feedback", postHintFeedback, methods=["POST"]),
    Route("/api/mathbuzz/answer/{questionId}", getAnswer, methods=["GET"]),
]
