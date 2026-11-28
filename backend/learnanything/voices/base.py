#the server voice engines common parts, the engine interface and the runner that makes speech one job at a time
import asyncio
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .text import chunksForSpeech

log = logging.getLogger("learnanything.voices")

speedMin = 0.6
speedMax = 1.6
#samples per block sent after a time stretch, half a second at 24 kHz
stretchBlock = 12000


#a voice engine could not load or speak, the message is safe to show the student
class EngineError(RuntimeError):
    pass


#one voice of an engine with its accent (UK, US or empty) and gender (female, male or empty)
class VoiceMeta:

    def __init__(self, voiceId, label, accent="", gender=""):
        self.id = voiceId
        self.label = label
        self.accent = accent
        self.gender = gender

    def public(self):
        return {"id": self.id, "label": self.label, "accent": self.accent, "gender": self.gender}


#what an engine reports about itself, cheap to build
class Status:

    def __init__(self, installed, detail, voices=None, defaultVoice=""):
        self.installed = installed
        self.detail = detail
        if voices is None:
            voices = []
        self.voices = voices
        self.defaultVoice = defaultVoice


#one local speech model, subclasses set id, label and installHint and fill the hooks
class Engine:
    id = ""
    label = ""
    installHint = ""

    def __init__(self, dataDir):
        self.dataDir = dataDir
        self.sampleRate = 24000

    #file checks only, never loads the model
    def status(self):
        return Status(False, "not available")

    def load(self):
        return None

    def unload(self):
        return None

    def isLoaded(self):
        return False

    #ready one voice before its sentences, an engine may check files or read the sample rate here
    def prepare(self, voice):
        return None

    #true when the engine changes the speed itself, else the runner stretches the audio
    def nativeSpeed(self):
        return False

    #float32 mono chunks of one sentence at the natural rate, stop early when stop is set
    def rawStream(self, sentence, voice, stop, speed=1.0):
        return iter(())

    #one sentence at a speed, a stretched sentence is made whole and sent in blocks
    def stream(self, sentence, voice, speed, stop):
        if abs(speed - 1.0) < 0.01:
            yield from self.rawStream(sentence, voice, stop)
            return
        if self.nativeSpeed():
            yield from self.rawStream(sentence, voice, stop, speed)
            return
        from .stretch import timeStretch
        parts = []
        for chunk in self.rawStream(sentence, voice, stop):
            if stop.is_set():
                return
            parts.append(np.asarray(chunk, dtype=np.float32).reshape(-1))
        if not parts or stop.is_set():
            return
        out = timeStretch(np.concatenate(parts), speed, self.sampleRate)
        for i in range(0, len(out), stretchBlock):
            yield out[i:i + stretchBlock]


#one request on its way from the worker thread to the event loop
class SpeechJob:

    def __init__(self, loop, text, voice, speed, stop):
        self.loop = loop
        self.queue = asyncio.Queue()
        self.sentences = chunksForSpeech(text)
        self.voice = voice
        self.speed = speed
        self.stop = stop
        self.started = time.monotonic()

    #hand one event to the event loop, ignored when the loop has closed at shutdown
    def put(self, item):
        try:
            self.loop.call_soon_threadsafe(self.queue.put_nowait, item)
        except RuntimeError:
            return

    def elapsedMs(self):
        return int((time.monotonic() - self.started) * 1000)


#runs one engine on its own thread, one job at a time, loads the model lazily and unloads it when idle
class Runner:

    def __init__(self, engine, idleS=300.0, clock=time.monotonic):
        self.engine = engine
        self.idleS = idleS
        self.clock = clock
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"la-tts-{engine.id}")
        self.lastUsed = clock()
        self.timer = None
        self.lock = threading.Lock()
        self.loadMs = None
        self.closed = False

    #remember the last use and start the idle timer again
    def touch(self):
        with self.lock:
            self.lastUsed = self.clock()
            if self.timer:
                self.timer.cancel()
            if self.closed:
                return
            self.timer = threading.Timer(self.idleS, self.idleCheck)
            self.timer.daemon = True
            self.timer.start()

    #the unload is a job on the same thread, so it never races a synthesis
    def idleCheck(self):
        try:
            self.pool.submit(self.unloadIfIdle)
        except RuntimeError:
            return

    def unloadIfIdle(self):
        if not self.engine.isLoaded():
            return
        if self.clock() - self.lastUsed < self.idleS * 0.98:
            return
        log.info("voice %s idle for %.0f s: unloading the model", self.engine.id, self.idleS)
        self.safeUnload()

    def safeUnload(self):
        try:
            self.engine.unload()
        except Exception:
            log.debug("voice %s unload failed", self.engine.id, exc_info=True)

    def close(self):
        with self.lock:
            self.closed = True
            if self.timer:
                self.timer.cancel()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.safeUnload()

    def ensureLoaded(self):
        if self.engine.isLoaded():
            return
        started = time.monotonic()
        self.engine.load()
        self.loadMs = int((time.monotonic() - started) * 1000)
        log.info("voice %s loaded in %d ms", self.engine.id, self.loadMs)

    #make every sentence of a job on the worker thread and hand the events over
    def runJob(self, job):
        try:
            if job.stop.is_set():
                job.put(("end", {"cancelled": True}))
                return
            loadedNow = not self.engine.isLoaded()
            self.ensureLoaded()
            self.engine.prepare(job.voice)
            loadMs = None
            if loadedNow:
                loadMs = self.loadMs
            header = {"sample_rate": self.engine.sampleRate, "loaded_now": loadedNow, "load_ms": loadMs,
                      "sentences": len(job.sentences)}
            job.put(("header", header))
            self.speakAll(job)
            job.put(("end", {"ms": job.elapsedMs(), "cancelled": job.stop.is_set()}))
        except EngineError as e:
            job.put(("error", str(e)))
        except Exception as e:
            #report the failure, never crash the worker
            log.exception("voice %s failed", self.engine.id)
            name = type(e).__name__
            job.put(("error", f"The {self.engine.label} voice failed ({name}). Check the terminal for details."))
        finally:
            self.touch()

    def speakAll(self, job):
        for i in range(len(job.sentences)):
            if job.stop.is_set():
                return
            for chunk in self.engine.stream(job.sentences[i], job.voice, job.speed, job.stop):
                if job.stop.is_set():
                    break
                audio = np.asarray(chunk, dtype=np.float32).reshape(-1)
                if audio.size:
                    job.put(("audio", audio))
            if not job.stop.is_set():
                job.put(("sentence", i))

    #the events of one request, header, audio and sentence ends, then end or error, leaving early sets stop
    async def stream(self, text, voice, speed, stop):
        job = SpeechJob(asyncio.get_running_loop(), text, voice, speed, stop)
        try:
            self.pool.submit(self.runJob, job)
        except RuntimeError:
            yield ("error", "The voice service is shutting down.")
            return
        try:
            while True:
                kind, value = await job.queue.get()
                yield kind, value
                if kind in ("end", "error"):
                    break
        finally:
            #the browser left or a newer request took over, the job stops at its next chunk
            stop.set()
