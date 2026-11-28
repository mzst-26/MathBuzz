#the errors every model call can end with, see docs/CONVERSION_GUIDE.md for why they are raised
import asyncio
import re

import httpx

from .providers import AIError

#error texts that mean the runtime is down rather than that it answered badly
downText = re.compile(r"cannot reach|interrupted|connect|timed? ?out|failed \(5\d\d\)|\(5\d\d\)|"
                      r"temporarily unavailable|connection (refused|reset)|restarting", re.I)


#rule 0: no model could give a valid result, callers catch it and show its text to the student
class AIUnavailable(RuntimeError):
    pass


#the model answered but no answer was valid after the repair and the fallback model
class StructuredOutputError(AIUnavailable):
    pass


#the runtime could not be reached at all, builders requeue the work with a back off instead of failing it
class RuntimeUnavailable(AIUnavailable):
    pass


#true when an error from a provider call means the runtime is unreachable, it walks the cause chain
def runtimeDown(error):
    for i in range(6):
        if error is None:
            return False
        if isinstance(error, RuntimeUnavailable):
            return True
        if isinstance(error, (ConnectionError, TimeoutError, asyncio.TimeoutError, httpx.TransportError)):
            return True
        if isinstance(error, httpx.HTTPStatusError):
            return error.response.status_code >= 500
        if isinstance(error, AIError) and downText.search(str(error)):
            return True
        if isinstance(error, OSError):
            return True
        error = error.__cause__ or error.__context__
    return False
