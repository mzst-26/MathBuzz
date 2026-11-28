#what would make a course better, one list of things to install
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..install.service import listing
from ..orchestration.needs import suggest
from .install import installManager


#the suggestions for a request, the browser shows them with one Install all button that posts these ids to /api/install
async def getNeeds(request):
    query = (request.query_params.get("q") or "").strip()[:400]
    if len(query) < 4:
        return JSONResponse({"domains": [], "items": [], "sizeMb": 0})
    found = await listing(installManager(request))
    return JSONResponse(suggest(found["components"], query))


routes = [
    Route("/api/orchestration/needs", getNeeds, methods=["GET"]),
]
