#the kitten tts worker, run by the app in the kitten runtime python, one json request per line in, framed audio out
import json
import os
import struct
import sys
from pathlib import Path


#write one frame, a kind byte, a little endian uint32 length and the payload
def writeFrame(fd, kind, payload):
    data = struct.pack("<cI", kind, len(payload)) + payload
    while data:
        written = os.write(fd, data)
        data = data[written:]


#write one frame with a json payload
def writeJson(fd, kind, obj):
    writeFrame(fd, kind, json.dumps(obj).encode("utf-8"))


#the kitten model from the local folder, nothing is ever downloaded
def loadModel(folder):
    config = json.loads((folder / "config.json").read_text("utf-8"))
    from kittentts.onnx_model import KittenTTS_1_Onnx
    priors = config.get("speed_priors") or {}
    aliases = config.get("voice_aliases") or {}
    modelPath = str(folder / "model.onnx")
    voicesPath = str(folder / "voices.npz")
    return KittenTTS_1_Onnx(model_path=modelPath, voices_path=voicesPath, speed_priors=priors, voice_aliases=aliases)


#speak one request and send its audio, an error frame when it fails
def answer(fd, model, line):
    import numpy as np
    try:
        request = json.loads(line)
        text = str(request["text"])
        voice = str(request["voice"])
        speed = float(request.get("speed", 1.0))
        audio = model.generate(text, voice=voice, speed=speed, clean_text=True)
        samples = np.asarray(audio, dtype="<f4").reshape(-1)
    except Exception as e:
        writeJson(fd, b"X", {"detail": f"Kitten TTS could not speak ({type(e).__name__}: {str(e)[:200]})."})
        return
    writeFrame(fd, b"A", samples.tobytes())
    writeJson(fd, b"E", {})


def main():
    os.environ["HF_HUB_OFFLINE"] = "1"
    #frames go to a private copy of stdout, anything a library prints goes to stderr instead
    fd = os.dup(1)
    os.dup2(2, 1)
    if len(sys.argv) != 2:
        writeJson(fd, b"X", {"detail": "usage: kittenworker.py MODEL_FOLDER"})
        return 2
    folder = Path(sys.argv[1])
    try:
        model = loadModel(folder)
    except Exception as e:
        writeJson(fd, b"X", {"detail": f"Kitten TTS could not load its model ({type(e).__name__}: {str(e)[:200]})."})
        return 1
    writeJson(fd, b"R", {"sample_rate": 24000})
    for line in sys.stdin:
        if line.strip():
            answer(fd, model, line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
