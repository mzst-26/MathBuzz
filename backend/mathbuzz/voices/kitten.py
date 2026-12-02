#Kitten TTS 0.8 (KittenML, Apache-2.0 code and weights) in its own python, kittenworker.py speaks for it
import json
import subprocess
from pathlib import Path

from .base import Engine
from .base import EngineError
from .base import Status
from .phonon import defaultVoiceOf
from .phonon import voiceMetas
from .process import Deadline
from .process import endProcess
from .process import float32Of
from .process import frameJson
from .process import processEnv
from .process import readFrame
from .process import runtimePython
from .process import runtimeReady
from .store import engineDir
from .store import lockedVoices
from .store import statusFiles
from .store import verifyFiles

#the installer saves the upstream files under these names
requiredFiles = ("config.json", "model.onnx", "voices.npz")
workerScript = Path(__file__).with_name("kittenworker.py")
#seconds the worker may take to load the model, and to speak one sentence
loadTimeoutS = 120.0
sayTimeoutS = 60.0


#Kitten runs in models/kitten/runtime, a python of its own, because its phonemizer needs python 3.12 or older
class KittenEngine(Engine):
    id = "kitten"
    label = "Kitten TTS"
    installHint = "./start --get-voice kitten"

    def __init__(self, dataDir):
        super().__init__(dataDir)
        self.dir = engineDir(dataDir, "kitten")
        self.runtime = self.dir / "runtime"
        self.proc = None
        self.voices = set()

    def status(self):
        lock, why = statusFiles(self.dir, requiredFiles)
        if lock is None:
            if why == "not installed":
                text = f"Kitten TTS (small and quick, US English) is not installed. In Terminal: {self.installHint}"
                return Status(False, text + " (about 80 MB plus its own runtime).")
            return Status(False, f"Kitten TTS: {why}. Run {self.installHint} again.")
        locked = lockedVoices(lock, self.dir)
        if not locked:
            return Status(False, f"Kitten TTS is installed but has no voices. Run {self.installHint} again.")
        if not runtimeReady(self.runtime):
            return Status(False, f"The Kitten TTS runtime is missing. Run {self.installHint}.")
        voices = voiceMetas(locked)
        detail = f"Kitten TTS 0.8 mini, runs on this computer ({len(voices)} voices, US English)."
        return Status(True, detail, voices, defaultVoiceOf(lock, voices))

    def isLoaded(self):
        return self.proc is not None and self.proc.poll() is None

    def nativeSpeed(self):
        return True

    #the environment of the voice process, nothing of the app
    def environment(self):
        return processEnv(self.dir)

    #the command that starts the worker, tests swap the python
    def command(self):
        return [str(runtimePython(self.runtime)), "-I", str(workerScript), str(self.dir)]

    def load(self):
        status = self.status()
        if not status.installed:
            #rule 0: the engines contract reports load problems as EngineError
            raise EngineError(status.detail)
        #fail closed before the worker reads anything
        verifyFiles(self.dir, requiredFiles)
        self.voices = set()
        for voice in status.voices:
            self.voices.add(voice.id)
        try:
            proc = subprocess.Popen(self.command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, env=self.environment(), cwd=str(self.dir))
        except OSError as e:
            #rule 0: the same EngineError contract
            raise EngineError(f"Kitten TTS could not start ({e.strerror or e}). Run {self.installHint}.") from e
        with Deadline(proc, loadTimeoutS) as deadline:
            kind, payload = readFrame(proc.stdout)
        if kind != b"R":
            endProcess(proc)
            detail = "it stopped while loading"
            if deadline.expired:
                detail = f"it took longer than {loadTimeoutS:g} s to load"
            if kind == b"X":
                detail = frameJson(payload).get("detail", detail)
            #rule 0: the same EngineError contract
            raise EngineError(f"Kitten TTS could not load: {detail}")
        self.sampleRate = int(frameJson(payload).get("sample_rate", 24000))
        self.proc = proc

    def unload(self):
        proc = self.proc
        self.proc = None
        if proc is None:
            return
        try:
            proc.stdin.close()
        except OSError:
            pass
        endProcess(proc)

    #read the rest of an answer nobody wants any more, true when the worker is back in step
    def drain(self):
        if not self.isLoaded():
            return False
        try:
            with Deadline(self.proc, 5.0):
                kind, payload = readFrame(self.proc.stdout)
                while kind == b"A":
                    kind, payload = readFrame(self.proc.stdout)
        except OSError:
            return False
        return kind in (b"E", b"X")

    #send one sentence and read frames until its end, the worker answers one request at a time
    def rawStream(self, sentence, voice, stop, speed=1.0):
        if not self.isLoaded():
            #rule 0: the same EngineError contract
            raise EngineError("Kitten TTS is not loaded.")
        if voice not in self.voices:
            #rule 0: the same EngineError contract
            raise EngineError(f"Kitten TTS has no voice called {voice!r}.")
        request = json.dumps({"text": sentence, "voice": voice, "speed": speed}) + "\n"
        finished = False
        try:
            self.proc.stdin.write(request.encode("utf-8"))
            self.proc.stdin.flush()
            with Deadline(self.proc, sayTimeoutS):
                kind, payload = readFrame(self.proc.stdout)
                while kind == b"A":
                    if not stop.is_set():
                        yield float32Of(payload)
                    kind, payload = readFrame(self.proc.stdout)
            if kind == b"X":
                finished = True
                #rule 0: the same EngineError contract
                raise EngineError(frameJson(payload).get("detail", "Kitten TTS failed."))
            finished = kind == b"E"
        except OSError as e:
            #rule 0: the same EngineError contract
            raise EngineError(f"Kitten TTS stopped ({e.strerror or e}).") from e
        finally:
            #a worker out of step with its answers is started again next time
            if not finished and not self.drain():
                self.unload()
        if not finished:
            #rule 0: the same EngineError contract
            raise EngineError("Kitten TTS stopped while speaking.")
