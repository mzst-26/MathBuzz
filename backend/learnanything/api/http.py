#small helpers for starlette handlers, json bodies, query strings, errors and event streams
import json
import logging

from starlette.responses import JSONResponse
from starlette.responses import Response
from starlette.responses import StreamingResponse

from ..core.schema import validate

log = logging.getLogger("learnanything.api")
trueTexts = ("1", "true", "yes", "on")
falseTexts = ("0", "false", "no", "off")
streamHeaders = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}


#a json error with the detail shape the frontend reads
def httpError(status, detail):
    return JSONResponse({"detail": detail}, status_code=status)


#the 422 answer for request data that does not fit its schema, the same shape FastAPI gave
def validationError(errors, where="body"):
    detail = []
    for item in errors:
        loc = [where]
        loc.extend(item["loc"])
        detail.append({"type": "value_error", "loc": loc, "msg": item["msg"]})
    return JSONResponse({"detail": detail}, status_code=422)


#read and check a json body, return the clean data and an error response or None
async def readJson(request, schema):
    raw = await request.body()
    if raw.strip() == b"":
        data = None
        #an empty body is fine when the schema has a default for it
        if "default" in schema:
            data = schema["default"]
    else:
        try:
            data = json.loads(raw)
        except ValueError:
            item = {"type": "json_invalid", "loc": ["body", 0], "msg": "JSON decode error"}
            return None, JSONResponse({"detail": [item]}, status_code=422)
    clean, errors = validate(schema, data)
    if errors:
        return None, validationError(errors)
    return clean, None


#turn one query string value into the type its schema asks for, a bad value is left for the validator
def queryValue(text, kind):
    if kind == "integer":
        try:
            return int(text)
        except ValueError:
            return text
    if kind == "number":
        try:
            return float(text)
        except ValueError:
            return text
    if kind == "boolean":
        if text.lower() in trueTexts:
            return True
        if text.lower() in falseTexts:
            return False
    return text


#read and check the query string, return the clean data and an error response or None
def readQuery(request, schema):
    properties = schema.get("properties", {})
    data = {}
    for name in request.query_params:
        kind = properties.get(name, {}).get("type")
        data[name] = queryValue(request.query_params[name], kind)
    clean, errors = validate(schema, data)
    if errors:
        return None, validationError(errors, "query")
    return clean, None


#one server sent event line
def eventLine(event):
    return f"data: {json.dumps(event)}\n\n"


#a streaming response of server sent events, lines come from an async generator of text
def eventStream(lines):
    return StreamingResponse(lines, media_type="text/event-stream", headers=streamHeaders)


#the handler for raised HTTPException, the body is json with a detail like before
async def httpExceptionHandler(request, exc):
    headers = getattr(exc, "headers", None)
    if exc.status_code in (204, 304):
        return Response(status_code=exc.status_code, headers=headers)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=headers)


#the handler for any other error, stack traces never reach the browser
async def serverErrorHandler(request, exc):
    log.exception("unhandled error on %s", request.url.path, exc_info=exc)
    detail = "Something went wrong on our side. Check the terminal for details."
    return JSONResponse({"detail": detail}, status_code=500)
