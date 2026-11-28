#the install api, the catalogue with status, start, job progress and cancel
import asyncio

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..install.service import buildManager
from ..install.service import listing
from ..install.service import single
from ..install.precheck import measureSpeed
from ..install.precheck import readBattery
from .http import httpError
from .http import readJson

startSchema = {
    "type": "object",
    "properties": {"ids": {"type": "array", "items": {"type": "string", "pattern": "^[a-z]+:[A-Za-z0-9._:/-]{1,80}$"},
                           "minItems": 1, "maxItems": 40}},
    "required": ["ids"],
}


#the manager of this app, made on first use from the settings, tests can put their own on app.state.installs
def installManager(request):
    state = request.app.state
    work = getattr(state, "installs", None)
    if work is None:
        settings = state.ctx.settings
        work = buildManager(settings.dataDir, settings.ollamaUrl)
        state.installs = work
    return work


#every installable component with its status and what Install does on this machine
async def listInstall(request):
    return JSONResponse(await listing(installManager(request)))


#one component, the install button reads it
async def getComponent(request):
    found = await single(installManager(request), request.path_params["componentId"])
    if found is None:
        return httpError(404, "Unknown component")
    return JSONResponse(found)


#start installing components, a repeated click gets the job that already runs
async def startInstall(request):
    body, problem = await readJson(request, startSchema)
    if problem is not None:
        return problem
    work = installManager(request)
    try:
        job = work.start(body["ids"])
    except KeyError as e:
        return httpError(404, f"Unknown component {e.args[0]}")
    return JSONResponse(job)


#progress of one job
async def getInstallJob(request):
    job = installManager(request).get(request.path_params["jobId"])
    if job is None:
        return httpError(404, "Job not found")
    return JSONResponse(job)


#stop a job, a model pull or a download continues later where it stopped
async def cancelInstallJob(request):
    job = installManager(request).cancel(request.path_params["jobId"])
    if job is None:
        return httpError(404, "Job not found")
    return JSONResponse(job)


#the internet speed and the battery before a download, for the time and power estimate
async def precheck(request):
    speed = await measureSpeed()
    battery = await asyncio.to_thread(readBattery)
    return JSONResponse({"mbps": speed, "battery": battery})


routes = [
    Route("/api/install", listInstall, methods=["GET"]),
    Route("/api/install/components/{componentId:path}", getComponent, methods=["GET"]),
    Route("/api/install/start", startInstall, methods=["POST"]),
    Route("/api/install/precheck", precheck, methods=["GET"]),
    Route("/api/install/jobs/{jobId}", getInstallJob, methods=["GET"]),
    Route("/api/install/jobs/{jobId}/cancel", cancelInstallJob, methods=["POST"]),
]
