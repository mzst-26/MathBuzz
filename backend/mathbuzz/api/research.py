#http api of research, the web setting, finding sources for a module and answering the questions
import json

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..research.allow import loadSites
from ..research.gather import gather
from ..research.gather import lastResult
from ..research.settings import loadResearchSettings
from ..research.settings import saveResearchSettings
from ..research.store import storeText
from .http import httpError
from .http import readJson
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace

settingsSchema = {
    "type": "object",
    "properties": {"webEnabled": {"type": "boolean"}},
    "required": ["webEnabled"],
    "additionalProperties": False,
}
findSchema = {
    "type": "object",
    "properties": {"request": {"type": "string", "maxLength": 2000, "default": ""}},
    "default": {},
}
contextSchema = {
    "type": "object",
    "properties": {
        "request": {"type": "string", "maxLength": 2000, "default": ""},
        "answers": {
            "type": "array",
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {"question": {"type": "string", "maxLength": 300},
                               "answer": {"type": "string", "maxLength": 4000}},
                "required": ["question", "answer"],
            },
        },
    },
    "required": ["answers"],
}


#the settings with the trusted sites, so the interface can say where the app may read
def settingsPublic(ctx):
    data = loadResearchSettings(ctx.db)
    sites = []
    for site in loadSites():
        sites.append({"domain": site["domain"], "name": site.get("name", site["domain"]),
                      "label": site.get("label", "")})
    data["sites"] = sites
    return data


#the learner level and the request of a space, the request defaults to its goal or title
def spaceRequest(space, request):
    if request.strip():
        return request.strip()
    return (space["goal"] or space["title"] or "").strip()


#the preferences a space keeps
def spacePrefs(space):
    profile = json.loads(space["profile_json"] or "{}")
    return {"level": profile.get("level", "")}


#the settings
async def getSettings(request):
    return JSONResponse(settingsPublic(ctxOf(request)))


#change the settings
async def putSettings(request):
    body, problem = await readJson(request, settingsSchema)
    if problem is not None:
        return problem
    ctx = ctxOf(request)
    saveResearchSettings(ctx.db, body)
    return JSONResponse(settingsPublic(ctx))


#the last research result of a space
async def getResearch(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    return JSONResponse({"result": lastResult(ctx.db, spaceId)})


#find sources for a space or module now
async def findSources(request):
    body, problem = await readJson(request, findSchema)
    if problem is not None:
        return problem
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    space = findSpace(ctx, spaceId)
    if space is None:
        return missingSpace()
    text = spaceRequest(space, body.get("request", ""))
    if not text:
        return httpError(422, "Say what to find sources for.")
    result = await gather(ctx, spaceId, text, spacePrefs(space))
    return JSONResponse({"result": result})


#the learner answers the questions, the answers become a document of their own and the search runs again
async def answerQuestions(request):
    body, problem = await readJson(request, contextSchema)
    if problem is not None:
        return problem
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    space = findSpace(ctx, spaceId)
    if space is None:
        return missingSpace()
    parts = []
    for item in body["answers"]:
        if item["answer"].strip():
            parts.append(f"{item['question']}\n\n{item['answer'].strip()}")
    if not parts:
        return httpError(422, "Write at least one answer.")
    details = {"kind": "learner", "url": "", "trust": "established", "label": "Your own words"}
    await storeText(ctx, spaceId, "Your context", "\n\n".join(parts), details)
    text = spaceRequest(space, body.get("request", ""))
    result = await gather(ctx, spaceId, text, spacePrefs(space))
    return JSONResponse({"result": result})


routes = [
    Route("/api/research/settings", getSettings, methods=["GET"]),
    Route("/api/research/settings", putSettings, methods=["PUT"]),
    Route("/api/spaces/{spaceId}/research", getResearch, methods=["GET"]),
    Route("/api/spaces/{spaceId}/research/find", findSources, methods=["POST"]),
    Route("/api/spaces/{spaceId}/research/context", answerQuestions, methods=["POST"]),
]
