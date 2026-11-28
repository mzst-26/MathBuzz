#whisper run file, a recording becomes text and timed segments with whisper.cpp, no pronunciation scoring is claimed
import json
import os
import sys

from learnanything.tools.runkit import dataDirOf
from learnanything.tools.runkit import findCommand
from learnanything.tools.runkit import refProblems
from learnanything.tools.runkit import stageRef

here = os.path.dirname(os.path.abspath(__file__))
audioKinds = (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm", ".mp4", ".aac")


#the model file of a model name
def modelPath(call, name):
    return os.path.join(dataDirOf(call), "models", "whisper", f"ggml-{name}.bin")


#the recording and the model must exist
def check(call, params):
    found = refProblems(params["audio"], call, "the recording", audioKinds)
    if not os.path.isfile(modelPath(call, params["model"])):
        found.append(f"the whisper model {params['model']} is not installed, download ggml-{params['model']}.bin into "
                     "the models/whisper folder of the app data")
    return found


#stage the recording and build the command
def buildCommand(call, params, workDir):
    audio = stageRef(params["audio"], dataDirOf(call), workDir, "recording")
    if not audio:
        return None
    whisper = call.get("commands", {}).get("whisper-cli") or "whisper-cli"
    ffmpeg = findCommand("ffmpeg", call) or ""
    model = modelPath(call, params["model"])
    script = os.path.join(here, "transcribe.py")
    return [sys.executable, "-I", script, workDir, whisper, model, params["language"], audio, ffmpeg]


#the folders the programs read
def readRoots(call):
    return []


#the transcript
def collect(workDir):
    path = os.path.join(workDir, "out", "result.json")
    if not os.path.exists(path):
        return {"files": [], "result": None, "error": "Whisper made no transcript."}
    with open(path, encoding="utf-8") as f:
        result = json.load(f)
    return {"files": [path], "result": result}
