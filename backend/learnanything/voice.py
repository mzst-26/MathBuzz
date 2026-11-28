#the Kokoro voice that runs in the browser, its status and its files served from data/models/kokoro on the same origin
import json
import os
import re
import stat

from starlette.responses import FileResponse
from starlette.responses import JSONResponse
from starlette.responses import Response
from starlette.routing import Route

voicePattern = re.compile(r"^[ab][fm]_[a-z]{2,20}$")
#a truncated download is far smaller than the real model
modelMinBytes = 50000000
modelMaxBytes = 400000000
#one raw float32 style table of 510 by 256 values
voiceBytes = 510 * 256 * 4
defaultVoices = ("bf_emma", "bm_george")
voiceLabels = {
    "bf_emma": "Emma (UK female)",
    "bf_isabella": "Isabella (UK female, clear)",
    "bm_george": "George (UK male)",
    "bm_fable": "Fable (UK male, storyteller)",
    "af_heart": "Heart (US female, warm)",
    "af_bella": "Bella (US female)",
    "af_nicole": "Nicole (US female, soft)",
    "am_michael": "Michael (US male)",
    "am_fenrir": "Fenrir (US male, deep)",
}


#the kokoro folder of a data folder
def voiceDir(dataDir):
    return dataDir / "models" / "kokoro"


#the lstat of f when it is a regular file inside folder d with a size from lo to hi, else None
def safeFile(d, f, lo, hi):
    try:
        info = os.lstat(f)
        if not stat.S_ISREG(info.st_mode):
            return None
        if info.st_size < lo or info.st_size > hi:
            return None
        root = d.resolve(strict=True)
        if not f.resolve(strict=True).is_relative_to(root):
            return None
        return info
    except (OSError, RuntimeError, ValueError):
        return None


#the voices whose files are present with the right name and size
def voicesPresent(d):
    folder = d / "voices"
    if not folder.is_dir() or folder.is_symlink():
        return []
    out = []
    for f in folder.glob("*.bin"):
        if voicePattern.match(f.stem) and safeFile(d, f, voiceBytes, voiceBytes):
            out.append(f.stem)
    return sorted(out)


#the kokoro status for /api/system, nothing is loaded or downloaded
def voiceStatus(dataDir):
    d = voiceDir(dataDir)
    model = d / "model.onnx"
    voices = voicesPresent(d)
    if not model.is_file() or model.is_symlink():
        detail = "Kokoro (runs in the browser) is not installed. In Terminal: ./start --get-voice kokoro"
        detail += " (about 170 MB)."
        return {"installed": False, "voices": voices, "labels": {}, "detail": detail}
    if model.stat().st_size < modelMinBytes:
        detail = "The voice model file looks incomplete. Run ./start --get-voice kokoro again."
        return {"installed": False, "voices": voices, "labels": {}, "detail": detail}
    if not voices:
        detail = "The voice model is there but no voice files are. Run ./start --get-voice kokoro again."
        return {"installed": False, "voices": [], "labels": {}, "detail": detail}
    mb = round(model.stat().st_size / 1e6)
    labels = {}
    for voice in voices:
        labels[voice] = voiceLabels.get(voice, voice)
    detail = f"Kokoro-82M, runs in your browser ({mb} MB model, {len(voices)} voices)."
    return {"installed": True, "voices": voices, "labels": labels, "detail": detail}


#serve one fixed file of the folder with Range, ETag and no-cache, never a link and never the wrong size
def serveFile(request, d, f, mediaType, lo, hi):
    info = safeFile(d, f, lo, hi)
    if info is None:
        return JSONResponse({"detail": "Not found"}, status_code=404)
    etag = f'"{info.st_mtime_ns:x}-{info.st_size:x}"'
    headers = {"Cache-Control": "no-cache", "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    #FileResponse answers Range requests with 206 and HEAD itself
    return FileResponse(f, media_type=mediaType, headers=headers)


#the data folder of the running app
def dataDirOf(request):
    return request.app.state.ctx.settings.dataDir


async def kokoroModel(request):
    d = voiceDir(dataDirOf(request))
    return serveFile(request, d, d / "model.onnx", "application/octet-stream", modelMinBytes, modelMaxBytes)


async def kokoroIndex(request):
    voices = voicesPresent(voiceDir(dataDirOf(request)))
    return Response(json.dumps(voices), media_type="application/json", headers={"Cache-Control": "no-store"})


async def kokoroVoice(request):
    name = request.path_params["name"]
    if not voicePattern.match(name):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    d = voiceDir(dataDirOf(request))
    return serveFile(request, d, d / "voices" / f"{name}.bin", "application/octet-stream", voiceBytes, voiceBytes)


routes = [
    Route("/models/kokoro/model.onnx", kokoroModel, methods=["GET", "HEAD"]),
    Route("/models/kokoro/voices/index.json", kokoroIndex, methods=["GET"]),
    Route("/models/kokoro/voices/{name}.bin", kokoroVoice, methods=["GET", "HEAD"]),
]
