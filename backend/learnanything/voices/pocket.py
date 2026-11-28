#Pocket TTS (Kyutai, code MIT, weights CC-BY-4.0) through the pocket-tts package on PyTorch, optional
import importlib.util
import os
from pathlib import Path

import numpy as np

from .base import Engine
from .base import EngineError
from .base import Status
from .phonon import defaultVoiceOf
from .phonon import voiceMetas
from .store import engineDir
from .store import lockedVoices
from .store import statusFiles
from .store import verifyFiles

#config.yaml points at the two local files, the installer writes it
requiredFiles = ("model.safetensors", "tokenizer.json", "config.yaml")
#voice states kept in memory at once
maxStates = 6


#true when the pocket_tts package can be imported
def havePocket():
    try:
        return importlib.util.find_spec("pocket_tts") is not None
    except (ImportError, ValueError):
        return False


#pocket-tts 4.0.1, TTSModel.load_model(config), get_state_for_audio_prompt(path), generate_audio_stream(state, text)
class PocketEngine(Engine):
    id = "pocket"
    label = "Pocket TTS"
    installHint = "./start --get-voice pocket"

    def __init__(self, dataDir):
        super().__init__(dataDir)
        self.dir = engineDir(dataDir, "pocket")
        self.model = None
        self.states = {}
        self.files = {}

    def status(self):
        lock, why = statusFiles(self.dir, requiredFiles)
        if lock is None:
            if why == "not installed":
                text = f"Pocket TTS is not installed (optional). In Terminal: {self.installHint} "
                return Status(False, text + "(a few hundred MB, plus PyTorch).")
            return Status(False, f"Pocket TTS: {why}. Run {self.installHint} again.")
        locked = lockedVoices(lock, self.dir)
        if not locked:
            return Status(False, f"Pocket TTS is installed but has no voices. Run {self.installHint} again.")
        if not havePocket():
            text = "The Pocket TTS runtime (Python package pocket-tts) is missing."
            return Status(False, f"{text} Run {self.installHint}.")
        voices = voiceMetas(locked)
        detail = f"Pocket TTS (Kyutai, 100M), runs on this computer ({len(voices)} voices)."
        return Status(True, detail, voices, defaultVoiceOf(lock, voices))

    def isLoaded(self):
        return self.model is not None

    def load(self):
        status = self.status()
        if not status.installed:
            #rule 0: the engines contract reports load problems as EngineError
            raise EngineError(status.detail)
        lock = verifyFiles(self.dir, requiredFiles)
        config = (self.dir / "config.yaml").read_text("utf-8")
        if "://" in config:
            #rule 0: the same EngineError contract
            raise EngineError("Pocket TTS config.yaml names a remote file; run the install again.")
        #never fetch anything at run time
        os.environ["HF_HUB_OFFLINE"] = "1"
        try:
            from pocket_tts import TTSModel
        except ImportError as e:
            #rule 0: the same EngineError contract
            raise EngineError(f"The Pocket TTS runtime could not be loaded ({e}). Run {self.installHint}.") from e
        try:
            self.model = TTSModel.load_model(config=str(self.dir / "config.yaml"))
        except Exception as e:
            text = f"Pocket TTS could not load its model ({type(e).__name__}: {str(e)[:200]})."
            #rule 0: the same EngineError contract
            raise EngineError(text) from e
        self.sampleRate = int(self.model.sample_rate)
        self.files = {}
        for voice in lockedVoices(lock, self.dir):
            self.files[voice["id"]] = self.dir / voice["file"]
        self.states = {}

    def unload(self):
        self.model = None
        self.states = {}

    #the model state of a voice, the oldest one is dropped when too many are kept
    def stateFor(self, voice):
        state = self.states.get(voice)
        if state is not None:
            return state
        state = self.model.get_state_for_audio_prompt(Path(self.files[voice]))
        if len(self.states) >= maxStates:
            oldest = next(iter(self.states))
            self.states.pop(oldest)
        self.states[voice] = state
        return state

    def rawStream(self, sentence, voice, stop, speed=1.0):
        if self.model is None:
            #rule 0: the same EngineError contract
            raise EngineError("Pocket TTS is not loaded.")
        if voice not in self.files:
            #rule 0: the same EngineError contract
            raise EngineError(f"Pocket TTS has no voice called {voice!r}.")
        state = self.stateFor(voice)
        for tensor in self.model.generate_audio_stream(state, sentence, stop=stop):
            if stop.is_set():
                break
            if hasattr(tensor, "detach"):
                yield tensor.detach().cpu().numpy()
            else:
                yield np.asarray(tensor)
