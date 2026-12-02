#Piper (piper1-gpl, GPL-3.0 engine) run only as its own command in its own python, never imported here
import json
import subprocess
import tempfile

from .base import Engine
from .base import EngineError
from .base import Status
from .base import VoiceMeta
from .phonon import defaultVoiceOf
from .process import Deadline
from .process import endProcess
from .process import int16ToFloat
from .process import processEnv
from .process import runtimePython
from .process import runtimeReady
from .process import tailText
from .store import engineDir
from .store import lockedVoices
from .store import sha256File
from .store import statusFiles

#bytes of 16 bit audio read at once, a tenth of a second at 22 kHz
readBlock = 4410
sayTimeoutS = 60.0


#a piper voice label with its accent and gender, Cori (UK, female)
def piperLabel(voice):
    bits = []
    for key in ("accent", "gender"):
        if voice.get(key):
            bits.append(voice.get(key))
    name = str(voice.get("name") or voice["id"])
    if not bits:
        return name
    return f"{name} ({', '.join(bits)})"


#the sample rate and length scale a voice config asks for
def voiceSettings(config):
    rate = 22050
    scale = 1.0
    audio = config.get("audio")
    if isinstance(audio, dict) and isinstance(audio.get("sample_rate"), int):
        rate = audio["sample_rate"]
    inference = config.get("inference")
    if isinstance(inference, dict) and isinstance(inference.get("length_scale"), (int, float)):
        scale = float(inference["length_scale"])
    return rate, scale


#piper 1.8 reads lines on stdin and with --output-raw writes 16 bit mono audio to stdout as it is made
class PiperEngine(Engine):
    id = "piper"
    label = "Piper"
    installHint = "./start --get-voice piper"

    def __init__(self, dataDir):
        super().__init__(dataDir)
        self.dir = engineDir(dataDir, "piper")
        self.runtime = self.dir / "runtime"
        self.ready = False
        self.locked = {}
        self.checked = set()
        self.files = {}
        self.lengthScale = 1.0

    def status(self):
        lock, why = statusFiles(self.dir, ())
        if lock is None:
            if why == "not installed":
                text = f"Piper (fast, British and American voices) is not installed. In Terminal: {self.installHint}"
                return Status(False, text + " (about 65 MB per voice).")
            return Status(False, f"Piper: {why}. Run {self.installHint} again.")
        locked = self.voicesOf(lock)
        if not locked:
            return Status(False, f"Piper is installed but has no voices. Run {self.installHint} again.")
        if not runtimeReady(self.runtime):
            return Status(False, f"The Piper runtime is missing. Run {self.installHint}.")
        voices = []
        for voice in locked:
            voices.append(VoiceMeta(voice["id"], piperLabel(voice), voice.get("accent", ""), voice.get("gender", "")))
        detail = f"Piper, runs on this computer as its own program ({len(voices)} voices)."
        return Status(True, detail, voices, defaultVoiceOf(lock, voices))

    #locked voices whose model config is locked too
    def voicesOf(self, lock):
        out = []
        for voice in lockedVoices(lock, self.dir):
            if str(voice.get("config", "")) in lock["files"]:
                out.append(voice)
        return out

    def isLoaded(self):
        return self.ready

    def nativeSpeed(self):
        return True

    #nothing stays in memory, each sentence runs piper once, so loading only reads the lock
    def load(self):
        lock = statusFiles(self.dir, ())[0]
        status = self.status()
        if lock is None or not status.installed:
            #rule 0: the engines contract reports load problems as EngineError
            raise EngineError(status.detail)
        self.locked = {}
        for voice in self.voicesOf(lock):
            self.locked[voice["id"]] = voice
        self.files = lock["files"]
        self.checked = set()
        self.ready = True

    def unload(self):
        self.ready = False
        self.checked = set()

    #hash the voice files again before piper reads them, once per load
    def prepare(self, voice):
        entry = self.locked.get(voice)
        if entry is None:
            #rule 0: the same EngineError contract
            raise EngineError(f"Piper has no voice called {voice!r}.")
        if voice not in self.checked:
            for rel in (entry["file"], entry["config"]):
                if sha256File(self.dir / rel) != self.files[rel]["sha256"]:
                    text = f"{rel} does not match the checksum recorded when it was installed."
                    #rule 0: the same EngineError contract
                    raise EngineError(f"{text} Run the voice install again.")
            self.checked.add(voice)
        config = json.loads((self.dir / entry["config"]).read_text("utf-8"))
        self.sampleRate, self.lengthScale = voiceSettings(config)

    #the environment of the voice process, nothing of the app
    def environment(self):
        return processEnv(self.dir)

    #the piper command for one voice, the text goes on stdin and never on the command line
    def command(self, voice, speed):
        entry = self.locked[voice]
        argv = [str(runtimePython(self.runtime)), "-I", "-m", "piper", "-m", str(self.dir / entry["file"]),
                "-c", str(self.dir / entry["config"]), "--output-raw"]
        if abs(speed - 1.0) >= 0.01:
            argv.extend(["--length-scale", f"{self.lengthScale / speed:.3f}"])
        return argv

    def rawStream(self, sentence, voice, stop, speed=1.0):
        if not self.ready:
            #rule 0: the same EngineError contract
            raise EngineError("Piper is not loaded.")
        self.prepare(voice)
        errors = tempfile.TemporaryFile()
        try:
            proc = subprocess.Popen(self.command(voice, speed), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=errors, env=self.environment(), cwd=str(self.dir))
        except OSError as e:
            errors.close()
            #rule 0: the same EngineError contract
            raise EngineError(f"Piper could not start ({e.strerror or e}). Run {self.installHint}.") from e
        try:
            with Deadline(proc, sayTimeoutS) as deadline:
                yield from self.readAudio(proc, sentence, stop)
            if deadline.expired:
                #rule 0: the same EngineError contract
                raise EngineError("Piper took too long to finish a sentence.")
            code = proc.wait(sayTimeoutS)
            if code != 0 and not stop.is_set():
                errors.seek(0)
                why = tailText(errors.read().decode("utf-8", "replace"))
                #rule 0: the same EngineError contract
                raise EngineError(f"Piper failed (exit {code}): {why or 'no message'}")
        except subprocess.TimeoutExpired as e:
            #rule 0: the same EngineError contract
            raise EngineError("Piper took too long to finish a sentence.") from e
        finally:
            endProcess(proc)
            errors.close()

    #send the sentence and yield the audio as piper writes it, an odd byte waits for its partner
    def readAudio(self, proc, sentence, stop):
        try:
            proc.stdin.write((sentence + "\n").encode("utf-8"))
            proc.stdin.close()
        except OSError as e:
            #rule 0: the same EngineError contract
            raise EngineError(f"Piper stopped ({e.strerror or e}).") from e
        spare = b""
        block = proc.stdout.read1(readBlock)
        while block:
            if stop.is_set():
                return
            data = spare + block
            usable = len(data) - len(data) % 2
            spare = data[usable:]
            if usable:
                yield int16ToFloat(data[:usable])
            block = proc.stdout.read1(readBlock)
