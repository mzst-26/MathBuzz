#the voice installers with a fake hub, checksums fail closed, no writes through links, pinned versions
import hashlib
import json
import os
import types
import unittest
from pathlib import Path
from unittest import mock

from testing import tempFolder
from voicefakes import FakeHub
from voicefakes import FakePackages
from voicefakes import addPhononRepos

from learnanything import voice_install
from learnanything.voices import hub
from learnanything.voices import install
from learnanything.voices import standalone
from learnanything.voices.phonon import PhononEngine
from learnanything.voices.process import runtimePython


#a test with the fake hub and fake package installs in place
class HubTestCase(unittest.TestCase):

    def setUp(self):
        self.hub = FakeHub()
        self.packages = FakePackages()
        self.enterContext(mock.patch.object(hub, "download", self.hub.download))
        self.enterContext(mock.patch.object(install, "run", self.packages.run))
        self.enterContext(mock.patch.object(install, "packageVersion", self.packages.version))
        self.folder = tempFolder(self)
        addPhononRepos(self.hub)


class TestPhononInstaller(HubTestCase):

    def testVerifiesPinsAndRecordsALock(self):
        data = self.folder / "data"
        dest = data / "models" / "phonon"
        lock = install.installPhonon(dest)
        #the pinned runtime
        self.assertEqual(self.packages.commands[0][-1], f"ptts=={install.pttsVersion}")
        #pinned commits and only the files that are needed
        for url in self.hub.calls:
            self.assertTrue(f"/{install.phononModel[1]}" in url or f"/{install.phononVoices[1]}" in url, url)
            self.assertNotIn("README", url)
            self.assertNotIn("model.safetensors", url)
        ids = []
        for voice in lock["voices"]:
            ids.append(voice["id"])
        self.assertEqual(ids, ["Maeve", "Freya", "Pippa", "Alfie"])
        self.assertEqual(lock["voices"][3], {"id": "Alfie", "file": "voices/Alfie.safetensors", "accent": "UK",
                                             "gender": "male", "description": "Alfie."})
        self.assertEqual(lock["default_voice"], "Maeve")
        self.assertEqual(lock["package"], {"name": "ptts", "version": "0.7.1"})
        self.assertEqual((dest / "model.q8.gguf").stat().st_size, 20000001)
        self.assertEqual(lock["files"]["model.q8.gguf"]["sha256"], hashlib.sha256(b"G" * 20000001).hexdigest())
        first = json.loads((dest / "voices.jsonl").read_text().splitlines()[0])
        self.assertEqual(first, {"name": "Maeve", "filename": "voices/Maeve.safetensors", "language": "en",
                                 "description": "Maeve."})
        self.assertEqual(list(dest.rglob("*.part")), [])
        self.assertFalse((self.folder / "x.safetensors").exists())
        #installed once the runtime is importable
        module = types.ModuleType("ptts")
        module.__spec__ = mock.Mock()
        with mock.patch("importlib.util.find_spec", return_value=module.__spec__):
            status = PhononEngine(data).status()
        self.assertTrue(status.installed, status.detail)
        self.assertEqual(status.defaultVoice, "Maeve")
        self.assertEqual(status.voices[0].label, "Maeve (UK, female)")
        #a second run downloads only the api answers
        self.hub.calls.clear()
        install.installPhonon(dest)
        for url in self.hub.calls:
            self.assertIn("/api/models/", url)

    def testFailsClosed(self):
        dest = self.folder / "data" / "models" / "phonon"
        #right size, wrong bytes
        self.hub.override["model.q8.gguf"] = b"X" * 20000001
        with self.assertRaisesRegex(hub.InstallError, "SHA-256 mismatch for model.q8.gguf"):
            install.installPhonon(dest)
        self.assertFalse((dest / "model.q8.gguf").exists())
        self.assertFalse((dest / "lock.json").exists())
        self.assertEqual(list(dest.rglob("*.part")), [])
        #a small file is checked by its git blob hash
        self.hub.override = {"config.json": b'{"x": 2}' * 20}
        with self.assertRaisesRegex(hub.InstallError, "git blob"):
            install.installPhonon(dest)
        self.hub.override = {}
        #a symlinked destination folder is refused
        link = self.folder / "linked" / "models" / "phonon"
        link.parent.mkdir(parents=True)
        os.symlink(self.folder, link)
        with self.assertRaisesRegex(hub.InstallError, "symbolic link"):
            install.installPhonon(link)
        #after a good install, a lock whose hash differs from the pinned upstream one stops a reinstall
        install.installPhonon(dest)
        lock = json.loads((dest / "lock.json").read_text())
        lock["files"]["model.q8.gguf"]["sha256"] = "0" * 64
        (dest / "lock.json").write_text(json.dumps(lock))
        with self.assertRaisesRegex(hub.InstallError, "differs from the one recorded"):
            install.installPhonon(dest)

    def testAnswerForAnotherCommitIsRefused(self):
        real = self.hub.download

        def wrongCommit(url, out, maxBytes, quiet=False):
            real(url, out, maxBytes, quiet)
            if "/api/" in url:
                answer = json.loads(Path(out).read_text())
                answer["sha"] = "f" * 40
                Path(out).write_text(json.dumps(answer))

        with mock.patch.object(hub, "download", wrongCommit):
            with self.assertRaisesRegex(hub.InstallError, "pinned commit"):
                install.installPhonon(self.folder / "p")

    def testNeverWritesThroughAPlantedLink(self):
        dest = self.folder / "data" / "models" / "phonon"
        (dest / "voices").mkdir(parents=True)
        victim = self.folder / "victim.txt"
        victim.write_text("keep me")
        os.symlink(victim, dest / "config.json")
        os.symlink(victim, dest / "voices" / "Maeve.safetensors")
        install.installPhonon(dest)
        self.assertEqual(victim.read_text(), "keep me")
        self.assertFalse((dest / "config.json").is_symlink())
        self.assertEqual((dest / "config.json").read_bytes(), b'{"x": 1}' * 20)


class TestDownloadsAndPackages(unittest.TestCase):

    def testDownloadUsesHttpsOnlyCurlWithoutAShell(self):
        seen = {}

        def fakeRun(cmd, check=False):
            seen["cmd"] = cmd
            return types.SimpleNamespace(returncode=0)

        with mock.patch.object(hub.subprocess, "run", fakeRun):
            with mock.patch.object(hub.shutil, "which", return_value="/usr/bin/curl"):
                hub.download("https://huggingface.co/a/b", tempFolder(self) / "f", 123, quiet=True)
        cmd = seen["cmd"]
        self.assertIsInstance(cmd, list)
        self.assertEqual(cmd[0], "curl")
        self.assertEqual(cmd[-1], "https://huggingface.co/a/b")
        self.assertEqual(cmd[cmd.index("--proto") + 1], "=https")
        self.assertEqual(cmd[cmd.index("--proto-redir") + 1], "=https")
        self.assertEqual(cmd[cmd.index("--max-filesize") + 1], "123")

    def testPinnedPackageInstalls(self):
        calls = []

        def record(cmd):
            calls.append(cmd)
            return 0

        versions = iter([None, "0.7.1"])

        def nextVersion(name):
            return next(versions)

        with mock.patch.object(install, "run", record), mock.patch.object(install, "packageVersion", nextVersion):
            install.ensurePackage("ptts", "0.7.1")
        self.assertIn("--require-hashes", calls[0])
        self.assertTrue(calls[0][calls[0].index("-r") + 1].endswith(".txt"))
        #no published hashes for the pocket dependency tree, so a version pin
        versions = iter([None, "4.0.1"])
        calls.clear()
        with mock.patch.object(install, "run", record), mock.patch.object(install, "packageVersion", nextVersion):
            install.ensurePackage("pocket-tts", "4.0.1")
        self.assertEqual(calls[0][-1], "pocket-tts==4.0.1")

class TestPocketInstaller(HubTestCase):

    def testConfigPointsAtLocalFilesOnly(self):
        template = ("weights_path: hf://kyutai/pocket-tts/languages/english/model.safetensors@db04\n"
                    "weights_path_without_voice_cloning: hf://kyutai/x/languages/english/model.safetensors@a705\n"
                    "flow_lm:\n  lookup_table:\n"
                    "    tokenizer_path: hf://kyutai/x/languages/english/tokenizer.json@00ea\n")
        model = self.folder / "it's here" / "model.safetensors"
        tokenizer = self.folder / "tok.json"
        config = install.pocketConfig(template, model, tokenizer)
        self.assertNotIn("hf://", config)
        self.assertIn("weights_path: '" + str(model).replace("'", "''") + "'", config)
        self.assertIn(f"    tokenizer_path: '{tokenizer}'", config)
        with self.assertRaises(hub.InstallError):
            install.pocketConfig(template.replace("tokenizer_path", "other"), model, tokenizer)
        base = "languages/english"
        self.hub.add(install.pocketRepo, install.pocketRev, {f"{base}/model.safetensors": b"m" * 50000001,
                                                             f"{base}/embeddings/anna.safetensors": b"a" * 2000,
                                                             f"{base}/embeddings/george.safetensors": b"g" * 2000},
                     lfs=(f"{base}/model.safetensors",))
        self.hub.add(install.pocketRepo, install.pocketTokRev, {f"{base}/tokenizer.json": b"{}" * 600})
        dest = self.folder / "data" / "models" / "pocket"
        with mock.patch.object(install, "pocketTemplate", return_value=template):
            lock = install.installPocket(dest)
        self.assertIn("pocket-tts==4.0.1", self.packages.commands[-1])
        ids = []
        for voice in lock["voices"]:
            ids.append(voice["id"])
        self.assertEqual(ids, ["anna", "george"])
        self.assertEqual(lock["default_voice"], "anna")
        self.assertNotIn("hf://", (dest / "config.yaml").read_text())
        self.assertTrue(lock["files"]["config.yaml"]["made_here"])


#fake runtime installs, venv commands make the python file, package versions answer from what was installed
class FakeRuntimes:

    def __init__(self, pythonVersion="3.12"):
        self.packages = FakePackages()
        self.commands = []
        self.pythonVersion = pythonVersion

    def run(self, cmd):
        self.commands.append(cmd)
        if "venv" in cmd:
            python = runtimePython(Path(cmd[-1]))
            python.parent.mkdir(parents=True, exist_ok=True)
            python.write_text("")
            os.chmod(python, 0o755)
            return 0
        for item in cmd:
            if item.endswith(".whl"):
                name, version = Path(item).name.split("-")[:2]
                self.packages.versions[name] = version
        return self.packages.run(cmd)

    def capture(self, cmd):
        code = cmd[-1]
        if "sys.version_info" in code:
            return self.pythonVersion
        if "importlib.metadata" in code:
            name = code.split("m.version(")[1].split(")")[0].strip("'\"")
            return self.packages.version(name)
        return None


class StandaloneTestCase(HubTestCase):

    def setUp(self):
        super().setUp()
        self.runtimes = FakeRuntimes()
        self.enterContext(mock.patch.object(standalone, "run", self.runtimes.run))
        self.enterContext(mock.patch.object(standalone, "capture", self.runtimes.capture))
        self.enterContext(mock.patch.object(standalone.shutil, "which", return_value="/usr/bin/uv"))


#a fake kitten repo at a commit, mini model config with voice aliases
def addKittenRepo(fake, commit):
    config = {"type": "ONNX1", "model_file": "kitten_tts_mini_v0_8.onnx", "voices": "voices.npz",
              "voice_aliases": {"Bella": "expr-voice-2-f", "Jasper": "expr-voice-2-m", "../x": "expr-voice-3-m"},
              "speed_priors": {}}
    files = {"config.json": json.dumps(config).encode(), "kitten_tts_mini_v0_8.onnx": b"o" * 5000001,
             "voices.npz": b"v" * 2000}
    fake.add(standalone.kittenRepo, commit, files, lfs=("kitten_tts_mini_v0_8.onnx", "voices.npz"))
    fake.branches[standalone.kittenRepo] = commit


class TestKittenInstaller(StandaloneTestCase):

    def testWheelModelAndLock(self):
        wheel = b"not really a wheel"
        self.hub.addUrl(standalone.kittenWheelUrl, wheel)
        self.enterContext(mock.patch.object(standalone, "kittenWheelSha256", hashlib.sha256(wheel).hexdigest()))
        addKittenRepo(self.hub, "a" * 40)
        dest = self.folder / "data" / "models" / "kitten"
        lock = standalone.installKitten(dest)
        #a python 3.12 runtime made with uv, the wheel with --no-deps, the pinned dependencies after it
        self.assertEqual(self.runtimes.commands[0][:5], ["uv", "venv", "--clear", "--python", "3.12"])
        wheelInstall = self.runtimes.commands[1]
        self.assertIn("--no-deps", wheelInstall)
        self.assertTrue(wheelInstall[-1].endswith(standalone.kittenWheelName))
        for dep in standalone.kittenDeps:
            self.assertIn(dep, self.runtimes.commands[2])
        #the wheel download folder is gone
        self.assertEqual(list(dest.glob(".wheel-*")), [])
        self.assertEqual(sorted(lock["files"]), ["config.json", "model.onnx", "voices.npz"])
        self.assertEqual(lock["sources"], [{"repo": standalone.kittenRepo, "revision": "a" * 40}])
        self.assertEqual(lock["voices"], [{"id": "Bella", "file": "voices.npz", "accent": "US", "gender": "female"},
                                          {"id": "Jasper", "file": "voices.npz", "accent": "US", "gender": "male"}])
        self.assertEqual(lock["package"], {"name": "kittentts", "version": "0.8.1"})
        #the first install pinned the commit main pointed at, a reinstall keeps it even when main moved
        addKittenRepo(self.hub, "b" * 40)
        self.hub.calls.clear()
        again = standalone.installKitten(dest)
        self.assertEqual(again["sources"][0]["revision"], "a" * 40)
        for url in self.hub.calls:
            self.assertNotIn("b" * 40, url)

    def testWheelWithAnotherHashIsRefused(self):
        self.hub.addUrl(standalone.kittenWheelUrl, b"tampered wheel")
        dest = self.folder / "k"
        with self.assertRaisesRegex(hub.InstallError, "SHA-256 mismatch for kittentts"):
            standalone.installKitten(dest)
        self.assertEqual(list(dest.glob(".wheel-*")), [])
        for cmd in self.runtimes.commands:
            self.assertNotIn("--no-deps", cmd)

    def testNoSuitablePythonWithoutUv(self):
        with mock.patch.object(standalone.shutil, "which", return_value=None):
            self.runtimes.pythonVersion = "3.13"
            with self.assertRaisesRegex(hub.InstallError, "needs Python 3.12 or 3.11"):
                standalone.installKitten(self.folder / "k")

    def testTheRealWheelPinIsTheOfficialRelease(self):
        self.assertTrue(standalone.kittenWheelUrl.startswith("https://github.com/KittenML/KittenTTS/releases/"))
        self.assertEqual(len(standalone.kittenWheelSha256), 64)


#model card text for a voice, clean or lessac based
def card(base):
    return f"# Model card\n\n## Dataset\n\n* License: CC BY 4.0\n\n## Training\n\nFinetuned from {base}.\n".encode()


#a fake piper voices repo, one voice lessac based and one missing
def addPiperRepo(fake, commit):
    files = {}
    lfs = []
    for voice in standalone.piperVoices:
        if voice["id"] == "en_US-norman-medium":
            continue
        base = f"{voice['path']}/{voice['id']}"
        files[base + ".onnx"] = voice["id"].encode() * 400000
        lfs.append(base + ".onnx")
        config = {"audio": {"sample_rate": 22050}, "language": {"code": voice["id"][:5]}, "dataset": "x" * 200}
        files[base + ".onnx.json"] = json.dumps(config).encode()
        files[f"{voice['path']}/MODEL_CARD"] = card("hifi_tts_92")
    files["en/en_US/kathleen/medium/MODEL_CARD"] = card("U.S. English lessac voice (medium quality)")
    fake.add(standalone.piperRepo, commit, files, lfs=lfs)
    fake.branches[standalone.piperRepo] = commit


class TestPiperInstaller(StandaloneTestCase):

    def testAllowListModelCardsAndLock(self):
        addPiperRepo(self.hub, "c" * 40)
        dest = self.folder / "data" / "models" / "piper"
        lock = standalone.installPiper(dest)
        #piper-tts with its wheel hashes, then its two dependencies
        hashed = self.runtimes.commands[1]
        self.assertIn("--require-hashes", hashed)
        self.assertIn("--no-deps", hashed)
        self.assertEqual(self.runtimes.packages.commands[0][-1], "piper-tts==1.8.0")
        for dep in standalone.piperDeps:
            self.assertIn(dep, self.runtimes.commands[2])
        ids = []
        for voice in lock["voices"]:
            ids.append(voice["id"])
        #kathleen has a lessac model card and norman is not in the repo
        self.assertEqual(ids, ["en_GB-cori-medium", "en_GB-alba-medium", "en_GB-jenny_dioco-medium",
                               "en_US-joe-medium"])
        self.assertFalse((dest / "voices" / "en_US-kathleen-medium.onnx").exists())
        self.assertFalse((dest / "voices" / "en_US-kathleen-medium.MODEL_CARD").exists())
        self.assertNotIn("voices/en_US-kathleen-medium.onnx.json", lock["files"])
        self.assertEqual(lock["default_voice"], "en_GB-cori-medium")
        self.assertEqual(lock["voices"][2]["name"], "Jenny (Dioco)")
        self.assertIn("GPL-3.0", lock["licence"])
        #the model card is kept with each voice
        self.assertIn("voices/en_GB-cori-medium.MODEL_CARD", lock["files"])
        self.assertEqual(lock["sources"][0]["revision"], "c" * 40)
        for voice in standalone.piperVoices:
            self.assertNotIn("lessac", voice["id"])
            self.assertNotIn("hfc_", voice["id"])

    def testCardWords(self):
        self.assertEqual(standalone.cardProblem("Trained from scratch. License: CC0"), "")
        self.assertIn("lessac", standalone.cardProblem("Finetuned from U.S. English lessac voice"))
        self.assertIn("by-nc", standalone.cardProblem("License: CC BY-NC-SA 4.0"))


class TestCommandLine(unittest.TestCase):

    def testServerEnginesGoToTheirInstallers(self):
        folder = tempFolder(self)
        settings = types.SimpleNamespace(dataDir=folder / "data")
        seen = []

        def fakeInstaller(dest):
            seen.append(dest)
            #rule 0: the installer contract stops with InstallError
            raise hub.InstallError("no network in tests")

        for engine in ("kitten", "piper"):
            with self.subTest(engine=engine):
                with mock.patch.object(voice_install, "serverParts", return_value=(fakeInstaller, None)):
                    self.assertEqual(voice_install.installServerCli(engine, settings), 1)
        self.assertEqual(seen, [folder / "data" / "models" / "kitten", folder / "data" / "models" / "piper"])

    def testKokoroOptionsOnlyForKokoro(self):
        with self.assertRaises(SystemExit):
            voice_install.main(["piper", "--no-download"])


if __name__ == "__main__":
    unittest.main()
