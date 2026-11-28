#the tools api, the catalogue, runs and jobs, suggestions and the artefact files
from starlette.responses import FileResponse
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..assistants.prompting import toolProfile
from ..tools.service import toolService
from .http import httpError
from .http import readJson
from .http import readQuery

idText = {"type": "string", "pattern": "^[a-z][a-zA-Z0-9]{1,40}$"}
catalogueQuerySchema = {"type": "object", "properties": {"refresh": {"type": "boolean", "default": False}}}
runSchema = {
    "type": "object",
    "properties": {
        "tool": idText,
        "action": idText,
        "template": {"anyOf": [{"type": "string", "pattern": "^[a-z][a-zA-Z0-9]{1,40}$"}, {"type": "null"}],
                     "default": None},
        "params": {"type": "object", "default": {}},
        "moduleId": {"type": "string", "maxLength": 64, "default": ""},
        "quality": {"type": "string", "enum": ["preview", "final"], "default": "preview"},
        "wait": {"type": "boolean", "default": False},
    },
    "required": ["tool", "action"],
}
suggestSchema = {
    "type": "object",
    "properties": {
        "request": {"type": "string", "minLength": 1, "maxLength": 2000},
        "moduleId": {"type": "string", "maxLength": 64, "default": ""},
        "subject": {"type": "string", "maxLength": 200, "default": ""},
        "output": {"type": "string", "enum": ["", "image", "video", "3d", "diagram", "check", "run", "plot"],
                   "default": ""},
        "profile": {"anyOf": [{"type": "object"}, {"type": "null"}], "default": None},
    },
    "required": ["request"],
}
#files from tools are only ever shown, never run, so they get a policy that blocks scripts
artifactPolicy = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox"


#the tool catalogue for the tools panel, refresh=true checks the installed tools again
async def listTools(request):
    query, problem = readQuery(request, catalogueQuerySchema)
    if problem is not None:
        return problem
    service = toolService(request.app.state.ctx)
    info = await service.info(refresh=query["refresh"])
    return JSONResponse(info)


#the public form of a job, the http status of a refusal is not part of it
def jobPublic(job):
    public = dict(job)
    public.pop("httpStatus", None)
    return public


#check and queue one tool call, fast tools are done when this answers
async def runTool(request):
    body, problem = await readJson(request, runSchema)
    if problem is not None:
        return problem
    service = toolService(request.app.state.ctx)
    wait = None
    if body["wait"]:
        wait = True
    job = await service.run(body["tool"], body["action"], body["template"], body["params"], quality=body["quality"],
                            wait=wait)
    if job["status"] == "rejected":
        return httpError(job["httpStatus"], job["error"])
    return JSONResponse(jobPublic(job))


#one job
async def getJob(request):
    service = toolService(request.app.state.ctx)
    job = service.job(request.path_params["jobId"])
    if job is None:
        return httpError(404, "Job not found")
    return JSONResponse(jobPublic(job))


#pick a tool and plan its params for a request, nothing runs until the student confirms
async def suggestTool(request):
    body, problem = await readJson(request, suggestSchema)
    if problem is not None:
        return problem
    service = toolService(request.app.state.ctx)
    context = {"moduleId": body["moduleId"], "subject": body["subject"]}
    if body["output"]:
        context["output"] = body["output"]
    profile = body["profile"]
    #with no profile sent the module assistant picks the preferred tools and the subject
    if profile is None and body["moduleId"]:
        ctx = request.app.state.ctx
        profile = toolProfile(ctx.db, body["moduleId"], "tutor")
        if profile is not None and not context["subject"]:
            context["subject"] = profile["subject"]
    result = await service.suggest(body["request"], profile, context)
    return JSONResponse(result)


#one file of an artefact, only files listed in its manifest, with the right type and no script
async def getArtifact(request):
    service = toolService(request.app.state.ctx)
    hashText = request.path_params["hash"]
    name = request.path_params["file"]
    path = service.store.filePath(hashText, name)
    if path is None:
        return httpError(404, "Not found")
    manifest = service.store.manifest(hashText)
    mime = "application/octet-stream"
    for item in manifest["files"]:
        if item["name"] == name:
            mime = item["mime"]
    headers = {"Content-Security-Policy": artifactPolicy, "Cache-Control": "private, max-age=31536000, immutable",
               "Content-Disposition": f'inline; filename="{name}"', "Cross-Origin-Resource-Policy": "same-origin",
               "X-Content-Type-Options": "nosniff"}
    return FileResponse(path, media_type=mime, headers=headers)


routes = [
    Route("/api/tools", listTools, methods=["GET"]),
    Route("/api/tools/run", runTool, methods=["POST"]),
    Route("/api/tools/suggest", suggestTool, methods=["POST"]),
    Route("/api/tools/jobs/{jobId}", getJob, methods=["GET"]),
    Route("/api/artifacts/{hash}/{file}", getArtifact, methods=["GET"]),
]
