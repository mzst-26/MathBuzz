#finds out which components are installed, tools, voices, models and runtimes
import os
from pathlib import Path

from ..tools.detect import Detector
from ..tools.detect import defaultSearchPath
from ..voice import voiceStatus
from ..voices.service import defaultEngines
from .ollama import OllamaError
from .ollama import hasModel


#the ollama program, on the path, in the app runtimes folder or where the system installers put it
def ollamaBinary(env):
    found = env.which("ollama")
    if found:
        return found
    names = ["ollama.exe", "ollama"]
    folders = [env.runtimesDir() / "ollama" / "bin"]
    if env.os == "macos":
        folders.append(Path("/Applications/Ollama.app/Contents/Resources"))
    local = os.environ.get("LOCALAPPDATA")
    if local and env.os == "windows":
        folders.append(Path(local) / "Programs" / "Ollama")
    for folder in folders:
        for name in names:
            path = folder / name
            if path.is_file():
                return str(path)
    return None


#the folders of programs the app installed itself, so tools in them are found
def runtimeFolders(env):
    out = []
    base = env.runtimesDir()
    if base.is_dir():
        for child in sorted(base.iterdir()):
            for sub in ("bin", "."):
                folder = child / sub
                if folder.is_dir():
                    out.append(str(folder))
    return out


class Status:

    def __init__(self, env, ollama, detectorFactory=None):
        self.env = env
        self.ollama = ollama
        self.detector = None
        #builds the tool detector for a search path, tests give a fake one
        if detectorFactory is None:
            detectorFactory = Detector
        self.detectorFactory = detectorFactory

    #the tool detector, its search path includes the portable programs of the app
    def toolDetector(self):
        path = defaultSearchPath()
        for folder in runtimeFolders(self.env):
            path = folder + os.pathsep + path
        if self.detector is None or self.detector.searchPath != path:
            self.detector = self.detectorFactory(searchPath=path)
        return self.detector

    #the model names Ollama has, an empty list when it is not running
    def modelNames(self):
        try:
            return self.ollama.tags()
        except (OllamaError, ValueError):
            return []

    #true when the named voice engine is installed
    def voiceInstalled(self, engine):
        if engine == "kokoro":
            return bool(voiceStatus(self.env.dataDir).get("installed"))
        engines = defaultEngines(self.env.dataDir)
        if engine not in engines:
            return False
        return bool(engines[engine].status().installed)

    #the status of one component, names are the model names already read
    async def one(self, component, names=None):
        kind = component["kind"]
        if kind == "tool":
            result = await self.toolDetector().check(component["manifest"])
            return {"installed": result["installed"], "version": result["version"]}
        if kind == "voice":
            return {"installed": self.voiceInstalled(component["engine"]), "version": ""}
        if kind == "model":
            if names is None:
                names = self.modelNames()
            return {"installed": hasModel(names, component["model"]), "version": ""}
        if kind == "runtime":
            found = ollamaBinary(self.env) is not None
            return {"installed": found, "version": ""}
        return {"installed": False, "version": ""}

    #the status of many components, Ollama is asked once
    async def many(self, components):
        names = self.modelNames()
        out = {}
        for item in components:
            out[item["id"]] = await self.one(item, names)
        return out
