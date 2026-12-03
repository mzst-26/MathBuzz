#Kitten TTS and Piper, the voices that run as their own process, tested with fake runtimes and no downloads
import json
import os
import sys
import sysconfig
import time
import unittest
from pathlib import Path

from testing import AppTestCase
from testing import tempFolder
from voicefakes import frames
from voicefakes import kinds
from voicefakes import writeLock
from voicefakes import writeScript

from mathbuzz.voices.kitten import KittenEngine
from mathbuzz.voices.kitten import workerScript
from mathbuzz.voices.piper import PiperEngine
from mathbuzz.voices.process import processEnv
from mathbuzz.voices.process import runtimePython

#a stand in for the kittentts package, it records what it was given and returns 2400 samples at speed 1
fakeKittenModule = '''
import json
import os
import numpy as np


class KittenTTS_1_Onnx:

    def __init__(self, model_path, voices_path, speed_priors, voice_aliases):
        if os.environ.get("FAKE_KITTEN_FAIL_LOAD"):
            raise RuntimeError("no espeak here")
        self.aliases = voice_aliases
        print("a library printing to stdout must not break the frames")

    def generate(self, text, voice, speed, clean_text):
        if voice not in self.aliases:
            raise ValueError("unknown voice " + voice)
        if text == "crash":
            os._exit(3)
        with open(os.environ["FAKE_KITTEN_LOG"], "a") as f:
            f.write(json.dumps([text, voice, speed]) + "\\n")
        return np.full(int(2400 / speed), 0.25, dtype=np.float32)
'''

#a stand in for python -m piper --output-raw, it writes 16 bit audio and records its arguments and input
fakePiperScript = '''
import json
import os
import sys
args = sys.argv[1:]
text = sys.stdin.read()
with open(os.environ.get("HOME", ".") + "/piper-calls.jsonl", "a") as f:
    f.write(json.dumps({"args": args, "text": text}) + "\\n")
if "fail" in text:
    sys.stderr.write("espeak: something broke\\n")
    sys.exit(2)
count = 2205
if "--length-scale" in args:
    count = int(count * float(args[args.index("--length-scale") + 1]))
sys.stdout.buffer.write((1000).to_bytes(2, "little", signed=True) * count)
'''

kittenAliases = {"Bella": "expr-voice-2-f", "Jasper": "expr-voice-2-m"}


#an installed kitten folder with a fake runtime python and a fake kittentts package
def makeKitten(dataDir):
    d = dataDir / "models" / "kitten"
    d.mkdir(parents=True)
    config = {"type": "ONNX1", "model_file": "kitten_tts_mini_v0_8.onnx", "voices": "voices.npz",
              "voice_aliases": kittenAliases, "speed_priors": {}}
    (d / "config.json").write_text(json.dumps(config))
    (d / "model.onnx").write_bytes(b"onnx" * 100)
    (d / "voices.npz").write_bytes(b"npz" * 100)
    voices = [{"id": "Bella", "file": "voices.npz", "accent": "US", "gender": "female"},
              {"id": "Jasper", "file": "voices.npz", "accent": "US", "gender": "male"}]
    writeLock(d, ["config.json", "model.onnx", "voices.npz"], voices, "Bella", "kitten")
    python = runtimePython(d / "runtime")
    python.parent.mkdir(parents=True)
    os.symlink(sys.executable, python)
    package = d / "fakepkg" / "kittentts"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "onnx_model.py").write_text(fakeKittenModule)
    return d


#an installed piper folder whose runtime python is the fake piper script
def makePiper(dataDir):
    d = dataDir / "models" / "piper"
    (d / "voices").mkdir(parents=True)
    voices = []
    files = []
    for name, accent, gender in (("en_GB-cori-medium", "UK", "female"), ("en_US-joe-medium", "US", "male")):
        (d / "voices" / f"{name}.onnx").write_bytes(name.encode() * 40)
        config = {"audio": {"sample_rate": 22050}, "inference": {"length_scale": 1.0}, "language": {"code": "en"}}
        (d / "voices" / f"{name}.onnx.json").write_text(json.dumps(config))
        voices.append({"id": name, "name": name.split("-")[1].title(), "file": f"voices/{name}.onnx",
                       "config": f"voices/{name}.onnx.json", "accent": accent, "gender": gender})
        files.append(f"voices/{name}.onnx")
        files.append(f"voices/{name}.onnx.json")
    writeLock(d, files, voices, "en_GB-cori-medium", "piper")
    writeScript(runtimePython(d / "runtime"), fakePiperScript)
    return d


#the kitten engine with the fake package on its path and a call log
class SpyKittenEngine(KittenEngine):

    #the fake runtime python is a link to the test python, outside its virtual environment, so it gets the
    #packages of the test environment the way a real kitten runtime has numpy in its own
    def environment(self):
        env = processEnv(self.dir)
        paths = [str(self.dir / "fakepkg"), sysconfig.get_paths()["purelib"], sysconfig.get_paths()["platlib"]]
        env["PYTHONPATH"] = os.pathsep.join(paths)
        env["FAKE_KITTEN_LOG"] = str(self.dir / "calls.jsonl")
        if os.environ.get("FAKE_KITTEN_FAIL_LOAD"):
            env["FAKE_KITTEN_FAIL_LOAD"] = "1"
        return env

    #without -I so PYTHONPATH reaches the fake package, the real command uses -I
    def command(self):
        return [str(runtimePython(self.runtime)), str(workerScript), str(self.dir)]


#the json lines of a log file
def logLines(path):
    out = []
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        out.append(json.loads(line))
    return out


#the number of 16 bit samples in the audio frames of an answer
def sampleCount(content):
    count = 0
    for kind, payload in frames(content):
        if kind == "A":
            count += len(payload) // 2
    return count


class TestProcessEngines(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        self.dataDir = self.settings.dataDir
        self.service = self.client.app.state.tts

    def useTestKitten(self):
        engine = SpyKittenEngine(self.dataDir)
        self.service.runners["kitten"].engine = engine
        return engine

    def testNotInstalledSaysHow(self):
        listing = self.client.get("/api/tts/voices").json()
        byId = {}
        for entry in listing["engines"]:
            byId[entry["id"]] = entry
        self.assertIn("./start --get-voice kitten", byId["kitten"]["detail"])
        self.assertIn("./start --get-voice piper", byId["piper"]["detail"])
        self.assertIn("GPL-3.0", byId["piper"]["licence"])
        self.assertEqual(self.client.post("/api/tts", json={"text": "Hi.", "engine": "kitten"}).status_code, 409)
        self.assertEqual(self.client.post("/api/tts", json={"text": "Hi.", "engine": "piper"}).status_code, 409)

    def testKittenWorkerSpeaksWithItsOwnSpeed(self):
        d = makeKitten(self.dataDir)
        engine = self.useTestKitten()
        status = engine.status()
        self.assertTrue(status.installed, status.detail)
        self.assertEqual(status.defaultVoice, "Bella")
        self.assertEqual(status.voices[1].public(), {"id": "Jasper", "label": "Jasper (US, male)", "accent": "US",
                                                     "gender": "male"})
        answer = self.client.post("/api/tts", json={"text": "One here. Two here.", "engine": "kitten"})
        self.assertEqual(kinds(answer.content), "HASASE")
        head = json.loads(frames(answer.content)[0][1])
        self.assertEqual(head["sample_rate"], 24000)
        self.assertIs(head["loaded_now"], True)
        self.assertEqual(sampleCount(answer.content), 4800)
        #speed goes to the model itself, no stretch
        answer = self.client.post("/api/tts", json={"text": "Fast.", "engine": "kitten", "voice": "Jasper",
                                                    "speed": 1.5})
        head = json.loads(frames(answer.content)[0][1])
        self.assertEqual(head["speed_mode"], "none")
        self.assertIs(head["loaded_now"], False)
        self.assertEqual(sampleCount(answer.content), 1600)
        calls = logLines(d / "calls.jsonl")
        self.assertEqual(calls, [["One here.", "Bella", 1.0], ["Two here.", "Bella", 1.0], ["Fast.", "Jasper", 1.5]])
        #one worker process kept warm, gone after unload
        proc = engine.proc
        self.assertIsNone(proc.poll())
        engine.unload()
        self.assertIsNotNone(proc.poll())

    def testKittenErrorsAndCrashes(self):
        makeKitten(self.dataDir)
        engine = self.useTestKitten()
        answer = self.client.post("/api/tts", json={"text": "crash", "engine": "kitten"})
        found = frames(answer.content)
        self.assertEqual(found[-1][0], "X")
        self.assertIn("Kitten TTS", json.loads(found[-1][1])["detail"])
        #a crashed worker is started again on the next request
        self.assertFalse(engine.isLoaded())
        answer = self.client.post("/api/tts", json={"text": "Fine again.", "engine": "kitten"})
        self.assertEqual(kinds(answer.content), "HASE")
        engine.unload()

    def testKittenRefusesChangedFilesAndShowsLoadErrors(self):
        d = makeKitten(self.dataDir)
        self.useTestKitten()
        model = d / "model.onnx"
        model.write_bytes(b"EVIL" + model.read_bytes()[4:])
        found = frames(self.client.post("/api/tts", json={"text": "Hi.", "engine": "kitten"}).content)
        self.assertEqual(found[0][0], "X")
        self.assertIn("checksum", json.loads(found[0][1])["detail"])
        self.assertFalse((d / "calls.jsonl").exists())

    def testKittenLoadFailureIsReported(self):
        makeKitten(self.dataDir)
        self.useTestKitten()
        os.environ["FAKE_KITTEN_FAIL_LOAD"] = "1"
        self.addCleanup(os.environ.pop, "FAKE_KITTEN_FAIL_LOAD", None)
        found = frames(self.client.post("/api/tts", json={"text": "Hi.", "engine": "kitten"}).content)
        self.assertEqual(found[0][0], "X")
        self.assertIn("no espeak here", json.loads(found[0][1])["detail"])

    def testPiperRunsAsItsOwnProgramWithTextOnStdin(self):
        d = makePiper(self.dataDir)
        status = PiperEngine(self.dataDir).status()
        self.assertTrue(status.installed, status.detail)
        self.assertEqual(status.voices[0].label, "Cori (UK, female)")
        answer = self.client.post("/api/tts", json={"text": "Hello there.", "engine": "piper"})
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(kinds(answer.content)[0], "H")
        self.assertTrue(kinds(answer.content).endswith("SE"))
        head = json.loads(frames(answer.content)[0][1])
        self.assertEqual(head["sample_rate"], 22050)
        self.assertEqual(head["voice"], "en_GB-cori-medium")
        self.assertEqual(sampleCount(answer.content), 2205)
        answer = self.client.post("/api/tts", json={"text": "Quick.", "engine": "piper", "voice": "en_US-joe-medium",
                                                    "speed": 1.25})
        self.assertEqual(json.loads(frames(answer.content)[0][1])["speed_mode"], "none")
        self.assertEqual(sampleCount(answer.content), int(2205 * 0.8))
        calls = logLines(d / "piper-calls.jsonl")
        self.assertEqual(calls[0]["text"], "Hello there.\n")
        args = calls[0]["args"]
        self.assertEqual(args[:3], ["-I", "-m", "piper"])
        self.assertIn("--output-raw", args)
        self.assertEqual(args[args.index("-m", 2) + 1], str(d / "voices" / "en_GB-cori-medium.onnx"))
        #the text is never on the command line
        for arg in args:
            self.assertNotIn("Hello", arg)
        self.assertEqual(calls[1]["args"][-2:], ["--length-scale", "0.800"])

    def testPiperFailuresAndChangedFiles(self):
        d = makePiper(self.dataDir)
        found = frames(self.client.post("/api/tts", json={"text": "Please fail now.", "engine": "piper"}).content)
        self.assertEqual(found[-1][0], "X")
        self.assertIn("something broke", json.loads(found[-1][1])["detail"])
        voice = d / "voices" / "en_US-joe-medium.onnx"
        voice.write_bytes(b"EVIL" + voice.read_bytes()[4:])
        body = {"text": "Hi.", "engine": "piper", "voice": "en_US-joe-medium"}
        found = frames(self.client.post("/api/tts", json=body).content)
        self.assertEqual(found[0][0], "X")
        self.assertIn("checksum", json.loads(found[0][1])["detail"])
        #the runtime python gone means not installed
        os.unlink(runtimePython(d / "runtime"))
        status = PiperEngine(self.dataDir).status()
        self.assertFalse(status.installed)
        self.assertIn("runtime is missing", status.detail)


class TestKittenWorker(unittest.TestCase):

    #the worker keeps stdout clean for frames even when a library prints
    def testWorkerFramesSurviveLibraryPrints(self):
        import subprocess
        d = makeKitten(tempFolder(self) / "data")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(d / "fakepkg")
        env["FAKE_KITTEN_LOG"] = str(d / "calls.jsonl")
        request = json.dumps({"text": "Hi.", "voice": "Bella", "speed": 1.0}) + "\n"
        started = time.monotonic()
        result = subprocess.run([sys.executable, str(workerScript), str(d)], input=request.encode(),
                                capture_output=True, env=env, timeout=60)
        self.assertLess(time.monotonic() - started, 60)
        self.assertEqual(kinds(result.stdout), "RAE")
        self.assertIn(b"must not break", result.stderr)
        self.assertEqual(Path(workerScript).name, "kittenworker.py")


if __name__ == "__main__":
    unittest.main()
