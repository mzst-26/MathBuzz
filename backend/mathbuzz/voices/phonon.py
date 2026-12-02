#Phonon 31m (Gradium, Apache-2.0 weights and voices) through the ptts package, a Rust runtime without PyTorch
import importlib.util
import os

from .base import Engine
from .base import EngineError
from .base import Status
from .base import VoiceMeta
from .store import engineDir
from .store import lockedVoices
from .store import statusFiles
from .store import verifyFiles

#the files ptts needs in a local model folder, model.q8.gguf is picked by quant q8
requiredFiles = ("config.json", "tokenizer.json", "model.q8.gguf")
maxThreads = 4


#true when the ptts package can be imported
def havePtts():
    try:
        return importlib.util.find_spec("ptts") is not None
    except (ImportError, ValueError):
        return False


#a voice label with its accent and gender, Maeve (UK, female)
def labelOf(voice):
    bits = []
    for key in ("accent", "gender"):
        if voice.get(key):
            bits.append(voice.get(key))
    if not bits:
        return str(voice["id"])
    return f"{voice['id']} ({', '.join(bits)})"


#the voice list of a lock as VoiceMeta objects
def voiceMetas(locked):
    voices = []
    for voice in locked:
        voices.append(VoiceMeta(voice["id"], labelOf(voice), voice.get("accent", ""), voice.get("gender", "")))
    return voices


#the default voice of a lock when it is one of the voices, else the first voice
def defaultVoiceOf(lock, voices):
    wanted = lock.get("default_voice")
    for voice in voices:
        if voice.id == wanted:
            return wanted
    return voices[0].id


#ptts 0.7.1, TTS(model_dir, lang, quant, voice_catalog) never downloads with a local path, stream(text, voice=name)
class PhononEngine(Engine):
    id = "phonon"
    label = "Phonon"
    installHint = "./start --get-voice phonon"
    #ptts sizes one global thread pool the first time, so the count is set once per process
    threadsSet = False

    def __init__(self, dataDir):
        super().__init__(dataDir)
        self.dir = engineDir(dataDir, "phonon")
        self.tts = None
        self.known = set()

    def status(self):
        lock, why = statusFiles(self.dir, requiredFiles)
        if lock is None:
            if why == "not installed":
                text = "Phonon (the most natural voice) is not installed. In Terminal: "
                return Status(False, f"{text}{self.installHint} (about 70 MB).")
            return Status(False, f"Phonon: {why}. Run {self.installHint} again.")
        locked = lockedVoices(lock, self.dir)
        if not locked:
            return Status(False, f"Phonon is installed but has no voices. Run {self.installHint} again.")
        if not havePtts():
            return Status(False, f"The Phonon runtime (Python package ptts) is missing. Run {self.installHint}.")
        voices = voiceMetas(locked)
        mb = round(lock["files"]["model.q8.gguf"]["size"] / 1e6)
        detail = f"Phonon 31m, runs on this computer ({mb} MB model, {len(voices)} voices)."
        return Status(True, detail, voices, defaultVoiceOf(lock, voices))

    def isLoaded(self):
        return self.tts is not None

    def setThreads(self, ptts):
        if PhononEngine.threadsSet:
            return
        count = max(1, min(maxThreads, os.cpu_count() or 2))
        try:
            ptts.set_num_threads(count)
        except Exception:
            pass
        PhononEngine.threadsSet = True

    def load(self):
        status = self.status()
        if not status.installed:
            #rule 0: the engines contract reports load problems as EngineError
            raise EngineError(status.detail)
        #fail closed before the native runtime reads anything
        verifyFiles(self.dir, requiredFiles)
        try:
            import ptts
        except ImportError as e:
            #rule 0: the same EngineError contract
            raise EngineError(f"The Phonon runtime could not be loaded ({e}). Run {self.installHint}.") from e
        self.setThreads(ptts)
        options = {"lang": "en", "quant": "q8"}
        catalog = self.dir / "voices.jsonl"
        if catalog.is_file():
            options["voice_catalog"] = str(catalog)
        try:
            tts = ptts.TTS(str(self.dir), **options)
        except Exception as e:
            #rule 0: the same EngineError contract
            raise EngineError(f"Phonon could not load its model ({type(e).__name__}: {str(e)[:200]}).") from e
        self.tts = tts
        self.sampleRate = int(tts.sample_rate)
        self.known = set(tts.voices)

    def unload(self):
        self.tts = None
        self.known = set()

    def rawStream(self, sentence, voice, stop, speed=1.0):
        if self.tts is None:
            #rule 0: the same EngineError contract
            raise EngineError("Phonon is not loaded.")
        #never let ptts look a name up in an online catalog
        if voice not in self.known:
            #rule 0: the same EngineError contract
            raise EngineError(f"Phonon has no voice called {voice!r}.")
        with self.tts.stream(sentence, voice=voice) as audio:
            for chunk in audio:
                if stop.is_set():
                    break
                yield chunk
