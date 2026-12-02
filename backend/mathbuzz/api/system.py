#what the app can do right now, the models, the file types and the voices
from starlette.responses import JSONResponse
from starlette.routing import Route

from .. import voice as voiceModule
from ..ai.catalog import recommendedPulls
from ..ingest.units import allowedExt
from ..voices import api as voicesApi
from .shared import ctxOf


#the voice status and the voices listing for the system page
def voiceInfo(request):
    ctx = ctxOf(request)
    info = dict(voiceModule.voiceStatus(ctx.settings.dataDir))
    info.update(voicesApi.voicesListing(request))
    return info


#the state of the models and the app settings the interface needs
def systemInfo(request):
    ctx = ctxOf(request)
    router = ctx.router
    roles = {}
    for name in router.roles:
        roles[name] = {"model": router.roles[name].model, "reason": router.roles[name].reason}
    exercises = {"mode": "review", "detail": "not started"}
    if ctx.sandbox:
        exercises = ctx.sandbox.status()
    return {"status": router.status, "detail": router.statusDetail, "provider": ctx.settings.provider,
            "roles": roles, "installed": router.installed, "recommended": recommendedPulls,
            "fake": ctx.settings.fakeLlm, "accepts": sorted(allowedExt), "max_upload_mb": ctx.settings.maxUploadMb,
            "exercises": exercises, "voice": voiceInfo(request)}


#the models, the file types and the voices
async def getSystem(request):
    return JSONResponse(systemInfo(request))


#ask the runtime again which models are installed
async def refreshSystem(request):
    await ctxOf(request).router.refresh()
    return JSONResponse(systemInfo(request))


routes = [
    Route("/api/system", getSystem, methods=["GET"]),
    Route("/api/system/refresh", refreshSystem, methods=["POST"]),
]
