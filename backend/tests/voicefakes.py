#fakes for the voice tests, no real model weights here because huggingface.co cannot be reached from the tests
import hashlib
import importlib.machinery
import json
import os
import struct
import sys
import time
import types
from pathlib import Path

import numpy as np

from learnanything.voices import hub
from learnanything.voices.install import phononCurated
from learnanything.voices.install import phononModel
from learnanything.voices.install import phononVoices


#a ptts stream that yields a few chunks and records when it is closed
class FakeStream:

    def __init__(self, log, text, voice, n, delay):
        self.log = log
        self.text = text
        self.voice = voice
        self.n = n
        self.delay = delay
        self.i = 0

    def __enter__(self):
        return self

    def __exit__(self, excType, exc, tb):
        self.log.append(("closed", self.text, self.i))
        return False

    def __iter__(self):
        return self

    def __next__(self):
        if self.i >= self.n:
            #rule 0: the iterator protocol ends with StopIteration
            raise StopIteration
        self.i += 1
        if self.delay:
            time.sleep(self.delay)
        return np.full(480, 0.25, np.float32)


#the ptts TTS class of the fake module, every call is logged
class FakeTts:
    log = []
    chunks = 3
    delay = 0.0

    #rule 0: the keyword names are the ones ptts uses
    def __init__(self, model=None, lang=None, quant=None, voice_catalog=None):
        FakeTts.log.append(("init", model, lang, quant, voice_catalog))
        #rule 0: ptts names the attribute sample_rate
        self.sample_rate = 24000
        names = []
        for path in (Path(model) / "voices").glob("*.safetensors"):
            names.append(path.stem)
        self.voices = sorted(names)

    def stream(self, text, voice=None):
        FakeTts.log.append(("stream", text, voice))
        return FakeStream(FakeTts.log, text, voice, FakeTts.chunks, FakeTts.delay)


#count the threads call
def fakeThreads(n):
    FakeTts.log.append(("threads", n))


#put a fake ptts module in sys.modules for one test and return its call log
def fakePtts(test, chunks=3, delay=0.0):
    from unittest import mock
    from learnanything.voices.phonon import PhononEngine
    FakeTts.log = []
    FakeTts.chunks = chunks
    FakeTts.delay = delay
    module = types.ModuleType("ptts")
    module.__spec__ = importlib.machinery.ModuleSpec("ptts", None)
    #rule 0: the names ptts exports
    module.TTS = FakeTts
    #rule 0: the same
    module.set_num_threads = fakeThreads
    test.enterContext(mock.patch.dict(sys.modules, {"ptts": module}))
    test.enterContext(mock.patch.object(PhononEngine, "threadsSet", False))
    return FakeTts.log


#a lock.json for files already in a folder
def writeLock(d, files, voices, default, engine="phonon", sources=None):
    lock = {"format": 1, "engine": engine, "files": {}, "voices": voices, "default_voice": default}
    if sources is not None:
        lock["sources"] = sources
    for rel in files:
        data = (d / rel).read_bytes()
        lock["files"][rel] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    (d / "lock.json").write_text(json.dumps(lock))


#an installed phonon folder with fake files
def makePhonon(dataDir, names=("Maeve", "Easton")):
    d = dataDir / "models" / "phonon"
    (d / "voices").mkdir(parents=True, exist_ok=True)
    (d / "config.json").write_text('{"conditioners": []}')
    (d / "tokenizer.json").write_text('{"model": {}}')
    (d / "model.q8.gguf").write_bytes(b"GGUF" + b"\1" * 4000)
    meta = {"Maeve": ("UK", "female"), "Easton": ("US", "male")}
    voices = []
    lines = []
    for name in names:
        (d / "voices" / f"{name}.safetensors").write_bytes(name.encode() * 50)
        accent, gender = meta.get(name, ("", ""))
        voices.append({"id": name, "file": f"voices/{name}.safetensors", "accent": accent, "gender": gender})
        lines.append(json.dumps({"name": name, "filename": f"voices/{name}.safetensors"}))
    (d / "voices.jsonl").write_text("\n".join(lines))
    files = ["config.json", "tokenizer.json", "model.q8.gguf", "voices.jsonl"]
    for voice in voices:
        files.append(voice["file"])
    writeLock(d, files, voices, "Maeve")
    return d


#the frames of a /api/tts answer as kind and payload pairs
def frames(data):
    out = []
    i = 0
    while i < len(data):
        kind, n = struct.unpack_from("<cI", data, i)
        out.append((kind.decode(), data[i + 5:i + 5 + n]))
        i += 5 + n
    return out


#the frame kinds of an answer as one string
def kinds(data):
    out = ""
    for kind, payload in frames(data):
        out += kind
    return out


#the git blob hash of some bytes
def gitBlob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


#answers the installers curl calls from a dict, the api json per repo and commit and the bytes of the files
class FakeHub:

    def __init__(self):
        self.repos = {}
        self.lfs = set()
        self.calls = []
        self.override = {}
        self.extra = {}
        self.branches = {}

    def add(self, repo, rev, files, lfs=()):
        self.repos[(repo, rev)] = files
        for path in lfs:
            self.lfs.add(path)

    #a url outside the hub with fixed bytes, the kitten wheel for example
    def addUrl(self, url, data):
        self.extra[url] = data

    def siblings(self, files):
        out = []
        for path in files:
            data = files[path]
            sibling = {"rfilename": path, "size": len(data)}
            if path in self.lfs:
                sibling["lfs"] = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "pointerSize": 130}
                sibling["blobId"] = "0" * 40
            else:
                sibling["blobId"] = gitBlob(data)
            out.append(sibling)
        return out

    def answerApi(self, url, out):
        for repo, rev in self.repos:
            names = [rev]
            if self.branches.get(repo) == rev:
                names.append("main")
            for name in names:
                if url == f"{hub.hubUrl}/api/models/{repo}/revision/{name}?blobs=true":
                    answer = {"id": repo, "sha": rev, "siblings": self.siblings(self.repos[(repo, rev)])}
                    Path(out).write_text(json.dumps(answer))
                    return True
        return False

    def answerFile(self, url, out, maxBytes):
        for repo, rev in self.repos:
            prefix = f"{hub.hubUrl}/{repo}/resolve/{rev}/"
            if url.startswith(prefix):
                path = url[len(prefix):]
                data = self.override.get(path, self.repos[(repo, rev)][path])
                if len(data) > maxBytes:
                    #rule 0: the same error the real download gives
                    raise hub.InstallError("too big")
                Path(out).write_bytes(data)
                return True
        return False

    def download(self, url, out, maxBytes, quiet=False):
        self.calls.append(url)
        if url in self.extra:
            Path(out).write_bytes(self.extra[url])
            return
        if not url.startswith("https://huggingface.co/"):
            #rule 0: the same error the real download gives
            raise hub.InstallError(f"404 {url}")
        if self.answerApi(url, out):
            return
        from urllib.parse import unquote
        if self.answerFile(unquote(url), out, maxBytes):
            return
        #rule 0: the same error the real download gives
        raise hub.InstallError(f"404 {url}")


#the phonon repos of the fake hub, four curated voices and one unsafe catalog entry
def addPhononRepos(fake):
    model = {"config.json": b'{"x": 1}' * 20, "tokenizer.json": b"t" * 2000, "model.q8.gguf": b"G" * 20000001,
             "README.md": b"readme", "model.safetensors": b"s" * 10}
    fake.add(phononModel[0], phononModel[1], model, lfs=("model.q8.gguf", "model.safetensors"))
    catalog = []
    for i in range(4):
        name, accent, gender = phononCurated[i]
        locale = "en-US"
        if accent == "UK":
            locale = "en-GB"
        catalog.append({"name": name, "filename": f"voices/id{i}.safetensors", "language": "en", "locale": locale,
                        "gender": gender, "voice_id": f"id{i}", "description": f"{name}."})
    catalog.append({"name": "../evil", "filename": "../../x.safetensors", "language": "en"})
    lines = []
    for entry in catalog:
        lines.append(json.dumps(entry))
    voices = {"voices.jsonl": "\n".join(lines).encode()}
    lfs = []
    for i in range(4):
        voices[catalog[i]["filename"]] = bytes([65 + i]) * 3000
        lfs.append(catalog[i]["filename"])
    fake.add(phononVoices[0], phononVoices[1], voices, lfs=lfs)


#records package installs and answers version questions like pip would after them
class FakePackages:

    def __init__(self):
        self.commands = []
        self.versions = {}

    def run(self, cmd):
        if "-r" in cmd:
            req = Path(cmd[cmd.index("-r") + 1]).read_text().split()
            if "--require-hashes" not in cmd:
                return 1
            for item in req[1:]:
                if not item.startswith("--hash=sha256:"):
                    return 1
            cmd = list(cmd)
            cmd.append(req[0])
        self.commands.append(cmd)
        for item in cmd:
            if "==" in item:
                name, version = item.split("==")
                self.versions[name] = version
        return 0

    def version(self, name):
        return self.versions.get(name)


#an executable file with a python shebang
def writeScript(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\n" + body)
    os.chmod(path, 0o755)
