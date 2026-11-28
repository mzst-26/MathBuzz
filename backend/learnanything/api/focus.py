#study mode asks the local server to silence the computer while the learner studies
import asyncio

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..core.focus import setFocus
from .http import readJson

focusSchema = {"type": "object", "properties": {"on": {"type": "boolean"}}, "required": ["on"]}


#turn do not disturb on or off, the commands are fixed so nothing the learner types reaches them
async def postFocus(request):
    body, problem = await readJson(request, focusSchema)
    if problem is not None:
        return problem
    result = await asyncio.to_thread(setFocus, body["on"])
    return JSONResponse(result)


routes = [
    Route("/api/system/focus", postFocus, methods=["POST"]),
]
