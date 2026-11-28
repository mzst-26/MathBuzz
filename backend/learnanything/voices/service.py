#the voice service, the server engines, who may speak now and the framed audio stream format of POST /api/tts
import json
import struct
import threading

import numpy as np

from .base import Runner
from .base import speedMax
from .base import speedMin
from .installs import InstallManager
from .kitten import KittenEngine
from .phonon import PhononEngine
from .piper import PiperEngine
from .pocket import PocketEngine

#requests open at once for one say() of one page, and in all
maxPerGroup = 3
maxTotal = 8
#the order the server engines are listed in
engineOrder = ("phonon", "pocket", "kitten", "piper")
#what the install card shows for each engine, kokoro is described in api.py
engineInfo = {
    "phonon": {"label": "Phonon", "blurb": "most natural", "size": "about 70 MB",
               "licence": "Apache-2.0 (model and voices)",
               "quality": "The most natural voice. British and American voices."},
    "pocket": {"label": "Pocket TTS", "blurb": "natural, larger", "size": "a few hundred MB plus PyTorch",
               "licence": "CC-BY-4.0 (model), MIT (code)",
               "quality": "Natural, but large and slower to start."},
    "kitten": {"label": "Kitten TTS", "blurb": "small and quick", "size": "about 80 MB plus its own runtime",
               "licence": "Apache-2.0 (code and weights)",
               "quality": "Clear and light. American English only, a little flat."},
    "piper": {"label": "Piper", "blurb": "fast, many accents", "size": "about 65 MB per voice, 5 voices",
              "licence": "GPL-3.0 engine run as its own program; voices CC BY 4.0, CC BY-SA 4.0 or public domain",
              "quality": "Very fast, a little robotic. British, Scottish and American voices."},
}


#the stream is busy, too many requests are open
class Busy(Exception):
    pass


#one frame of the stream, a kind byte, a little endian uint32 length and the payload
def frame(kind, payload):
    return struct.pack("<cI", kind, len(payload)) + payload


#one frame with a json payload
def jsonFrame(kind, obj):
    return frame(kind, json.dumps(obj, separators=(",", ":")).encode())


#float audio as 16 bit little endian pcm
def pcm16(audio):
    clean = np.clip(np.nan_to_num(audio, nan=0.0), -1.0, 1.0)
    return (clean * 32767.0).astype("<i2").tobytes()


#the default engines of a data folder
def defaultEngines(dataDir):
    engines = {}
    engines["phonon"] = PhononEngine(dataDir)
    engines["pocket"] = PocketEngine(dataDir)
    engines["kitten"] = KittenEngine(dataDir)
    engines["piper"] = PiperEngine(dataDir)
    return engines


#the requests of one page, the group of its current say() and a stop event per open request
class ClientRequests:

    def __init__(self, group):
        self.group = group
        self.events = set()


#the server voices, one runner per engine, admission of requests and the background installer
class TTSService:

    def __init__(self, dataDir, engines=None, idleS=300.0):
        if engines is None:
            engines = defaultEngines(dataDir)
        self.runners = {}
        for key in engines:
            self.runners[key] = Runner(engines[key], idleS=idleS)
        self.lock = threading.Lock()
        self.clients = {}
        self.installs = InstallManager(dataDir)

    #open requests of every page except one
    def openElsewhere(self, client):
        count = 0
        for key in self.clients:
            if key != client:
                count += len(self.clients[key].events)
        return count

    #a stop event for a new request, a new group of a page stops the older requests of that page
    def claim(self, client, group):
        with self.lock:
            current = self.clients.get(client)
            if current is not None and current.group != group:
                for event in current.events:
                    event.set()
                current = None
            others = self.openElsewhere(client)
            if current is None:
                current = ClientRequests(group)
                self.clients[client] = current
            if len(current.events) >= maxPerGroup or others + len(current.events) >= maxTotal:
                #rule 0: the handler turns Busy into a 429 answer
                raise Busy()
            event = threading.Event()
            current.events.add(event)
            return event

    def release(self, client, event):
        with self.lock:
            current = self.clients.get(client)
            if current is None:
                return
            current.events.discard(event)
            if not current.events:
                del self.clients[client]

    #requests open now
    def active(self):
        with self.lock:
            count = 0
            for key in self.clients:
                count += len(self.clients[key].events)
            return count

    #the engine keys in listing order, the known ones first
    def engineKeys(self):
        keys = []
        for key in engineOrder:
            if key in self.runners:
                keys.append(key)
        for key in self.runners:
            if key not in keys:
                keys.append(key)
        return keys

    #one engine for the voice picker and the install card
    def engineEntry(self, key):
        runner = self.runners[key]
        status = runner.engine.status()
        info = engineInfo.get(key)
        if info is None:
            info = {"label": runner.engine.label, "blurb": "", "size": "", "licence": "", "quality": ""}
        voices = []
        for voice in status.voices:
            voices.append(voice.public())
        return {"id": key, "label": info["label"], "blurb": info["blurb"], "kind": "server",
                "installed": status.installed, "detail": status.detail, "loaded": runner.engine.isLoaded(),
                "install": runner.engine.installHint, "size": info["size"], "licence": info["licence"],
                "quality": info["quality"], "default_voice": status.defaultVoice, "voices": voices}

    #the server engines for the voice picker
    def engines(self):
        out = []
        for key in self.engineKeys():
            out.append(self.engineEntry(key))
        return out

    def close(self):
        with self.lock:
            for key in self.clients:
                for event in self.clients[key].events:
                    event.set()
            self.clients.clear()
        for key in self.runners:
            self.runners[key].close()
        self.installs.close()


#a speed the engines accept, 1 for anything that is not a usable number
def clampSpeed(speed):
    try:
        speed = float(speed)
    except (TypeError, ValueError):
        return 1.0
    if not np.isfinite(speed) or speed <= 0:
        return 1.0
    return round(min(speedMax, max(speedMin, speed)), 3)
