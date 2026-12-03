#finds which tools are installed, their paths and versions, results are cached
import asyncio
import importlib.metadata
import importlib.util
import os
import re
import shutil
import json
import sys
import time
from pathlib import Path

from ..config import projectRoot
from .process import runProcess

#folders where tools often live but that a gui started app may not have on its PATH
extraFolders = ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin")
#seconds a detection stays fresh
freshSeconds = 600
#the web folder whose node_modules hold the vendored bundles of browser tools
defaultWebDir = projectRoot / "web"


#the PATH used to look for tools
def defaultSearchPath():
    parts = []
    for part in os.environ.get("PATH", "").split(os.pathsep):
        if part and part not in parts:
            parts.append(part)
    #tools installed with pip into the app environment, such as manim, live next to its python
    here = os.path.dirname(sys.executable)
    for part in (here,) + extraFolders:
        if part not in parts:
            parts.append(part)
    #programs the installer unpacked into data/runtimes
    runtimes = projectRoot / "data" / "runtimes"
    if runtimes.is_dir():
        for child in sorted(runtimes.iterdir()):
            for sub in ("bin", "."):
                folder = str(child / sub)
                if folder not in parts and (child / sub).is_dir():
                    parts.append(folder)
    return os.pathsep.join(parts)


#the version text of a python package or an empty text
def packageVersion(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return ""
    except ValueError:
        return ""


#true when a python module can be imported, without importing it
def moduleFound(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


#looks for the commands and python modules each tool needs
class Detector:

    def __init__(self, searchPath=None, timeout=4.0, webDir=None):
        if searchPath is None:
            searchPath = defaultSearchPath()
        if webDir is None:
            webDir = defaultWebDir
        self.searchPath = searchPath
        self.timeout = timeout
        self.webDir = Path(webDir)
        self.results = {}

    #the version in the package.json of a vendored npm package or an empty text
    def bundleVersion(self, package):
        path = self.webDir / "node_modules" / package / "package.json"
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return ""
        version = data.get("version", "")
        if not isinstance(version, str):
            return ""
        return version

    #the version of an npm package in the lock file the prebuilt interface was built from, or an empty text
    def lockedVersion(self, package):
        try:
            data = json.loads((self.webDir / "package-lock.json").read_text("utf-8"))
        except (OSError, ValueError):
            return ""
        packages = data.get("packages") if isinstance(data, dict) else None
        if not isinstance(packages, dict):
            return ""
        entry = packages.get("node_modules/" + package)
        if not isinstance(entry, dict) or not isinstance(entry.get("version"), str):
            return ""
        return entry["version"]

    #true when the prebuilt interface in web/dist has the chunk of a browser tool, as a release ships it
    def builtChunk(self, name):
        if not name:
            return False
        assets = self.webDir / "dist" / "assets"
        try:
            for path in assets.glob(name + "-*.js"):
                if path.is_file():
                    return True
        except OSError:
            return False
        return False

    #a browser tool is installed when every file of its vendored bundle is inside the web folder, or when the
    #prebuilt interface already holds its chunk, so a download without node_modules has it too
    def checkBrowser(self, manifest):
        browser = manifest.get("browser", {})
        missing = []
        root = self.webDir.resolve()
        for name in browser.get("files", []):
            path = (root / name).resolve()
            #a name with .. must never reach outside the web folder
            if root not in path.parents or not path.is_file():
                missing.append(name)
        version = ""
        if not missing:
            version = self.bundleVersion(browser.get("package", ""))
        elif self.builtChunk(browser.get("built", "")):
            missing = []
            version = self.lockedVersion(browser.get("package", ""))
        status = {"installed": len(missing) == 0, "version": version, "commands": {}, "missing": missing,
                  "checkedAt": time.time()}
        self.results[manifest["id"]] = status
        return status

    #the full path of a command or None
    def findCommand(self, spec):
        found = None
        if self.searchPath:
            found = shutil.which(spec["name"], path=self.searchPath)
        if found:
            return found
        for path in spec.get("paths", []):
            if os.path.isabs(path) and os.path.isfile(path) and os.access(path, os.X_OK):
                return path
        return None

    #the version a command prints or an empty text
    async def commandVersion(self, path, spec):
        argv = [path]
        argv.extend(spec.get("versionArgs", ["--version"]))
        env = {"PATH": self.searchPath or "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": os.path.expanduser("~")}
        result = await runProcess(argv, cwd=None, env=env, timeout=self.timeout, outputCap=20000)
        text = result["stdout"] + "\n" + result["stderr"]
        match = re.search(spec.get("pattern", "([0-9]+[.][0-9.]+)"), text)
        if match is None:
            return ""
        return match.group(1)

    #check one tool now
    async def check(self, manifest):
        if manifest.get("runsIn") == "browser":
            return self.checkBrowser(manifest)
        detect = manifest.get("detect", {})
        missing = []
        commands = {}
        version = ""
        for spec in detect.get("commands", []):
            path = self.findCommand(spec)
            if path is None:
                missing.append(spec["name"])
                continue
            commands[spec["name"]] = path
        #versions are read only when every command is there, a missing tool costs nothing
        if not missing:
            for spec in detect.get("commands", []):
                found = await self.commandVersion(commands[spec["name"]], spec)
                if found and not version:
                    version = found
        for spec in detect.get("python", []):
            if not moduleFound(spec["module"]):
                missing.append(spec["module"])
                continue
            dist = spec.get("dist") or spec["module"].split(".")[0]
            found = packageVersion(dist)
            if found and not version:
                version = found
        status = {"installed": len(missing) == 0, "version": version, "commands": commands, "missing": missing,
                  "checkedAt": time.time()}
        self.results[manifest["id"]] = status
        return status

    #check every tool whose result is old, all at the same time
    async def detectAll(self, manifests, refresh=False):
        work = []
        for manifest in manifests:
            old = self.results.get(manifest["id"])
            if refresh or old is None or time.time() - old["checkedAt"] > freshSeconds:
                work.append(self.check(manifest))
        if work:
            await asyncio.gather(*work)
        return self.results

    #the last result of one tool or a not checked status
    def cached(self, toolId):
        status = self.results.get(toolId)
        if status is None:
            return {"installed": False, "version": "", "commands": {}, "missing": [], "checkedAt": 0}
        return status
