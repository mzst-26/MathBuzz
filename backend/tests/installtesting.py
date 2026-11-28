#fakes for the install tests, a fake runner, a fake Ollama server, a fake detector and a machine builder
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer

from learnanything.install.ollama import OllamaClient
from learnanything.install.osinfo import Env
from learnanything.install.runner import Cancelled
from learnanything.install.runner import Runner
from learnanything.install.service import buildManager

#the command each package manager runs and the tool ids it makes appear
packageTools = {"graphviz": "graphviz", "Graphviz.Graphviz": "graphviz", "sympy": "sympy", "ffmpeg": "ffmpeg",
                "pandoc": "pandoc", "manim": "manim"}


#what is installed in the fake world, the tools, the voices and the files
class World:

    def __init__(self):
        self.tools = set()
        self.voices = set()
        self.commands = set()


#a detector that reads the fake world
class FakeDetector:

    world = None

    def __init__(self, searchPath=None):
        self.searchPath = searchPath

    async def check(self, manifest):
        found = manifest["id"] in FakeDetector.world.tools
        return {"installed": found, "version": "1.0" if found else "", "commands": {}, "missing": [],
                "checkedAt": 0}


#a runner that records what it was asked and changes the fake world like the real program would
class FakeRunner(Runner):

    def __init__(self, world):
        self.world = world
        self.calls = []
        self.envs = []
        self.detached = []
        self.fetched = []
        self.texts = {}
        self.blobs = {}
        self.exitCode = 0
        self.gate = None
        self.lines = ["working 10%", "working 60%"]

    def run(self, argv, onLine, cancel, env=None):
        self.calls.append(list(argv))
        self.envs.append(env)
        if self.gate is not None:
            self.gate.wait(5)
        for line in self.lines:
            onLine(line)
            if cancel.is_set():
                raise Cancelled()
        if self.exitCode != 0:
            return self.exitCode
        for word in argv:
            if word in packageTools:
                self.world.tools.add(packageTools[word])
        if "learnanything.voice_install" in argv:
            self.world.voices.add(argv[-1])
        if argv[0] == "tar":
            target = argv[argv.index("-C") + 1]
            self.unpacked(target)
        return 0

    #the files a tar of the ollama archive would make
    def unpacked(self, target):
        from pathlib import Path
        binary = Path(target) / "bin" / "ollama"
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.write_text("fake")

    def startDetached(self, argv, logPath, env=None):
        self.detached.append(list(argv))
        return FakeProc()

    def fetch(self, url, dest, onProgress, cancel):
        self.fetched.append(url)
        data = self.blobs[url]
        dest.write_bytes(data)
        onProgress(len(data), len(data))

    def fetchText(self, url):
        return self.texts[url]


class FakeProc:

    def __init__(self):
        self.ended = False

    def terminate(self):
        self.ended = True


#a fake Ollama server with the two calls the installer uses
class FakeOllama:

    def __init__(self, models=None):
        self.models = list(models or [])
        self.pulls = []
        self.failWith = ""
        self.slow = False
        self.release = threading.Event()
        outer = self

        class Handler(BaseHTTPRequestHandler):

            #rule 0: http.server calls these exact names
            def log_message(self, *args):
                return None

            #rule 0: http.server calls these exact names
            def do_GET(self):
                listed = []
                for name in outer.models:
                    listed.append({"name": name})
                body = json.dumps({"models": listed}).encode()
                self.send_response(200)
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            #rule 0: http.server calls these exact names
            def do_POST(self):
                size = int(self.headers.get("content-length", 0))
                request = json.loads(self.rfile.read(size))
                self.send_response(200)
                self.end_headers()
                if self.path == "/api/generate":
                    self.wfile.write(b"{}")
                    return
                outer.pulls.append(request["model"])
                if outer.failWith:
                    self.wfile.write(json.dumps({"error": outer.failWith}).encode() + b"\n")
                    return
                events = [{"status": "pulling manifest"}, {"status": "pulling abc", "total": 100, "completed": 40}]
                for event in events:
                    self.wfile.write(json.dumps(event).encode() + b"\n")
                    self.wfile.flush()
                if outer.slow:
                    outer.release.wait(3)
                self.wfile.write(json.dumps({"status": "pulling abc", "total": 100, "completed": 100}).encode() + b"\n")
                self.wfile.write(json.dumps({"status": "success"}).encode() + b"\n")
                outer.models.append(request["model"])

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.release.set()
        self.server.shutdown()
        self.server.server_close()


#a machine, which says which commands exist
def makeEnv(folder, osName, managers, commands=(), memoryGb=16, isRoot=False, arch="x86_64", url=""):
    found = set(commands)

    def which(name):
        if name in found:
            return "/fake/" + name
        return None

    return Env(osName, managers, memoryGb, folder / "data", isRoot=isRoot, arch=arch, ollamaUrl=url, which=which)


#a manager on a fake machine with a fake runner, a fake world and a real client for the fake Ollama
def makeManager(folder, osName, managers, commands=(), memoryGb=16, isRoot=False, ollama=None, arch="x86_64"):
    world = World()
    FakeDetector.world = world
    runner = FakeRunner(world)
    url = "http://127.0.0.1:9"
    if ollama is not None:
        url = ollama.url
    env = makeEnv(folder, osName, managers, commands, memoryGb, isRoot, arch, url)
    manager = buildManager(env.dataDir, url, env=env, runner=runner, detectorFactory=FakeDetector,
                           sleep=nothing)
    manager.status.voiceInstalled = world.voices.__contains__
    return manager, runner, world


def nothing(seconds):
    return None


#the sha256 line a published checksum file has
def checksumLine(data, name):
    return hashlib.sha256(data).hexdigest() + "  " + name + "\n"
