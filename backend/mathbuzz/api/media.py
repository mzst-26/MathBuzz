#the media library, search saved pictures and serve them, Commons is asked only when web lookups are on
import asyncio

from starlette.responses import FileResponse
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..ingest.web import WebRefused
from ..media.commons import saveCommons
from ..media.commons import searchCommons
from ..media.library import itemFile
from ..media.library import publicItem
from ..media.library import searchLibrary
from ..research.settings import webAllowed
from .shared import ctxOf

#a saved file can never run as a page, even when opened on its own
fileHeaders = {"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
               "X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=86400"}


#local items first, then a few open licensed Commons pictures saved into the library
def findMedia(ctx, query, kind):
    found = searchLibrary(ctx.settings, query, kind)
    online = False
    if len(found) < 3 and kind == "image" and webAllowed(ctx.db):
        online = True
        fetch = getattr(ctx, "mediaFetcher", None)
        try:
            results = searchCommons(query, 4, fetch)
        except WebRefused:
            results = []
        tags = query.lower().split()[:8]
        seen = []
        for f in found:
            seen.append(f["id"])
        for r in results[:3]:
            try:
                item = saveCommons(ctx.settings, r, tags, fetch)
            except WebRefused:
                item = None
            if item and item["id"] not in seen:
                seen.append(item["id"])
                found.append(publicItem(item))
    return {"items": found[:8], "online": online}


#search the library
async def getSearch(request):
    query = (request.query_params.get("q") or "").strip()[:120]
    kind = request.query_params.get("kind") or "image"
    if kind not in ("image", "audio"):
        kind = "image"
    if not query:
        return JSONResponse({"items": [], "online": False})
    result = await asyncio.to_thread(findMedia, ctxOf(request), query, kind)
    return JSONResponse(result)


#one saved file
async def getFile(request):
    path, mediaType = itemFile(ctxOf(request).settings, request.path_params["itemId"])
    if path is None:
        return JSONResponse({"error": "Not found."}, status_code=404)
    return FileResponse(path, media_type=mediaType, headers=fileHeaders)


routes = [
    Route("/api/media/search", getSearch, methods=["GET"]),
    Route("/api/media/file/{itemId}", getFile, methods=["GET"]),
]
