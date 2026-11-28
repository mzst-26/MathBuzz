#http routes of the server voices, POST /api/tts streams audio, the voice list and the in-app installer
import logging
import re

from starlette.responses import JSONResponse
from starlette.responses import StreamingResponse
from starlette.routing import Route

from ..api.http import httpError
from ..api.http import readJson
from ..core.coord import activity
from ..voice import voiceStatus
from .installs import installEngines
from .service import Busy
from .service import clampSpeed
from .service import engineInfo
from .service import frame
from .service import jsonFrame
from .service import pcm16
from .store import voiceIdPattern
from .text import cleanText
from .text import maxChars

log = logging.getLogger("learnanything.voices")
wordPattern = re.compile(r"\w")
serverEngines = ("phonon", "pocket", "kitten", "piper")
#the order voices are tried in when the student picks the best installed one
fallbackOrder = ("phonon", "pocket", "kokoro", "kitten", "piper")
kokoroInfo = {"id": "kokoro", "label": "Kokoro", "blurb": "runs in the browser", "kind": "browser",
              "install": "./start --get-voice kokoro", "size": "about 170 MB", "licence": "Apache-2.0",
              "quality": "Natural. Runs in the browser, so the first sentence takes a moment."}
accentOfLetter = {"a": "US", "b": "UK"}
genderOfLetter = {"f": "female", "m": "male"}
streamHeaders = {"Cache-Control": "no-store", "X-Accel-Buffering": "no", "X-LA-Audio": "framed; pcm16le; mono"}

ttsInSchema = {
    "title": "TTSIn",
    "type": "object",
    "properties": {
        "text": {"type": "string", "minLength": 1, "maxLength": maxChars},
        "engine": {"type": "string", "enum": list(serverEngines), "default": "phonon"},
        "voice": {"type": "string", "maxLength": 40, "default": ""},
        "speed": {"type": "number", "minimum": 0.25, "maximum": 4.0, "default": 1.0},
        "client": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,64}$", "default": "page"},
        "group": {"type": "string", "pattern": "^[A-Za-z0-9_-]{0,64}$", "default": ""},
    },
    "required": ["text"],
}

installInSchema = {
    "title": "VoiceInstallIn",
    "type": "object",
    "properties": {"engine": {"type": "string", "enum": list(installEngines)}},
    "required": ["engine"],
}


#the kokoro entry of the voice list, built from its file status
def kokoroEntry(dataDir):
    status = voiceStatus(dataDir)
    labels = status.get("labels") or {}
    names = status.get("voices") or []
    voices = []
    for name in names:
        accent = accentOfLetter.get(name[:1], "")
        gender = genderOfLetter.get(name[1:2], "")
        voices.append({"id": name, "label": labels.get(name, name), "accent": accent, "gender": gender})
    entry = dict(kokoroInfo)
    entry["installed"] = bool(status.get("installed"))
    entry["detail"] = status.get("detail", "")
    entry["loaded"] = False
    entry["default_voice"] = ""
    if "bf_emma" in names:
        entry["default_voice"] = "bf_emma"
    elif voices:
        entry["default_voice"] = voices[0]["id"]
    entry["voices"] = []
    if status.get("installed"):
        entry["voices"] = voices
    return entry


#the best installed engine in fallback order, none when no voice is installed
def bestEngine(engines):
    installed = set()
    for entry in engines:
        if entry["installed"]:
            installed.add(entry["id"])
    for key in fallbackOrder:
        if key in installed:
            return key
    return "none"


#every engine, server ones and kokoro, and the best installed one
def voicesListing(request):
    service = getattr(request.app.state, "tts", None)
    engines = []
    if service is not None:
        engines = service.engines()
    engines.append(kokoroEntry(request.app.state.ctx.settings.dataDir))
    return {"engines": engines, "best": bestEngine(engines)}


async def ttsVoices(request):
    return JSONResponse(voicesListing(request))


#the frames of one request, the runner events turned into the stream format
async def audioFrames(service, runner, body, text, voice, speed, stop):
    try:
        async for kind, value in runner.stream(text, voice, speed, stop):
            #the voice is speaking, so the improver does not load a big model now
            activity.touch("voice")
            if kind == "header":
                mode = "stretch"
                if abs(speed - 1) < 0.01 or runner.engine.nativeSpeed():
                    mode = "none"
                header = {"format": "pcm16le", "channels": 1, "engine": body["engine"], "voice": voice,
                          "speed": speed, "speed_mode": mode}
                header.update(value)
                yield jsonFrame(b"H", header)
            elif kind == "audio":
                yield frame(b"A", pcm16(value))
            elif kind == "sentence":
                yield jsonFrame(b"S", {"i": value})
            elif kind == "end":
                yield jsonFrame(b"E", value)
            elif kind == "error":
                yield jsonFrame(b"X", {"detail": str(value)[:300]})
    finally:
        stop.set()
        service.release(body["client"], stop)


#speak text with a server engine, the audio is streamed in frames as it is made
async def tts(request):
    service = getattr(request.app.state, "tts", None)
    if service is None:
        return httpError(503, "The voice service is not running.")
    body, problem = await readJson(request, ttsInSchema)
    if problem is not None:
        return problem
    runner = service.runners.get(body["engine"])
    if runner is None:
        return httpError(404, "Unknown voice engine.")
    text = cleanText(body["text"])
    if not text or not wordPattern.search(text):
        return httpError(422, "Nothing to say.")
    status = runner.engine.status()
    if not status.installed:
        return httpError(409, status.detail)
    ids = set()
    for item in status.voices:
        ids.add(item.id)
    voice = body["voice"] or status.defaultVoice
    if not voiceIdPattern.match(voice) or voice not in ids:
        return httpError(422, "That voice is not installed.")
    speed = clampSpeed(body["speed"])
    try:
        stop = service.claim(body["client"], body["group"])
    except Busy:
        return httpError(429, "The voice is busy; try again in a moment.")
    activity.touch("voice")
    frames = audioFrames(service, runner, body, text, voice, speed, stop)
    return StreamingResponse(frames, media_type="application/octet-stream", headers=streamHeaders)


#the choices of the install card with what each one costs and gives
def installChoices(request):
    installed = {}
    for entry in voicesListing(request)["engines"]:
        installed[entry["id"]] = entry["installed"]
    choices = []
    for key in installEngines:
        info = engineInfo.get(key, kokoroInfo)
        choices.append({"id": key, "label": info["label"], "size": info["size"], "licence": info["licence"],
                        "quality": info["quality"], "installed": installed.get(key, False),
                        "command": f"./start --get-voice {key}"})
    return choices


#the installer progress and the engines it can install
async def installStatus(request):
    service = getattr(request.app.state, "tts", None)
    if service is None:
        return httpError(503, "The voice service is not running.")
    out = service.installs.status()
    out["choices"] = installChoices(request)
    return JSONResponse(out)


#start the pinned, checksum checked installer of one engine in the background, one at a time
async def installStart(request):
    service = getattr(request.app.state, "tts", None)
    if service is None:
        return httpError(503, "The voice service is not running.")
    body, problem = await readJson(request, installInSchema)
    if problem is not None:
        return problem
    started, why = service.installs.start(body["engine"])
    if not started:
        return httpError(409, why)
    log.info("installing the %s voice in the background", body["engine"])
    return JSONResponse(service.installs.status(), status_code=202)


routes = [
    Route("/api/tts/voices", ttsVoices, methods=["GET"]),
    Route("/api/tts", tts, methods=["POST"]),
    Route("/api/voices/install", installStatus, methods=["GET"]),
    Route("/api/voices/install", installStart, methods=["POST"]),
]
