#tests of the one click installs with fake runners and a fake Ollama server, no network and no real installs
import argparse
import os
import threading
import unittest
from unittest import mock

from installtesting import FakeOllama
from installtesting import checksumLine
from installtesting import makeEnv
from installtesting import makeManager
from testing import tempFolder

from learnanything.install import __main__ as cli
from learnanything.install.catalogue import catalogue
from learnanything.install.osinfo import detectEnv
from learnanything.install.recipes import planFor
from learnanything.install.recipes import commandText
from learnanything.install.starter import loadStarter
from learnanything.install.starter import modelsFor
from learnanything.install.starter import setupDone
from learnanything.install.starter import starterIds


class TestCatalogue(unittest.TestCase):

    def testKindsAndNeeds(self):
        items = catalogue()
        kinds = set()
        for key in items:
            kinds.add(items[key]["kind"])
        self.assertEqual(kinds, {"tool", "voice", "model", "runtime"})
        self.assertIn("tool:sympy", items)
        self.assertIn("tool:graphviz", items)
        self.assertNotIn("tool:mermaid", items)
        self.assertEqual(items["model:qwen3.5:4b"]["needs"], ["runtime:ollama"])
        self.assertIn("voice:phonon", items)
        self.assertIn("voice:kokoro", items)

    def testEveryComponentHasARecipeOrANote(self):
        items = catalogue()
        for key in items:
            item = items[key]
            for osName in ("macos", "linux", "windows"):
                if item["kind"] != "tool":
                    self.assertTrue(item["recipes"][osName], key)
            if item["kind"] == "tool":
                self.assertTrue(item["recipes"] or item["manualNote"], key)

    def testStarterIdsExist(self):
        items = catalogue()
        starter = loadStarter()
        for memory in (0, 4, 8, 16, 32, 64):
            env = makeEnv(tempFolder(self), "linux", [], memoryGb=memory)
            for cid in starterIds(starter, env):
                self.assertIn(cid, items)

    def testStarterModelsFollowMemory(self):
        starter = loadStarter()
        self.assertEqual(modelsFor(starter, 4), ("model:qwen3:1.7b", "model:qwen3.5:4b"))
        self.assertEqual(modelsFor(starter, 8)[1], "model:qwen3:8b")
        self.assertEqual(modelsFor(starter, 16)[1], "model:qwen3.5:9b")
        self.assertEqual(modelsFor(starter, 64)[1], "model:qwen2.5:14b")
        self.assertEqual(modelsFor(starter, 0)[0], "model:qwen3:1.7b")


class TestEnv(unittest.TestCase):

    def testDetectsManagersAndOs(self):
        have = {"brew": "/x", "uv": "/y"}
        with mock.patch("platform.system", return_value="Darwin"):
            env = detectEnv(tempFolder(self), which=have.get)
        self.assertEqual(env.os, "macos")
        self.assertEqual(env.managers, ("brew", "uv"))
        with mock.patch("platform.system", return_value="Windows"):
            env = detectEnv(tempFolder(self), which={"winget": "w"}.get)
        self.assertEqual(env.os, "windows")
        self.assertTrue(env.has("winget"))
        with mock.patch("platform.system", return_value="Linux"):
            env = detectEnv(tempFolder(self), which={"apt-get": "a"}.get)
        self.assertEqual(env.managers, ("apt",))


class TestPlans(unittest.TestCase):

    def plan(self, osName, managers, tool, isRoot=False):
        env = makeEnv(tempFolder(self), osName, managers, isRoot=isRoot)
        return planFor(catalogue()[tool], env)

    def testMac(self):
        plan = self.plan("macos", ["brew"], "tool:graphviz")
        self.assertEqual(plan["command"], "brew install graphviz")
        self.assertFalse(plan["admin"])
        plan = self.plan("macos", ["brew"], "tool:libreoffice")
        self.assertEqual(plan["command"], "brew install --cask libreoffice")

    def testMacWithoutBrew(self):
        plan = self.plan("macos", [], "tool:graphviz")
        self.assertFalse(plan["available"])
        self.assertIn("Homebrew", plan["note"])

    def testLinuxNeedsAdmin(self):
        plan = self.plan("linux", ["apt"], "tool:graphviz")
        self.assertTrue(plan["admin"])
        self.assertEqual(plan["command"], "sudo apt-get install -y graphviz")
        self.assertIn("administrator", plan["note"])
        plan = self.plan("linux", ["dnf"], "tool:graphviz")
        self.assertEqual(plan["command"], "sudo dnf install -y graphviz")
        plan = self.plan("linux", ["pacman"], "tool:graphviz")
        self.assertEqual(plan["command"], "sudo pacman -S --noconfirm graphviz")

    def testLinuxRootAndBrew(self):
        plan = self.plan("linux", ["apt"], "tool:graphviz", isRoot=True)
        self.assertFalse(plan["admin"])
        self.assertEqual(plan["command"], "apt-get install -y graphviz")
        plan = self.plan("linux", ["apt", "brew"], "tool:graphviz")
        self.assertFalse(plan["admin"])
        self.assertEqual(plan["command"], "brew install graphviz")

    def testWindowsUserScope(self):
        plan = self.plan("windows", ["winget"], "tool:graphviz")
        self.assertFalse(plan["admin"])
        self.assertIn("--scope user", plan["command"])
        self.assertIn("Graphviz.Graphviz", plan["command"])
        plan = self.plan("windows", [], "tool:graphviz")
        self.assertFalse(plan["available"])

    def testPipUsesUvWhenPresent(self):
        plan = self.plan("linux", ["uv"], "tool:sympy")
        self.assertTrue(plan["command"].startswith("uv pip install --python"))
        self.assertTrue(plan["command"].endswith("sympy"))
        plan = self.plan("windows", [], "tool:sympy")
        self.assertIn("-m pip install", plan["command"])

    def testManimTwoSteps(self):
        plan = self.plan("macos", ["brew"], "tool:manim")
        self.assertEqual(len(plan["steps"]), 2)
        self.assertIn(" && ", plan["command"])

    def testQuoting(self):
        self.assertEqual(commandText(["a b", "c"], "linux"), "'a b' c")
        self.assertEqual(commandText(["a b", "c"], "windows"), '"a b" c')


class JobCase(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)

    def run3(self, manager, ids, timeout=10):
        job = manager.start(ids)
        return manager.wait(job["id"], timeout)

    def states(self, job):
        out = {}
        for item in job["items"]:
            out[item["id"]] = item["state"]
        return out


class TestToolInstalls(JobCase):

    def testMac(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew", "uv"])
        job = self.run3(manager, ["tool:graphviz", "tool:sympy"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(self.states(job), {"tool:graphviz": "installed", "tool:sympy": "installed"})
        self.assertEqual(runner.calls[0], ["brew", "install", "graphviz"])
        self.assertEqual(runner.calls[1][:4], ["uv", "pip", "install", "--python"])
        self.assertEqual(job["percent"], 100.0)
        self.assertIn("working 60%", job["log"])

    def testWindows(self):
        manager, runner, world = makeManager(self.folder, "windows", ["winget"])
        job = self.run3(manager, ["tool:graphviz", "tool:sympy"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(runner.calls[0][:3], ["winget", "install", "--id"])
        self.assertIn("user", runner.calls[0])
        self.assertEqual(runner.calls[1][1:4], ["-m", "pip", "install"])

    def testLinuxRootWithApt(self):
        manager, runner, world = makeManager(self.folder, "linux", ["apt"], isRoot=True)
        job = self.run3(manager, ["tool:graphviz"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(runner.calls[0], ["apt-get", "install", "-y", "graphviz"])

    def testLinuxAdminOffersTheCommand(self):
        manager, runner, world = makeManager(self.folder, "linux", ["apt"])
        job = self.run3(manager, ["tool:graphviz", "tool:sympy"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(self.states(job), {"tool:graphviz": "needsAdmin", "tool:sympy": "installed"})
        item = job["items"][0]
        self.assertTrue(item["admin"])
        self.assertEqual(item["command"], "sudo apt-get install -y graphviz")
        self.assertEqual(job["attention"], ["tool:graphviz"])
        #nothing with sudo was ever run by the app
        for call in runner.calls:
            self.assertNotIn("sudo", call)

    def testManualWhenNoManager(self):
        manager, runner, world = makeManager(self.folder, "macos", [])
        job = self.run3(manager, ["tool:graphviz"])
        self.assertEqual(self.states(job), {"tool:graphviz": "manual"})
        self.assertIn("Homebrew", job["items"][0]["message"])
        self.assertEqual(runner.calls, [])

    def testIdempotent(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"])
        self.run3(manager, ["tool:graphviz"])
        self.assertEqual(len(runner.calls), 1)
        job = self.run3(manager, ["tool:graphviz"])
        self.assertEqual(self.states(job), {"tool:graphviz": "skipped"})
        self.assertEqual(len(runner.calls), 1)

    def testRepeatedClickGetsTheSameJob(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"])
        runner.gate = threading.Event()
        first = manager.start(["tool:graphviz"])
        second = manager.start(["tool:graphviz"])
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(manager.jobFor("tool:graphviz"), first["id"])
        runner.gate.set()
        manager.wait(first["id"], 10)
        self.assertIsNone(manager.jobFor("tool:graphviz"))
        self.assertEqual(len(runner.calls), 1)

    def testFailureCanBeRetried(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"])
        runner.exitCode = 1
        job = self.run3(manager, ["tool:graphviz"])
        self.assertEqual(job["state"], "failed")
        self.assertIn("exit code 1", job["error"])
        runner.exitCode = 0
        job = self.run3(manager, ["tool:graphviz"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(self.states(job), {"tool:graphviz": "installed"})

    def testInstalledButNotFound(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"])
        runner.lines = []
        #brew succeeds but the tool does not show up
        with mock.patch.dict("installtesting.packageTools", {"graphviz": "other"}):
            job = self.run3(manager, ["tool:graphviz"])
        self.assertEqual(job["state"], "failed")
        self.assertIn("not found yet", job["error"])

    def testCancel(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"])
        runner.gate = threading.Event()
        job = manager.start(["tool:graphviz", "tool:ffmpeg"])
        manager.cancel(job["id"])
        runner.gate.set()
        done = manager.wait(job["id"], 10)
        self.assertEqual(done["state"], "cancelled")
        self.assertIsNone(manager.jobFor("tool:ffmpeg"))

    def testUnknownId(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"])
        with self.assertRaises(KeyError):
            manager.start(["tool:nothing"])
        self.assertIsNone(manager.get("nope"))


class TestVoices(JobCase):

    def testVoiceUsesThePinnedInstaller(self):
        for osName in ("macos", "linux", "windows"):
            manager, runner, world = makeManager(self.folder, osName, [])
            job = self.run3(manager, ["voice:phonon"])
            self.assertEqual(job["state"], "done", osName)
            call = runner.calls[0]
            self.assertEqual(call[1:], ["-m", "learnanything.voice_install", "phonon"])
            self.assertEqual(runner.envs[0]["LA_DATA_DIR"], str(self.folder / "data"))


class TestModels(JobCase):

    def setUp(self):
        super().setUp()
        self.server = FakeOllama()
        self.addCleanup(self.server.close)

    def testPullWithRuntimeAlreadyThere(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"], commands=["ollama"], ollama=self.server)
        job = self.run3(manager, ["model:qwen3:1.7b"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(self.states(job), {"runtime:ollama": "skipped", "model:qwen3:1.7b": "installed"})
        self.assertEqual(self.server.pulls, ["qwen3:1.7b"])
        self.assertIn("pulling abc", job["log"])
        again = self.run3(manager, ["model:qwen3:1.7b"])
        self.assertEqual(self.states(again)["model:qwen3:1.7b"], "skipped")
        self.assertEqual(self.server.pulls, ["qwen3:1.7b"])

    def testPullProgress(self):
        manager, runner, world = makeManager(self.folder, "linux", [], commands=["ollama"], ollama=self.server)
        self.server.slow = True
        job = manager.start(["model:qwen3:1.7b"])
        seen = 0.0
        for i in range(100):
            current = manager.get(job["id"])
            for item in current["items"]:
                if item["id"] == "model:qwen3:1.7b":
                    seen = max(seen, item["percent"])
            if seen >= 40:
                break
            threading.Event().wait(0.05)
        self.assertGreaterEqual(seen, 40)
        self.server.release.set()
        self.assertEqual(manager.wait(job["id"], 10)["state"], "done")

    def testPullError(self):
        manager, runner, world = makeManager(self.folder, "linux", [], commands=["ollama"], ollama=self.server)
        self.server.failWith = "pull model manifest: file does not exist"
        job = self.run3(manager, ["model:qwen3:1.7b"])
        self.assertEqual(job["state"], "failed")
        self.assertIn("file does not exist", job["error"])
        self.server.failWith = ""
        job = self.run3(manager, ["model:qwen3:1.7b"])
        self.assertEqual(job["state"], "done")

    def testCancelPull(self):
        manager, runner, world = makeManager(self.folder, "linux", [], commands=["ollama"], ollama=self.server)
        self.server.slow = True
        job = manager.start(["model:qwen3:1.7b"])
        for i in range(100):
            current = manager.get(job["id"])
            if current["items"][-1]["percent"] >= 40:
                break
            threading.Event().wait(0.05)
        manager.cancel(job["id"])
        self.server.release.set()
        self.assertEqual(manager.wait(job["id"], 10)["state"], "cancelled")

    def testStartsOllamaWhenItIsNotRunning(self):
        manager, runner, world = makeManager(self.folder, "macos", ["brew"], commands=["ollama"], ollama=self.server)
        real = manager.steps.ollama
        answers = {"count": 0}

        class Delayed:

            def reachable(self):
                answers["count"] += 1
                return answers["count"] > 2

            def pull(self, model, onProgress, cancel):
                return real.pull(model, onProgress, cancel)

            def tags(self):
                return real.tags()

        manager.steps.ollama = Delayed()
        manager.status.ollama = Delayed()
        job = self.run3(manager, ["model:qwen3:1.7b"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(runner.detached, [["/fake/ollama", "serve"]])
        self.assertIsNotNone(manager.steps.ollamaProc)

    def testNoOllamaAnywhereInstallsTheRuntimeFirstOnWindows(self):
        manager, runner, world = makeManager(self.folder, "windows", ["winget"], ollama=self.server)
        job = self.run3(manager, ["model:qwen3:1.7b"])
        #the fake winget cannot add the program, so the runtime step fails and the model is blocked
        self.assertEqual(job["state"], "failed")
        self.assertEqual(runner.calls[0][:4], ["winget", "install", "--id", "Ollama.Ollama"])
        self.assertEqual(self.states(job), {"runtime:ollama": "failed", "model:qwen3:1.7b": "blocked"})
        self.assertEqual(self.server.pulls, [])


class TestPortableOllama(JobCase):

    base = "https://github.com/ollama/ollama/releases/latest/download/"

    def prepare(self, data, listed=True, arch="x86_64", commands=("tar", "zstd")):
        manager, runner, world = makeManager(self.folder, "linux", [], commands=commands, arch=arch)
        name = "ollama-linux-amd64.tar.zst"
        runner.blobs[self.base + name] = data
        text = ""
        if listed:
            text = checksumLine(data, name)
        runner.texts[self.base + "sha256sum.txt"] = text
        return manager, runner

    def testDownloadChecksumUnpack(self):
        manager, runner = self.prepare(b"archive bytes")
        job = self.run3(manager, ["runtime:ollama"])
        self.assertEqual(job["state"], "done")
        self.assertEqual(self.states(job), {"runtime:ollama": "installed"})
        binary = self.folder / "data" / "runtimes" / "ollama" / "bin" / "ollama"
        self.assertTrue(binary.is_file())
        self.assertEqual(runner.calls[0][:3], ["tar", "--zstd", "-xf"])
        #the archive is removed after unpacking
        self.assertEqual(list((self.folder / "data" / "runtimes" / "ollama").glob("*.part")), [])
        again = self.run3(manager, ["runtime:ollama"])
        self.assertEqual(self.states(again), {"runtime:ollama": "skipped"})
        self.assertEqual(len(runner.fetched), 1)

    def testChecksumMismatchDeletesTheDownload(self):
        manager, runner = self.prepare(b"archive bytes")
        runner.texts[self.base + "sha256sum.txt"] = checksumLine(b"other", "ollama-linux-amd64.tar.zst")
        job = self.run3(manager, ["runtime:ollama"])
        self.assertEqual(job["state"], "failed")
        self.assertIn("checksum", job["error"])
        self.assertEqual(list((self.folder / "data" / "runtimes" / "ollama").glob("*")), [])
        self.assertEqual(runner.calls, [])

    def testNoPublishedChecksum(self):
        manager, runner = self.prepare(b"archive bytes", listed=False)
        job = self.run3(manager, ["runtime:ollama"])
        self.assertEqual(job["state"], "failed")
        self.assertIn("no checksum", job["error"])
        self.assertEqual(runner.fetched, [])

    def testMissingZstd(self):
        manager, runner = self.prepare(b"archive bytes", commands=("tar",))
        job = self.run3(manager, ["runtime:ollama"])
        self.assertIn("zstd", job["error"])

    def testArmArchitectureAndUnknown(self):
        manager, runner = self.prepare(b"x", arch="riscv64")
        job = self.run3(manager, ["runtime:ollama"])
        self.assertIn("riscv64", job["error"])


class TestStarterCli(unittest.TestCase):

    def args(self, **kw):
        values = {"starter": True, "list": False, "yes": True, "no_preload": False, "force": False}
        values.update(kw)
        return argparse.Namespace(**values)

    def testListShowsSizesAndWritesNothing(self):
        folder = tempFolder(self)
        manager, runner, world = makeManager(folder, "macos", ["brew", "uv"], memoryGb=16)
        with mock.patch("builtins.print") as shown:
            code = cli.runStarter(self.args(list=True), manager)
        self.assertEqual(code, 0)
        lines = []
        for call in shown.call_args_list:
            lines.append(str(call.args[0]))
        text = "\n".join(lines)
        self.assertIn("macos", text)
        self.assertIn("Total", text)
        self.assertIn("qwen3.5:9b", text)
        self.assertIn("Phonon", text)
        self.assertEqual(runner.calls, [])
        self.assertFalse(setupDone(folder / "data"))

    def testStarterInstallsAndWritesMarker(self):
        folder = tempFolder(self)
        server = FakeOllama()
        self.addCleanup(server.close)
        manager, runner, world = makeManager(folder, "macos", ["brew", "uv"], commands=["ollama"], ollama=server,
                                             memoryGb=8)
        with mock.patch("builtins.print"):
            code = cli.runStarter(self.args(), manager)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(server.pulls), ["nomic-embed-text", "qwen3.5:4b", "qwen3:8b"])
        self.assertTrue(setupDone(folder / "data"))
        self.assertIn("phonon", world.voices)
        self.assertEqual(world.tools, {"sympy", "graphviz"})

    def testDeclinedWritesAMarkerToo(self):
        folder = tempFolder(self)
        manager, runner, world = makeManager(folder, "linux", ["apt"])
        with mock.patch("builtins.print"), mock.patch.object(cli, "confirm", return_value=False):
            cli.runStarter(self.args(yes=False), manager)
        self.assertTrue(setupDone(folder / "data"))
        self.assertEqual(runner.calls, [])

    def testMainSkipsAfterTheFirstRun(self):
        folder = tempFolder(self)
        manager, runner, world = makeManager(folder, "linux", [])
        (folder / "data").mkdir(parents=True)
        (folder / "data" / "setup-done.json").write_text("{}")
        settings = mock.Mock(dataDir=folder / "data", ollamaUrl="http://127.0.0.1:9")
        with mock.patch.object(cli, "loadSettings", return_value=settings), \
                mock.patch.object(cli, "buildManager", return_value=manager), mock.patch("builtins.print") as shown:
            code = cli.main(["--starter", "--yes"])
        self.assertEqual(code, 0)
        self.assertEqual(runner.calls, [])
        self.assertIn("done already", shown.call_args_list[-1].args[0])

    def testMainNeedsAFlag(self):
        with mock.patch("builtins.print"):
            self.assertEqual(cli.main([]), 2)


if __name__ == "__main__":
    unittest.main()
