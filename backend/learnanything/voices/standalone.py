#install the voices that run in a python of their own, Kitten TTS 0.8 and Piper, each in models/<engine>/runtime
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import hub
from .hub import InstallError
from .hub import Want
from .hub import destDirs
from .hub import fetchAll
from .hub import finish
from .hub import hubFiles
from .hub import lockedRevision
from .install import pipCommand
from .process import runtimePython
from .process import runtimeReady
from .store import readLock
from .store import voiceIdPattern

kittenVersion = "0.8.1"
#the official release wheel, not the unofficial kittentts on PyPI, hashed on 21 Nov 2026
kittenWheelUrl = "https://github.com/KittenML/KittenTTS/releases/download/0.8.1/kittentts-0.8.1-py3-none-any.whl"
kittenWheelName = "kittentts-0.8.1-py3-none-any.whl"
kittenWheelSha256 = "482a436c4f1f3192153710376e459ff3689517ebcda7c2b051e2fd4187b41851"
#the dependencies kittentts 0.8.1 declares, pinned to exact versions, their own dependencies are not hashed
kittenDeps = ("num2words==0.5.14", "spacy==3.8.18", "espeakng-loader==0.2.4", "misaki[en]==0.9.4",
              "onnxruntime==1.32.0", "soundfile==0.14.0", "huggingface-hub==2.4.0")
#misaki needs python older than 3.13 and onnxruntime 1.32 needs 3.11 or newer
kittenPythons = ("3.12", "3.11")
kittenRepo = "KittenML/kitten-tts-mini-0.8"
#a commit pin for the model repo, empty means the first install pins the commit main points at and records it
kittenRevision = ""
#the voices of Kitten 0.8 when its config has no aliases, all American English
kittenFallback = (("Bella", "female"), ("Jasper", "male"), ("Luna", "female"), ("Bruno", "male"),
                  ("Rosie", "female"), ("Hugo", "male"), ("Kiki", "female"), ("Leo", "male"))
kittenDefault = "Bella"
kittenCaps = {"config.json": (10, 1000000), "model.onnx": (5000000, 300000000), "voices.npz": (1000, 50000000)}

piperVersion = "1.8.0"
#sha256 of the piper-tts 1.8.0 wheels from the PyPI json api on 21 Nov 2026, the source archive is never used
piperHashes = (
    "98c7dd791b2be0f8732e5c9cefd86c54200ac0360e43c643c937bf18ac0e941a",
    "33e7425933e9290fe651ae127916ed1ca6104cfa3d94e9049295dd3a5c449382",
    "3f60c1917de6d8e8033f395878ad3f88f6dfee88a8b05f98971a275f76a38484",
    "25b4d3f31ff70c8fa7151908e00aaa5650cbdf16bca8fcf21299f3941b89a7d3",
    "5da9bfdb05dfe15da3536859d422e605483ffa6d2b3ec2c5b9593bae6b5aa6a4",
)
piperDeps = ("onnxruntime==1.32.0", "pathvalidate==3.3.1")
piperRepo = "rhasspy/piper-voices"
#a commit pin for the voices repo, empty means the first install pins the commit main points at and records it
piperRevision = ""
#english voices whose whole training chain is on permissive recordings (piper1-gpl docs/COMMERCIAL_USE.md, Nov 2026)
#lessac based and non commercial voices such as hfc_female and hfc_male are left out
piperVoices = (
    {"id": "en_GB-cori-medium", "path": "en/en_GB/cori/medium", "name": "Cori", "accent": "UK", "gender": "female"},
    {"id": "en_GB-alba-medium", "path": "en/en_GB/alba/medium", "name": "Alba", "accent": "Scottish",
     "gender": "female"},
    {"id": "en_GB-jenny_dioco-medium", "path": "en/en_GB/jenny_dioco/medium", "name": "Jenny (Dioco)",
     "accent": "UK", "gender": "female"},
    {"id": "en_US-joe-medium", "path": "en/en_US/joe/medium", "name": "Joe", "accent": "US", "gender": "male"},
    {"id": "en_US-norman-medium", "path": "en/en_US/norman/medium", "name": "Norman", "accent": "US",
     "gender": "male"},
    {"id": "en_US-kathleen-medium", "path": "en/en_US/kathleen/medium", "name": "Kathleen", "accent": "US",
     "gender": "female"},
)
piperDefault = "en_GB-cori-medium"
#a model card that names one of these is refused, a lessac or ryan base or a non commercial licence
refusedCardWords = ("lessac", "ryan", "by-nc", "non-commercial", "noncommercial", "research only")
piperCaps = {"onnx": (5000000, 150000000), "json": (100, 1000000), "card": (10, 200000)}


#run a command list, never a shell, and return its exit code
def run(cmd):
    return subprocess.run(cmd, check=False).returncode


#the trimmed output of a command, None when it fails
def capture(cmd):
    try:
        result = subprocess.run(cmd, check=False, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", "replace").strip()


#the major and minor version of a python, like 3.12
def pythonVersion(python):
    return capture([str(python), "-I", "-c", "import sys; print('%d.%d' % sys.version_info[:2])"])


#a package version inside a runtime python, None when it is not installed
def runtimePackage(python, name):
    code = f"import importlib.metadata as m; print(m.version({name!r}))"
    return capture([str(python), "-I", "-c", code])


#a python of one of the wanted versions on this computer, None when there is none
def findPython(versions):
    for version in versions:
        found = shutil.which(f"python{version}")
        if found and pythonVersion(found) == version:
            return found
    if pythonVersion(sys.executable) in versions:
        return sys.executable
    return None


#make or reuse the runtime folder, a python of its own in one of the wanted versions
def ensureRuntime(folder, versions):
    if folder.is_symlink():
        #rule 0: installers stop with InstallError, the command line prints the message
        raise InstallError(f"{folder} is a symbolic link; refusing to install through it.")
    python = runtimePython(folder)
    if runtimeReady(folder) and pythonVersion(python) in versions:
        print(f"  ok (already have) a Python {pythonVersion(python)} runtime in {folder}")
        return python
    if shutil.which("uv"):
        cmd = ["uv", "venv", "--clear", "--python", versions[0], str(folder)]
    else:
        base = findPython(versions)
        if base is None:
            wanted = " or ".join(versions)
            #rule 0: the same InstallError contract
            raise InstallError(f"This voice needs Python {wanted}. Install uv (https://docs.astral.sh/uv/) or "
                               f"python{versions[0]}, then run the install again.")
        cmd = [base, "-m", "venv", "--clear", str(folder)]
    print(f"  making a Python {versions[0]} runtime for this voice in {folder}")
    if run(cmd) != 0 or pythonVersion(python) not in versions:
        #rule 0: the same InstallError contract
        raise InstallError(f"Could not make the voice runtime. Run `{' '.join(cmd)}` to see why.")
    return python


#install packages into a runtime and check that the main one has its version
def runtimeInstall(python, args, name, version):
    cmd = pipCommand(python, args)
    if run(cmd) != 0:
        #rule 0: the same InstallError contract
        raise InstallError(f"Could not install {name} into the voice runtime. Run `{' '.join(cmd)}` to see why.")
    if runtimePackage(python, name) != version:
        #rule 0: the same InstallError contract
        raise InstallError(f"{name} {version} is not in the voice runtime after installing it.")


#download the kitten release wheel into a new folder and install it when its sha256 is the pinned one
def installKittenWheel(python, dest):
    if runtimePackage(python, "kittentts") == kittenVersion:
        print(f"  ok (already have) kittentts {kittenVersion}")
        return
    folder = tempfile.mkdtemp(prefix=".wheel-", dir=dest)
    try:
        wheel = Path(folder) / kittenWheelName
        print(f"  downloading {kittenWheelName}")
        hub.download(kittenWheelUrl, wheel, 1000000, quiet=True)
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        if digest != kittenWheelSha256:
            #rule 0: the same InstallError contract
            raise InstallError(f"SHA-256 mismatch for {kittenWheelName} (got {digest}). Deleted.")
        runtimeInstall(python, ["--no-deps", str(wheel)], "kittentts", kittenVersion)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


#the kitten voices from its config aliases, gender from the voice the alias names
def kittenVoiceList(config):
    aliases = config.get("voice_aliases")
    voices = []
    if isinstance(aliases, dict):
        for name in aliases:
            target = str(aliases[name])
            if not voiceIdPattern.match(str(name)):
                continue
            gender = ""
            if target.endswith("-f"):
                gender = "female"
            if target.endswith("-m"):
                gender = "male"
            voices.append({"id": name, "file": "voices.npz", "accent": "US", "gender": gender})
    if voices:
        return voices
    for name, gender in kittenFallback:
        voices.append({"id": name, "file": "voices.npz", "accent": "US", "gender": gender})
    return voices


#the commit to install from, the pinned one, else the one the last install recorded, else main
def revisionFor(pinned, old, repo):
    if pinned:
        return pinned
    recorded = lockedRevision(old, repo)
    if recorded:
        return recorded
    print(f"  (no commit pin for {repo} yet: pinning the commit main points at now, recorded in lock.json)")
    return "main"


#./start --get-voice kitten
def installKitten(dest):
    destDirs(dest, ())
    old = readLock(dest)
    python = ensureRuntime(dest / "runtime", kittenPythons)
    installKittenWheel(python, dest)
    print("  installing the pinned Kitten TTS dependencies into its runtime…")
    runtimeInstall(python, list(kittenDeps), "kittentts", kittenVersion)
    print("Checking the Kitten TTS 0.8 mini files on Hugging Face…")
    files = hubFiles(kittenRepo, revisionFor(kittenRevision, old, kittenRepo), dest)
    if "config.json" not in files:
        #rule 0: the same InstallError contract
        raise InstallError(f"{kittenRepo} has no config.json.")
    commit = files["config.json"].rev
    got = fetchAll(dest, [Want(files["config.json"], "config.json", kittenCaps["config.json"])], old)
    config = json.loads((dest / "config.json").read_text("utf-8"))
    modelName = str(config.get("model_file", ""))
    voicesName = str(config.get("voices", ""))
    if config.get("type") not in ("ONNX1", "ONNX2") or modelName not in files or voicesName not in files:
        #rule 0: the same InstallError contract
        raise InstallError("The Kitten TTS config.json is not the expected one (an ONNX model and a voices file).")
    wants = [Want(files[modelName], "model.onnx", kittenCaps["model.onnx"]),
             Want(files[voicesName], "voices.npz", kittenCaps["voices.npz"])]
    got.update(fetchAll(dest, wants, old))
    voices = kittenVoiceList(config)
    default = voices[0]["id"]
    for voice in voices:
        if voice["id"] == kittenDefault:
            default = kittenDefault
    python = runtimePython(dest / "runtime")
    extra = {"runtime": {"python": pythonVersion(python), "deps": list(kittenDeps)}}
    licence = "Apache-2.0 (Kitten TTS 0.8 code and weights)"
    return finish(dest, "kitten", got, {}, voices, default, ("kittentts", kittenVersion), [(kittenRepo, commit)],
                  licence, extra)


#install piper-tts with its pinned wheel hashes, then its two dependencies at exact versions
def installPiperRuntime(python):
    if runtimePackage(python, "piper-tts") == piperVersion:
        print(f"  ok (already have) piper-tts {piperVersion}")
        return
    fd, path = tempfile.mkstemp(prefix="la-req-", suffix=".txt")
    req = Path(path)
    parts = [f"piper-tts=={piperVersion}"]
    for digest in piperHashes:
        parts.append(f"--hash=sha256:{digest}")
    with open(fd, "w", encoding="utf-8") as f:
        f.write(" ".join(parts) + "\n")
    try:
        args = ["--require-hashes", "--no-deps", "--only-binary", ":all:", "-r", str(req)]
        runtimeInstall(python, args, "piper-tts", piperVersion)
    finally:
        req.unlink(missing_ok=True)
    runtimeInstall(python, list(piperDeps), "piper-tts", piperVersion)


#the reason a model card is refused, empty when it is fine
def cardProblem(text):
    lower = text.lower()
    for word in refusedCardWords:
        if word in lower:
            return f"its MODEL_CARD mentions {word}"
    return ""


#the wanted files of one voice, or the reason it is not in the repo
def piperWants(voice, files):
    base = f"{voice['path']}/{voice['id']}"
    card = f"{voice['path']}/MODEL_CARD"
    for path in (base + ".onnx", base + ".onnx.json", card):
        if path not in files:
            return None, f"{path} is not in {piperRepo}"
    small = [Want(files[base + ".onnx.json"], f"voices/{voice['id']}.onnx.json", piperCaps["json"]),
             Want(files[card], f"voices/{voice['id']}.MODEL_CARD", piperCaps["card"])]
    model = Want(files[base + ".onnx"], f"voices/{voice['id']}.onnx", piperCaps["onnx"])
    return (small, model), ""


#the reason a downloaded voice config or card rules the voice out, empty when it is fine
def piperVoiceProblem(dest, voice):
    card = (dest / f"voices/{voice['id']}.MODEL_CARD").read_text("utf-8", "replace")
    problem = cardProblem(card)
    if problem:
        return problem
    try:
        config = json.loads((dest / f"voices/{voice['id']}.onnx.json").read_text("utf-8"))
    except ValueError:
        return "its config is not JSON"
    language = config.get("language")
    code = ""
    if isinstance(language, dict):
        code = str(language.get("code", ""))
    if not code.startswith("en"):
        return "its config is not for English"
    return ""


#./start --get-voice piper
def installPiper(dest):
    destDirs(dest)
    old = readLock(dest)
    python = ensureRuntime(dest / "runtime", (pythonVersion(sys.executable) or "3",))
    installPiperRuntime(python)
    print("Checking the Piper voices on Hugging Face…")
    files = hubFiles(piperRepo, revisionFor(piperRevision, old, piperRepo), dest)
    commit = ""
    for path in files:
        commit = files[path].rev
        break
    chosen = []
    got = {}
    for voice in piperVoices:
        parts, why = piperWants(voice, files)
        if parts is None:
            print(f"  skipped {voice['id']}: {why}")
            continue
        small = fetchAll(dest, parts[0], old)
        problem = piperVoiceProblem(dest, voice)
        if problem:
            print(f"  skipped {voice['id']}: {problem}")
            for rel in small:
                hub.dropFile(dest / rel)
            continue
        got.update(small)
        chosen.append((voice, parts[1]))
    if not chosen:
        #rule 0: the same InstallError contract
        raise InstallError("None of the allowed Piper voices could be installed.")
    models = []
    for voice, model in chosen:
        models.append(model)
    got.update(fetchAll(dest, models, old))
    voices = []
    default = chosen[0][0]["id"]
    for voice, model in chosen:
        if voice["id"] == piperDefault:
            default = piperDefault
        voices.append({"id": voice["id"], "name": voice["name"], "file": f"voices/{voice['id']}.onnx",
                       "config": f"voices/{voice['id']}.onnx.json", "card": f"voices/{voice['id']}.MODEL_CARD",
                       "accent": voice["accent"], "gender": voice["gender"]})
    extra = {"runtime": {"python": pythonVersion(python), "deps": list(piperDeps)}}
    licence = "piper-tts GPL-3.0-or-later, run as its own program; each voice: see its MODEL_CARD"
    return finish(dest, "piper", got, {}, voices, default, ("piper-tts", piperVersion), [(piperRepo, commit)],
                  licence, extra)
