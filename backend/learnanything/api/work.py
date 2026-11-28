#feedback on a piece of work a learner shows, a sketch, a photo of handwork or a screenshot, read by the vision model
import base64
import binascii
import re

from starlette.responses import JSONResponse
from starlette.routing import Route

from ..ai.fence import untrustedRule
from ..ai.errors import AIUnavailable
from ..ingest.isolate import guardVisionText
from .http import readJson
from .shared import ctxOf

maxImageBytes = 3 * 1024 * 1024
imageTypes = (b"\x89PNG", b"\xff\xd8\xff", b"RIFF")
verdicts = ("yes", "partly", "no")

reviewInSchema = {
    "type": "object",
    "properties": {
        "image": {"type": "string", "minLength": 20, "maxLength": 5000000},
        "brief": {"type": "string", "maxLength": 300, "default": ""},
        "criteria": {"type": "array", "items": {"type": "string", "maxLength": 120}, "maxItems": 6, "default": []},
        "subject": {"type": "string", "maxLength": 40, "default": ""},
    },
    "required": ["image"],
    "additionalProperties": False,
}


#the bytes of a data url picture, None when it is not a small png, jpeg or webp
def imageBytes(text):
    body = text.split(",", 1)[-1]
    try:
        raw = base64.b64decode(body, validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(raw) > maxImageBytes or not raw.startswith(imageTypes):
        return None
    return raw


#the question put to the vision model, plain lines it can answer in
def reviewPrompt(brief, criteria, subject):
    lines = ["You are a kind, exact teacher looking at a learner's work" + (f" in {subject}" if subject else "") + "."]
    if brief:
        lines.append("The task was: " + brief)
    lines.append("For each point below answer on its own line as: number. yes or partly or no: one short reason "
                 "you can see in the picture.")
    for i, c in enumerate(criteria, 1):
        lines.append(f"{i}. {c}")
    lines.append("Then one line starting with Next: with the single most useful thing to try next.")
    lines.append("Describe only what you can really see. If the picture is unclear or not the work, say so. "
                 + untrustedRule)
    return "\n".join(lines)


#the answer lines as a verdict per criterion and the next step
def parseReview(text, criteria):
    marks = []
    for i, c in enumerate(criteria, 1):
        m = re.search(rf"^\s*{i}[.)]\s*(yes|partly|no)\b[:,\- ]*(.*)$", text, re.I | re.M)
        if m:
            marks.append({"criterion": c, "verdict": m.group(1).lower(), "why": m.group(2).strip()[:200]})
    n = re.search(r"^\s*Next:\s*(.+)$", text, re.I | re.M)
    return {"marks": marks, "next": n.group(1).strip()[:240] if n else ""}


async def postReview(request):
    body, problem = await readJson(request, reviewInSchema)
    if problem is not None:
        return problem
    raw = imageBytes(body["image"])
    if raw is None:
        return JSONResponse({"error": "That picture can't be used. Send a PNG or JPEG under 3 MB."}, status_code=400)
    criteria = []
    for c in body["criteria"]:
        if c.strip():
            criteria.append(c.strip())
    router = ctxOf(request).router
    try:
        text = await router.vision(reviewPrompt(body["brief"], criteria, body["subject"]), raw, 500)
    except AIUnavailable as error:
        return JSONResponse({"available": False, "message": str(error)})
    text = guardVisionText(text)[:1500]
    out = parseReview(text, criteria)
    out["available"] = True
    out["text"] = text
    return JSONResponse(out)


routes = [Route("/api/work/review", postReview, methods=["POST"])]
