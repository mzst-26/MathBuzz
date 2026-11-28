#install the server voices phonon and pocket, pinned runtime package plus pinned Hugging Face files checked by hash
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .hub import InstallError
from .hub import Want
from .hub import destDirs
from .hub import fetchAll
from .hub import finish
from .hub import hubFiles
from .hub import hubUrl as hubUrl
from .store import readLock
from .store import regular
from .store import safeRel
from .store import voiceIdPattern

pttsVersion = "0.7.1"
#the same commits as ptts.DEFAULT_MODEL and ptts.DEFAULT_VOICE_CATALOG
phononModel = ("gradium/phonon-31m-en", "92741c5b07d085ff840e26fea8ce43110b87852f")
phononVoices = ("gradium/phonon-voices", "da6c9ec0d47be8df5c87c730a3aa97187f3229c3")
#three UK and three US voices of each gender, metadata in voices.jsonl wins when present
phononCurated = [
    ("Maeve", "UK", "female"), ("Freya", "UK", "female"), ("Pippa", "UK", "female"),
    ("Alfie", "UK", "male"), ("Hugh", "UK", "male"), ("Edwin", "UK", "male"),
    ("Zoey", "US", "female"), ("Juniper", "US", "female"), ("Everly", "US", "female"),
    ("Easton", "US", "male"), ("Micah", "US", "male"), ("Trevor", "US", "male"),
]
phononDefault = "Maeve"

pocketVersion = "4.0.1"
pocketRepo = "kyutai/pocket-tts-without-voice-cloning"
#weights and embeddings, and the tokenizer, as pinned in pocket-tts 4.0.1
pocketRev = "a7056f505a4a8ca72d8b5fb1440071d6f1a35739"
pocketTokRev = "00eac05ed3d16bdc3f6b5d598874019c34a89214"
#english preset voices, accents from the VCTK speaker list where the voice comes from VCTK
pocketCurated = [
    ("alba", "", "female"), ("anna", "UK", "female"), ("vera", "UK", "female"), ("fantine", "UK", "female"),
    ("charles", "UK", "male"), ("paul", "UK", "male"), ("mary", "US", "female"), ("eve", "US", "female"),
    ("george", "US", "male"), ("michael", "US", "male"),
]
pocketDefault = "anna"

#smallest and largest bytes allowed per kind of file
caps = {
    "config.json": (100, 1000000), "tokenizer.json": (1000, 30000000),
    "model.q8.gguf": (20000000, 250000000), "default-voice.safetensors": (1000, 8000000),
    "voices.jsonl": (10, 5000000), "voice": (1000, 8000000), "model.safetensors": (50000000, 1500000000),
}
locales = {"en-gb": "UK", "en-us": "US", "en-au": "Australian", "en-ie": "Irish", "en-ca": "Canadian"}
pocketKeys = re.compile(r"^(\s*)(weights_path|weights_path_without_voice_cloning|tokenizer_path):\s*hf://\S+\s*$")

#sha256 of every published wheel of the pinned runtime packages, from the PyPI json api on 21 Nov 2026
pinnedHashes = {
    ("ptts", "0.7.1"): (
        "97bebb4eb58835bec018861dc83d935832e8edba0ca2d2dd12d6f7dfa2442067",
        "24889bd3949e5e4052c9e2668efb98f10edacea60193ffb2dbda354d96829169",
        "285a92ed714701b0517721dae615a99bfa08de63b37d2e86df3c4ee7222467a8",
        "d6012027be3bc3a6a30b7db829a6a95b94b7ce010c4e3ea338d1c68690150a37",
        "9e09bb7ce7c36377f51cdd7bd03922c1dc57cfcafd3b35856b1cae7443a5424a",
        "9eaa7c837d3cf8096d6a9d46a3710346f8b81327c7ebefe6d0f7a627464cc888",
        "43cfa7e4268bbbaff1344a737286eebd596dd795176c1402a0f57b0d4a794c3c",
        "f531edc15a20c23bcc16c18288e64e9018b225383cd3d146405a797bc60ce60a",
    ),
}


#run a command list, never a shell, and return its exit code
def run(cmd):
    return subprocess.run(cmd, check=False).returncode


#the installed version of a package in this python, None when it is not installed
def packageVersion(name):
    importlib.invalidate_caches()
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


#a requirements file with the pinned hashes of a package, the caller deletes it
def hashedRequirements(spec, hashes):
    fd, tmp = tempfile.mkstemp(prefix="la-req-", suffix=".txt")
    parts = [spec]
    for digest in hashes:
        parts.append(f"--hash=sha256:{digest}")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(" ".join(parts) + "\n")
    return Path(tmp)


#the pip or uv install command for a python
def pipCommand(python, args):
    if shutil.which("uv"):
        cmd = ["uv", "pip", "install", "--python", str(python)]
    else:
        cmd = [str(python), "-m", "pip", "install"]
    cmd.extend(args)
    return cmd


#install name==version unless it is already that version, a package with pinned hashes is installed with them
def ensurePackage(name, version, extraArgs=()):
    if packageVersion(name) == version:
        print(f"  ok (already have) {name} {version}")
        return
    spec = f"{name}=={version}"
    print(f"  installing {spec} into the app's Python environment…")
    hashes = pinnedHashes.get((name, version))
    req = None
    if hashes:
        req = hashedRequirements(spec, hashes)
        args = ["--require-hashes", "--no-deps", "--only-binary", ":all:", "-r", str(req)]
    else:
        args = [spec]
    args.extend(extraArgs)
    cmd = pipCommand(sys.executable, args)
    try:
        if run(cmd) != 0 or packageVersion(name) != version:
            #rule 0: installers stop with InstallError, the command line prints the message
            raise InstallError(f"Could not install {spec}. Run `{' '.join(cmd)}` to see why.")
    finally:
        if req is not None:
            req.unlink(missing_ok=True)


#the lines of a jsonl catalog that are json objects
def catalogLines(raw):
    out = []
    lines = raw.decode("utf-8", "replace").splitlines()
    for line in lines[:20000]:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


#one curated phonon voice from its catalog entry, None when it is missing or unsafe
def phononVoice(entry, vfiles, name, accent, gender):
    if not entry:
        return None
    filename = str(entry.get("filename", ""))
    if not safeRel(filename) or not filename.endswith(".safetensors") or filename not in vfiles:
        return None
    if not str(entry.get("language", "en")).lower().startswith("en"):
        return None
    locale = str(entry.get("locale", "")).lower().replace("_", "-")
    found = str(entry.get("gender", "")).lower()
    if found not in ("female", "male"):
        found = gender
    return {"id": name, "file": f"voices/{name}.safetensors", "src": filename,
            "accent": locales.get(locale, accent) or accent, "gender": found,
            "description": str(entry.get("description", ""))[:200], "voice_id": str(entry.get("voice_id", ""))[:64]}


#the curated voices found in the catalog, and the names that were not
def phononChoices(entries, vfiles, curated):
    byName = {}
    for entry in entries:
        byName[str(entry.get("name", "")).lower()] = entry
    voices = []
    missing = []
    for name, accent, gender in curated:
        voice = phononVoice(byName.get(name.lower()), vfiles, name, accent, gender)
        if voice is None:
            missing.append(name)
        else:
            voices.append(voice)
    return voices, missing


#the voices.jsonl ptts reads, only the installed voices so it never looks online
def localCatalog(voices):
    lines = []
    for voice in voices:
        entry = {"name": voice["id"], "filename": voice["file"], "language": "en", "description": voice["description"]}
        lines.append(json.dumps(entry))
    return "\n".join(lines) + "\n"


#the model files phonon needs
def phononWants(model):
    for need in ("config.json", "tokenizer.json", "model.q8.gguf"):
        if need not in model:
            #rule 0: the same InstallError contract
            raise InstallError(f"{need} is not in {phononModel[0]} at the pinned commit.")
    wants = []
    for path in ("config.json", "tokenizer.json", "model.q8.gguf"):
        wants.append(Want(model[path], path, caps[path]))
    if "default-voice.safetensors" in model:
        name = "default-voice.safetensors"
        wants.append(Want(model[name], name, caps[name]))
    return wants


#./start --get-voice phonon
def installPhonon(dest, curated=None):
    if curated is None:
        curated = phononCurated
    ensurePackage("ptts", pttsVersion)
    destDirs(dest)
    old = readLock(dest)
    print("Checking the pinned Phonon 31m files on Hugging Face…")
    model = hubFiles(phononModel[0], phononModel[1], dest)
    wants = phononWants(model)
    vfiles = hubFiles(phononVoices[0], phononVoices[1], dest)
    if "voices.jsonl" not in vfiles:
        #rule 0: the same InstallError contract
        raise InstallError("The Phonon voice catalog has no voices.jsonl at the pinned commit.")
    catalogWant = Want(vfiles["voices.jsonl"], "catalog-full.jsonl", caps["voices.jsonl"])
    catalog = fetchAll(dest, [catalogWant], old)
    entries = catalogLines((dest / "catalog-full.jsonl").read_bytes())
    voices, missing = phononChoices(entries, vfiles, curated)
    if not voices:
        #rule 0: the same InstallError contract
        raise InstallError("None of the chosen Phonon voices is in the catalog at the pinned commit.")
    if missing:
        print(f"  (not in the catalog, skipped: {', '.join(missing)})")
    for voice in voices:
        wants.append(Want(vfiles[voice["src"]], voice["file"], caps["voice"]))
    files = fetchAll(dest, wants, old)
    files.update(catalog)
    default = voices[0]["id"]
    public = []
    for voice in voices:
        if voice["id"] == phononDefault:
            default = phononDefault
        entry = {}
        for key in ("id", "file", "accent", "gender", "description"):
            entry[key] = voice[key]
        public.append(entry)
    made = {"voices.jsonl": localCatalog(voices).encode()}
    licence = "Apache-2.0 (Phonon 31m and its voices)"
    return finish(dest, "phonon", files, made, public, default, ("ptts", pttsVersion), [phononModel, phononVoices],
                  licence)


#a path as a single quoted yaml string
def yamlString(path):
    return "'" + str(path).replace("'", "''") + "'"


#the packaged english.yaml with its three hf:// references pointed at the local files
def pocketConfig(template, model, tokenizer):
    out = []
    done = {"weights_path": 0, "weights_path_without_voice_cloning": 0, "tokenizer_path": 0}
    for line in template.splitlines():
        match = pocketKeys.match(line)
        if match:
            key = match.group(2)
            done[key] += 1
            target = model
            if key == "tokenizer_path":
                target = tokenizer
            line = f"{match.group(1)}{key}: {yamlString(target)}"
        out.append(line)
    text = "\n".join(out) + "\n"
    unexpected = "hf://" in text
    for key in done:
        if done[key] != 1:
            unexpected = True
    if unexpected:
        #rule 0: the same InstallError contract
        raise InstallError("pocket-tts's english.yaml is not the expected one (is the pinned version installed?).")
    return text


#the english.yaml shipped in the installed pocket-tts package
def pocketTemplate():
    spec = importlib.util.find_spec("pocket_tts")
    if spec is None or not spec.submodule_search_locations:
        #rule 0: the same InstallError contract
        raise InstallError("pocket-tts is not importable after installing it.")
    folder = Path(next(iter(spec.submodule_search_locations)))
    path = folder / "config" / "english.yaml"
    if regular(path) is None:
        #rule 0: the same InstallError contract
        raise InstallError("pocket-tts has no config/english.yaml.")
    return path.read_text("utf-8")


#./start --get-voice pocket
def installPocket(dest, curated=None):
    if curated is None:
        curated = pocketCurated
    extra = ()
    #the cpu torch index is only added on linux, macos needs no extra index
    if sys.platform.startswith("linux"):
        extra = ("--extra-index-url", "https://download.pytorch.org/whl/cpu")
    ensurePackage("pocket-tts", pocketVersion, extra)
    destDirs(dest)
    old = readLock(dest)
    print("Checking the pinned Pocket TTS files on Hugging Face…")
    main = hubFiles(pocketRepo, pocketRev, dest)
    tok = hubFiles(pocketRepo, pocketTokRev, dest)
    base = "languages/english"
    if f"{base}/model.safetensors" not in main or f"{base}/tokenizer.json" not in tok:
        #rule 0: the same InstallError contract
        raise InstallError("The pinned Pocket TTS files are not where pocket-tts 4.0.1 expects them.")
    wants = [Want(main[f"{base}/model.safetensors"], "model.safetensors", caps["model.safetensors"]),
             Want(tok[f"{base}/tokenizer.json"], "tokenizer.json", caps["tokenizer.json"])]
    voices = []
    for name, accent, gender in curated:
        src = f"{base}/embeddings/{name}.safetensors"
        if src in main and voiceIdPattern.match(name):
            voices.append({"id": name, "file": f"voices/{name}.safetensors", "accent": accent, "gender": gender,
                           "description": ""})
            wants.append(Want(main[src], f"voices/{name}.safetensors", caps["voice"]))
    if not voices:
        #rule 0: the same InstallError contract
        raise InstallError("None of the chosen Pocket TTS voices is in the pinned repo.")
    files = fetchAll(dest, wants, old)
    modelPath = (dest / "model.safetensors").resolve()
    tokenizerPath = (dest / "tokenizer.json").resolve()
    config = pocketConfig(pocketTemplate(), modelPath, tokenizerPath)
    default = voices[0]["id"]
    for voice in voices:
        if voice["id"] == pocketDefault:
            default = pocketDefault
    licence = "CC-BY-4.0 (Kyutai Pocket TTS weights and voices); pocket-tts code MIT"
    sources = [(pocketRepo, pocketRev), (pocketRepo, pocketTokRev)]
    return finish(dest, "pocket", files, {"config.yaml": config.encode()}, voices, default,
                  ("pocket-tts", pocketVersion), sources, licence)
