#runs one recipe step, a program, a pinned voice installer, an Ollama pull or a checksum checked download
import hashlib
import os
import re
import shutil
import time
import zipfile

from ..voices.installs import lastPercent
from .ollama import OllamaError
from .recipes import stepArgv
from .runner import StepError
from .status import ollamaBinary

archNames = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
hashPattern = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(\S+)\s*$")
blockSize = 1 << 20


#the sha256 of a file
def sha256Of(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        block = f.read(blockSize)
        while block:
            digest.update(block)
            block = f.read(blockSize)
    return digest.hexdigest()


#the hash a published checksum file lists for one file name, None when it is not listed
def listedHash(text, name):
    for line in text.splitlines():
        found = hashPattern.match(line.strip())
        if found and found.group(2).split("/")[-1] == name:
            return found.group(1).lower()
    return None


#unpack a zip file, no member may leave the target folder
def safeUnzip(archive, target):
    root = target.resolve()
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            path = (target / info.filename).resolve()
            if root != path and root not in path.parents:
                raise StepError(f"The archive has an unsafe file name: {info.filename}")
        z.extractall(target)


class StepRunner:

    def __init__(self, env, runner, ollama, sleep=time.sleep):
        self.env = env
        self.runner = runner
        self.ollama = ollama
        self.sleep = sleep
        #the ollama server this installer started, so it can be stopped again
        self.ollamaProc = None

    #run one step, report(percent, line) shows progress
    def run(self, step, component, cancel, report):
        method = step["method"]
        if method == "voice":
            self.voice(step, cancel, report)
        elif method == "ollamaPull":
            self.pull(step, cancel, report)
        elif method == "portable":
            self.portable(step, component, cancel, report)
        else:
            self.program(step, cancel, report)

    #run a program of a package manager, the percent of its output is shown when it prints one
    def program(self, step, cancel, report):
        argv = stepArgv(step, self.env)
        if argv is None:
            raise StepError(f"No command for {step['method']}.")
        self.exec(argv, cancel, report, None)

    #run an argument list and fail on a non zero exit
    def exec(self, argv, cancel, report, env):
        def onLine(line):
            report(lastPercent(line), line)

        code = self.runner.run(argv, onLine, cancel, env)
        if code != 0:
            raise StepError(f"{argv[0]} stopped with exit code {code}. The log shows why. Retry when fixed.")

    #the pinned, checksum checked voice installer of the app
    def voice(self, step, cancel, report):
        argv = [self.env.pythonExe, "-m", "learnanything.voice_install", step["engine"]]
        env = dict(os.environ)
        env["LA_DATA_DIR"] = str(self.env.dataDir)
        env["PYTHONUNBUFFERED"] = "1"
        self.exec(argv, cancel, report, env)

    #start Ollama when nothing answers, the installer waits for it
    def ensureOllama(self, report):
        if self.ollama.reachable():
            return
        binary = ollamaBinary(self.env)
        if binary is None:
            raise StepError("Ollama is not installed yet. Install the Ollama runtime first.")
        report(None, "Starting Ollama")
        env = dict(os.environ)
        env.setdefault("OLLAMA_KV_CACHE_TYPE", "q8_0")
        env.setdefault("OLLAMA_FLASH_ATTENTION", "1")
        self.env.dataDir.mkdir(parents=True, exist_ok=True)
        self.ollamaProc = self.runner.startDetached([binary, "serve"], self.env.dataDir / "ollama.log", env)
        for i in range(40):
            if self.ollama.reachable():
                return
            self.sleep(0.5)
        raise StepError("Ollama did not start. Open the Ollama app or run ollama serve, then retry.")

    #pull a model through the local Ollama api, a stopped pull continues where it stopped
    def pull(self, step, cancel, report):
        self.ensureOllama(report)

        def onProgress(done, total, status):
            percent = None
            if total:
                percent = round(done * 100.0 / total, 1)
            report(percent, status)

        try:
            self.ollama.pull(step["model"], onProgress, cancel)
        except OllamaError as e:
            raise StepError(str(e)) from e

    #download a program into data/runtimes, check the published checksum, unpack it
    def portable(self, step, component, cancel, report):
        name = component["id"].split(":")[-1]
        target = self.env.runtimesDir() / name
        binary = target / step["binary"]
        if binary.is_file():
            report(100.0, "Already unpacked")
            return
        arch = archNames.get(self.env.arch.lower())
        if arch is None:
            raise StepError(f"No portable download for the {self.env.arch} processor.")
        target.mkdir(parents=True, exist_ok=True)
        archiveName = step["archiveName"].format(arch=arch)
        part = target / (archiveName + ".part")
        expected = step.get("sha256")
        if expected is None:
            expected = listedHash(self.runner.fetchText(step["checksumUrl"]), archiveName)
        if expected is None:
            raise StepError("The publisher lists no checksum for this file, so it is not installed.")
        report(0.0, f"Downloading {archiveName}")

        def onBytes(done, total):
            if total:
                report(round(done * 90.0 / total, 1), "")

        self.runner.fetch(step["url"].format(arch=arch), part, onBytes, cancel)
        if sha256Of(part) != expected.lower():
            part.unlink()
            raise StepError("The download does not match its published checksum, so it was deleted. Retry.")
        report(92.0, "Checksum matches, unpacking")
        self.unpack(step, part, target, cancel, report)
        part.unlink()
        if not binary.is_file():
            raise StepError(f"Unpacked, but {step['binary']} was not found in the archive.")
        binary.chmod(0o755)

    #unpack the archive into the target folder
    def unpack(self, step, archive, target, cancel, report):
        kind = step["extract"]
        if kind == "tarZst":
            if not self.env.which("tar") or not self.env.which("zstd"):
                raise StepError("Unpacking needs tar and zstd. Install zstd (sudo apt install zstd) and retry.")
            self.exec(["tar", "--zstd", "-xf", str(archive), "-C", str(target)], cancel, report, None)
        elif kind == "zip":
            safeUnzip(archive, target)
        else:
            shutil.unpack_archive(str(archive), str(target))
