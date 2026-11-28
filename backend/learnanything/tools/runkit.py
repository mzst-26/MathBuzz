#shared helpers for the run files of the export, document, audio and office tools
import importlib.util
import os
import re
import shutil
import sys

from .artifacts import ArtifactStore
from .artifacts import namePattern
from .process import safePath

#the folders inside the data folder that file references may point into
artifactsFolder = "artifacts"
uploadsFolder = "uploads"
exportFolder = "export"
#one segment of an upload or export path, it must start with a letter or digit so dot dot never fits
segmentPattern = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,59}$")
#a loaded helper module is kept by its path
loadedModules = {}
#the programs a tool may start inside the sandbox besides its own folder, such as shell launchers
systemRoots = ["/bin", "/usr/bin"]


#the data folder of the app, call may carry it, else the LA_DATA_DIR variable is used, empty when unknown
def dataDirOf(call):
    found = ""
    if call:
        found = call.get("dataDir") or ""
    if not found:
        found = os.environ.get("LA_DATA_DIR", "")
    return str(found)


#a python file loaded by its path and kept, used for helper modules next to a run file
def loadModule(path, name):
    if path in loadedModules:
        return loadedModules[path]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    loadedModules[path] = module
    return module


#true when a path is the folder itself or inside it, symlinks are resolved first
def underFolder(path, folder):
    real = os.path.realpath(path)
    base = os.path.realpath(folder)
    return real == base or real.startswith(base.rstrip(os.sep) + os.sep)


#the real path of a file a call refers to, an empty text when it is missing or not allowed
#a reference is {"artifact": hash, "name": file} for a tool output or {"upload": "file.ext"} for an uploaded file
def resolveRef(ref, dataDir):
    if not dataDir or not isinstance(ref, dict):
        return ""
    if ref.get("artifact"):
        store = ArtifactStore(os.path.join(dataDir, artifactsFolder))
        found = store.filePath(ref["artifact"], ref.get("name"))
        if found is None:
            return ""
        return str(found)
    upload = ref.get("upload")
    if not isinstance(upload, str):
        return ""
    parts = upload.split("/")
    for part in parts:
        if not segmentPattern.match(part):
            return ""
    root = os.path.join(dataDir, uploadsFolder)
    path = os.path.join(root, *parts)
    if os.path.islink(path) or not os.path.isfile(path) or not underFolder(path, root):
        return ""
    return os.path.realpath(path)


#the file name a reference has, used to read its extension
def refName(ref):
    if ref.get("artifact"):
        return str(ref.get("name", ""))
    return str(ref.get("upload", "")).split("/")[-1]


#the problems of one file reference, an empty list when the file can be used
def refProblems(ref, call, label, extensions=None):
    dataDir = dataDirOf(call)
    if not dataDir:
        return [f"{label} needs the app data folder, which this call does not know"]
    if not resolveRef(ref, dataDir):
        return [f"{label} was not found in the artefacts or uploads"]
    if extensions:
        suffix = os.path.splitext(refName(ref))[1].lower()
        if suffix not in extensions:
            return [f"{label} must be one of {', '.join(extensions)}"]
    return []


#copy a referenced file into a folder under a safe new name, return the new path or an empty text
def stageRef(ref, dataDir, folder, base):
    source = resolveRef(ref, dataDir)
    if not source:
        return ""
    suffix = os.path.splitext(refName(ref))[1].lower()
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, base + suffix)
    shutil.copyfile(source, target)
    return target


#the folder export tools may write into, LA_EXPORT_DIR wins, else the export folder of the data folder
def exportRootOf(call):
    chosen = os.environ.get("LA_EXPORT_DIR", "")
    if chosen:
        return chosen
    dataDir = dataDirOf(call)
    if not dataDir:
        return ""
    return os.path.join(dataDir, exportFolder)


#the problems of a relative folder path that must stay under the export folder
def exportProblems(relative, call):
    root = exportRootOf(call)
    if not root:
        return ["exportTo needs the app data folder, which this call does not know"]
    for part in relative.split("/"):
        if not segmentPattern.match(part):
            return [f"exportTo has a part that is not allowed: {part}"]
    target = os.path.join(root, *relative.split("/"))
    if not underFolder(target, root):
        return ["exportTo must stay inside the export folder"]
    return []


#the path of a command by name, looked up on the tool path
def findCommand(name, call=None):
    if call:
        known = call.get("commands", {}).get(name)
        if known:
            return known
    search = os.environ.get("PATH", "") + os.pathsep + safePath + os.pathsep + os.path.dirname(sys.executable)
    return shutil.which(name, path=search)


#the folders a sandboxed program needs to read, the install folder of a command and its libraries
def installRoots(commandPath):
    if not commandPath:
        return []
    real = os.path.realpath(commandPath)
    for prefix in ("/opt/homebrew", "/usr/local"):
        if real.startswith(prefix + os.sep):
            return [prefix]
    marker = ".app" + os.sep
    if marker in real:
        return [real.split(marker)[0] + ".app"]
    return [os.path.dirname(os.path.dirname(real))]


#the folders a python worker reads in the sandbox, python itself and the packages it imports
def pythonRoots(modules):
    roots = [sys.prefix, sys.base_prefix]
    for name in modules:
        spec = importlib.util.find_spec(name)
        if spec is None or not spec.origin:
            continue
        folder = os.path.dirname(os.path.dirname(spec.origin))
        if folder not in roots:
            roots.append(folder)
    return roots


#text with every character of the list changed to a dash and cut to a length, for file names
def safeFileName(text, limit=60):
    keep = []
    for char in str(text):
        if char.isalnum() or char in "._-":
            keep.append(char)
        else:
            keep.append("-")
    name = "".join(keep).strip("-.")
    if not name:
        name = "file"
    return name[:limit]


#true when a file name fits what the artefact store serves
def servableName(name):
    return bool(namePattern.match(name))
