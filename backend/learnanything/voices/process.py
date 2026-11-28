#helpers for engines that run in their own python, a separate process with its own packages and licences
import json
import os
import struct
import subprocess
import sys
import threading

import numpy as np

#the most bytes one frame from a worker may carry, a long sentence at 24 kHz float32 is far less
maxFrame = 64 << 20
#environment a voice process gets, nothing of the app
baseEnv = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HF_HUB_OFFLINE": "1", "PYTHONDONTWRITEBYTECODE": "1"}


#the python of a runtime folder made by python -m venv or uv venv
def runtimePython(folder):
    if sys.platform.startswith("win"):
        return folder / "Scripts" / "python.exe"
    return folder / "bin" / "python"


#true when the runtime folder has a python that can be started
def runtimeReady(folder):
    python = runtimePython(folder)
    return python.exists() and os.access(python, os.X_OK)


#the environment of a voice process with a home folder for caches inside the engine folder
def processEnv(home):
    env = dict(baseEnv)
    env["HOME"] = str(home)
    #macos and some linux setups keep the dynamic loader path in these
    for name in ("SYSTEMROOT", "TMPDIR"):
        if name in os.environ:
            env[name] = os.environ[name]
    return env


#read exactly n bytes, None when the stream ended first
def readExact(stream, n):
    parts = []
    left = n
    while left > 0:
        block = stream.read(left)
        if not block:
            return None
        parts.append(block)
        left -= len(block)
    return b"".join(parts)


#one frame, a kind byte, a little endian uint32 length and the payload, None and None at the end
def readFrame(stream):
    head = readExact(stream, 5)
    if head is None:
        return None, None
    kind, size = struct.unpack("<cI", head)
    if size > maxFrame:
        return b"X", json.dumps({"detail": "the voice process sent a frame that is too large"}).encode()
    if size == 0:
        return kind, b""
    payload = readExact(stream, size)
    if payload is None:
        return None, None
    return kind, payload


#the json of a frame payload, an empty dict when it is not json
def frameJson(payload):
    try:
        data = json.loads(payload.decode("utf-8", "replace"))
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    return data


#16 bit little endian pcm as float32 in -1 to 1
def int16ToFloat(raw):
    usable = len(raw) - len(raw) % 2
    samples = np.frombuffer(raw[:usable], dtype="<i2")
    return samples.astype(np.float32) / 32768.0


#float32 little endian bytes as a float32 array
def float32Of(raw):
    usable = len(raw) - len(raw) % 4
    return np.frombuffer(raw[:usable], dtype="<f4").astype(np.float32)


#the last lines of a text, for error messages
def tailText(text, lines=4, limit=300):
    rows = text.strip().splitlines()
    return " ".join(rows[-lines:])[-limit:]


#stop a process now, first politely then for sure
def endProcess(proc, waitS=2.0):
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(waitS)
    except (OSError, subprocess.TimeoutExpired):
        try:
            proc.kill()
            proc.wait(waitS)
        except (OSError, subprocess.TimeoutExpired):
            return


#a process that must answer within a time, killed by a timer otherwise
class Deadline:

    def __init__(self, proc, seconds):
        self.proc = proc
        self.expired = False
        self.timer = threading.Timer(seconds, self.fire)
        self.timer.daemon = True

    def fire(self):
        self.expired = True
        endProcess(self.proc, 1.0)

    def __enter__(self):
        self.timer.start()
        return self

    def __exit__(self, excType, exc, tb):
        self.timer.cancel()
        return False
