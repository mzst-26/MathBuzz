#helpers shared by the api areas of spaces, documents, the tutor, concepts and practice
import json
import logging

from ..ai.errors import AIUnavailable
from .http import eventLine
from .http import eventStream
from .http import httpError
from .http import validationError

log = logging.getLogger("learnanything.api")
streamFailed = "Something went wrong while answering. Check the terminal for details."


#the context of the running app
def ctxOf(request):
    return request.app.state.ctx


#a schema that also accepts null, null is the default
def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}], "default": None}


#the space row or None
def findSpace(ctx, spaceId):
    return ctx.db.one("SELECT * FROM spaces WHERE id=?", (spaceId,))


#the answer when a space does not exist
def missingSpace():
    return httpError(404, "Space not found")


#the answer when a path value is not a whole number, the same 422 as before
def badPathNumber(name):
    return validationError([{"loc": [name], "msg": "Input should be a valid integer"}], "path")


#a space as the interface sees it, with its counts
def spacePublic(ctx, row):
    sql = ("SELECT (SELECT COUNT(*) FROM documents WHERE space_id=:s) AS documents, "
           "(SELECT COUNT(*) FROM concepts WHERE space_id=:s AND status='active') AS concepts, "
           "(SELECT COUNT(*) FROM mastery m JOIN concepts c ON c.id=m.concept_id WHERE m.space_id=:s AND "
           "c.status='active' AND m.card_json IS NOT NULL) AS mastered")
    counts = ctx.db.one(sql, {"s": row["id"]})
    data = {"id": row["id"], "title": row["title"], "goal": row["goal"],
            "profile": json.loads(row["profile_json"] or "{}"), "created_at": row["created_at"],
            "updated_at": row["updated_at"]}
    data.update(counts)
    return data


#the events of an async generator as server sent event lines, an error ends the stream cleanly
async def eventLines(events):
    try:
        async for event in events:
            yield eventLine(event)
    except AIUnavailable as error:
        yield eventLine({"type": "error", "text": str(error)})
    except Exception:
        #the stream must always end cleanly for the browser
        log.exception("stream failed")
        yield eventLine({"type": "error", "text": streamFailed})
    yield eventLine({"type": "end"})


#a streaming response for the events of the tutor
def streamEvents(events):
    return eventStream(eventLines(events))
