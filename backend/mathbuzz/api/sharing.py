#http api of course sharing, export a download, inspect an upload, import, and the optional local network link
import os
import secrets
import time
from pathlib import Path

from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..sharing import ShareError
from ..sharing import exportCourse
from ..sharing import importCourse
from ..sharing import inspectPackage
from ..sharing.common import limits
from ..sharing.lan import LanShare
from .http import httpError
from .http import readJson
from .http import readQuery
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace

chunkSize = 1024 * 1024
#uploaded packages wait this long for the import call
keepSeconds = 3600
uploadPattern = "^[0-9a-f]{32}$"
partialQuery = {"type": "object", "properties": {"partial": {"type": "boolean", "default": False}}}
importSchema = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "uploadId": {"type": "string", "pattern": uploadPattern},
        "mode": {"type": "string", "maxLength": 100},
        "confirm": {"type": "boolean", "default": False},
    },
    "required": ["uploadId", "mode"],
}
lanSchema = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "enable": {"type": "boolean", "default": False},
        "partial": {"type": "boolean", "default": False},
    },
    "default": {},
}


#the error answer of a sharing error, with the list of problems when there is one
def shareError(error):
    body = {"detail": error.message}
    if error.problems:
        body["problems"] = error.problems
    return JSONResponse(body, status_code=error.status)


#the folder where uploaded packages wait, old files are removed
def uploadFolder(ctx):
    folder = Path(ctx.settings.dataDir) / "imports"
    folder.mkdir(parents=True, exist_ok=True)
    limit = time.time() - keepSeconds
    for item in folder.iterdir():
        if item.stat().st_mtime < limit:
            item.unlink(missing_ok=True)
    return folder


#the link manager of this app, made on first use
def lanOf(request):
    state = request.app.state
    lan = getattr(state, "lan", None)
    if lan is None:
        lan = LanShare()
        state.lan = lan
    return lan


#export a course and answer with the package as a download, the file is removed after it was sent
async def exportRoute(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    query, problem = readQuery(request, partialQuery)
    if problem is not None:
        return problem
    try:
        path = await run_in_threadpool(exportCourse, ctx.db, ctx.settings.dataDir, spaceId, query["partial"])
    except ShareError as error:
        return shareError(error)
    name = os.path.basename(path)
    headers = {"Cache-Control": "no-store"}
    task = BackgroundTask(os.unlink, path)
    return FileResponse(path, media_type="application/zip", filename=name, headers=headers, background=task)


#save an uploaded package, check it and answer with a preview or the errors
async def inspectRoute(request):
    ctx = ctxOf(request)
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "filename"):
        return httpError(422, "Choose a course package file (.mbcourse)")
    uploadId = secrets.token_hex(16)
    target = uploadFolder(ctx) / f"{uploadId}.mbcourse"
    size = 0
    tooBig = False
    with open(target, "wb") as out:
        while True:
            block = await upload.read(chunkSize)
            if not block:
                break
            size += len(block)
            if size > limits["packageBytes"]:
                tooBig = True
                break
            out.write(block)
    if tooBig:
        target.unlink(missing_ok=True)
        return httpError(413, "The file is larger than a course package may be")
    found = await run_in_threadpool(inspectPackage, str(target), ctx.db)
    if not found["ok"]:
        target.unlink(missing_ok=True)
        return JSONResponse(found)
    found["uploadId"] = uploadId
    return JSONResponse(found)


#import an inspected upload, copy or replace is always the choice of the person, replace needs a confirmation
async def importRoute(request):
    ctx = ctxOf(request)
    body, problem = await readJson(request, importSchema)
    if problem is not None:
        return problem
    path = uploadFolder(ctx) / f"{body['uploadId']}.mbcourse"
    if not path.is_file():
        return httpError(404, "That upload is gone, choose the file again")
    if body["mode"].startswith("replace:") and not body["confirm"]:
        return httpError(422, "Replacing a course removes its current content and the learning records tied to it. "
                              "Confirm to continue.")
    try:
        done = await run_in_threadpool(importCourse, ctx.db, ctx.settings.dataDir, str(path), body["mode"])
    except ShareError as error:
        return shareError(error)
    path.unlink(missing_ok=True)
    return JSONResponse(done)


#switch the local network link on for one course, only when the request says so
async def lanStart(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    body, problem = await readJson(request, lanSchema)
    if problem is not None:
        return problem
    if not body["enable"]:
        return httpError(422, "The link is off unless you switch it on for this share")
    row = findSpace(ctx, spaceId)
    if row is None:
        return missingSpace()
    lan = lanOf(request)
    try:
        path = await run_in_threadpool(exportCourse, ctx.db, ctx.settings.dataDir, spaceId, body["partial"])
        info = await run_in_threadpool(lan.start, path, row["title"])
        os.unlink(path)
    except ShareError as error:
        return shareError(error)
    return JSONResponse(info)


#the state of the link
async def lanStatus(request):
    return JSONResponse(lanOf(request).status())


#switch the link off
async def lanStop(request):
    return JSONResponse(lanOf(request).stop())


routes = [
    Route("/api/sharing/lan", lanStatus, methods=["GET"]),
    Route("/api/sharing/lan", lanStop, methods=["DELETE"]),
    Route("/api/sharing/inspect", inspectRoute, methods=["POST"]),
    Route("/api/sharing/import", importRoute, methods=["POST"]),
    Route("/api/sharing/{spaceId}/export", exportRoute, methods=["POST"]),
    Route("/api/sharing/{spaceId}/lan", lanStart, methods=["POST"]),
]
