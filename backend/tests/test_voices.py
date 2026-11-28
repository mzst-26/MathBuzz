#server voices, text chunks, time stretch, the runner, admission and the /api/tts stream with fake phonon and pocket
import asyncio
import importlib.machinery
import json
import os
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from testing import AppTestCase
from voicefakes import fakePtts
from voicefakes import frames
from voicefakes import kinds
from voicefakes import makePhonon
from voicefakes import writeLock

from learnanything.voices.base import Engine
from learnanything.voices.base import EngineError
from learnanything.voices.base import Runner
from learnanything.voices.base import Status
from learnanything.voices.base import VoiceMeta
from learnanything.voices.phonon import PhononEngine
from learnanything.voices.service import Busy
from learnanything.voices.service import TTSService
from learnanything.voices.service import maxPerGroup
from learnanything.voices.stretch import timeStretch
from learnanything.voices.text import chunksForSpeech
from learnanything.voices.text import cleanText
from learnanything.voices.text import firstShort
from learnanything.voices.text import maxChars
from learnanything.voices.text import splitSentences


class TestText(unittest.TestCase):

    #the same cases as web/src/lib/__tests__/voice.test.ts sentences
    def testSentencesMatchTheBrowserSplit(self):
        self.assertEqual(splitSentences("The reward is 0.9 here. Then gamma, e.g. 0.5, shrinks it! Done?"),
                         ["The reward is 0.9 here.", "Then gamma, e.g. 0.5, shrinks it!", "Done?"])
        self.assertEqual(splitSentences("Dr. Aly said so. It works."), ["Dr. Aly said so.", "It works."])
        self.assertEqual(splitSentences("  "), [])
        self.assertEqual(splitSentences("lower case. after a stop stays"), ["lower case. after a stop stays"])
        self.assertEqual(splitSentences('He said "Stop." Then left.'), ['He said "Stop."', "Then left."])

    def testLongSentencesAreCutAtClauses(self):
        parts = []
        for i in range(30):
            parts.append(f"clause number {i}")
        long = ", ".join(parts) + "."
        out = splitSentences(long, 120)
        self.assertGreater(len(out), 3)
        for piece in out:
            self.assertLessEqual(len(piece), 120)
        self.assertEqual(" ".join(out), long)
        text = "A fairly long opening sentence that keeps going, with a clause here and there, and then more words."
        first = firstShort([text])
        self.assertEqual(len(first), 2)
        self.assertTrue(first[0].endswith(","))
        self.assertLessEqual(len(first[0]), 91)

    def testCleanTextDropsControlCharacters(self):
        self.assertEqual(cleanText("a\x00b​c\td\n\ne‮"), "abc d e")
        self.assertEqual(chunksForSpeech("One.\x07 Two."), ["One.", "Two."])


class TestStretch(unittest.TestCase):

    def testTimeStretchChangesLengthNotPitch(self):
        rate = 24000
        t = np.arange(rate) / rate
        x = (0.5 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)
        for speed in (0.8, 1.3):
            with self.subTest(speed=speed):
                y = timeStretch(x, speed, rate)
                self.assertLessEqual(abs(len(y) - len(x) / speed), 2)
                peak = np.fft.rfftfreq(len(y), 1 / rate)[np.argmax(np.abs(np.fft.rfft(y)))]
                self.assertLess(abs(peak - 200), 3)
                #no level dips or overshoot
                middle = np.abs(y[1000:-1000])
                self.assertLessEqual(middle.max(), 0.51)
                self.assertGreater(np.percentile(middle, 99), 0.45)
        self.assertTrue(np.array_equal(timeStretch(x, 1.0, rate), x))
        with self.assertRaises(ValueError):
            timeStretch(x, 0)


#an engine that takes a little time per chunk and counts loads and parallel work
class SlowEngine(Engine):
    id = "slow"
    label = "Slow"

    def __init__(self, chunks=4, delay=0.02):
        super().__init__(Path("."))
        self.chunks = chunks
        self.delay = delay
        self.loaded = False
        self.loads = 0
        self.unloads = 0
        self.busy = 0
        self.maxBusy = 0
        self.lock = threading.Lock()
        self.made = []
        self.prepared = []

    def status(self):
        return Status(True, "ok", [VoiceMeta("v", "V")], "v")

    def isLoaded(self):
        return self.loaded

    def load(self):
        self.loads += 1
        self.loaded = True

    def unload(self):
        self.unloads += 1
        self.loaded = False

    def prepare(self, voice):
        self.prepared.append(voice)

    def rawStream(self, sentence, voice, stop, speed=1.0):
        with self.lock:
            self.busy += 1
            self.maxBusy = max(self.maxBusy, self.busy)
        try:
            for i in range(self.chunks):
                if stop.is_set():
                    return
                time.sleep(self.delay)
                self.made.append(sentence)
                yield np.full(240, 0.1, np.float32)
        finally:
            with self.lock:
                self.busy -= 1


#an engine that cannot load
class BrokenEngine(SlowEngine):

    def load(self):
        #rule 0: the engines contract reports load problems as EngineError
        raise EngineError("no model here")


#every event of one request, stop is set after some audio when asked
async def collect(runner, text, speed=1.0, stop=None, cancelAfter=None):
    if stop is None:
        stop = threading.Event()
    out = []
    audio = 0
    async for kind, value in runner.stream(text, "v", speed, stop):
        out.append((kind, value))
        if kind == "audio":
            audio += 1
        if cancelAfter is not None and audio >= cancelAfter:
            stop.set()
    return out


#how many events of a kind a list holds
def countOf(events, wanted):
    count = 0
    for kind, value in events:
        if kind == wanted:
            count += 1
    return count


class TestRunner(unittest.IsolatedAsyncioTestCase):

    async def testLoadsLazilyRunsOneAtATimeAndUnloadsWhenIdle(self):
        engine = SlowEngine()
        runner = Runner(engine, idleS=0.3)
        #nothing loads until the first request
        self.assertFalse(engine.isLoaded())
        self.assertEqual(engine.loads, 0)
        a, b = await asyncio.gather(collect(runner, "One here. Two here."), collect(runner, "Three here."))
        #one model, one synthesis at a time
        self.assertEqual(engine.loads, 1)
        self.assertEqual(engine.maxBusy, 1)
        self.assertEqual(a[0][0], "header")
        self.assertEqual(a[-1][0], "end")
        sentences = []
        for kind, value in a:
            if kind == "sentence":
                sentences.append(value)
        self.assertEqual(sentences, [0, 1])
        self.assertEqual(a[0][1]["sample_rate"], 24000)
        self.assertEqual(a[0][1]["sentences"], 2)
        self.assertEqual(countOf(b, "audio"), 4)
        self.assertEqual(engine.prepared, ["v", "v"])
        await asyncio.sleep(0.7)
        #idle, so unloaded
        self.assertEqual(engine.unloads, 1)
        self.assertFalse(engine.isLoaded())
        await collect(runner, "Again.")
        self.assertEqual(engine.loads, 2)
        runner.close()

    async def testCancellationStopsAtTheNextChunk(self):
        engine = SlowEngine(chunks=50, delay=0.01)
        runner = Runner(engine, idleS=60)
        out = await collect(runner, "A long sentence. And another one.", cancelAfter=2)
        self.assertLess(countOf(out, "audio"), 6)
        self.assertEqual(out[-1][0], "end")
        self.assertTrue(out[-1][1]["cancelled"])
        await asyncio.sleep(0.05)
        self.assertLess(len(engine.made), 8)
        self.assertEqual(engine.busy, 0)
        #cancelled before it started, so nothing is made
        stopped = threading.Event()
        stopped.set()
        out = await collect(runner, "Never.", stop=stopped)
        self.assertEqual(out, [("end", {"cancelled": True})])
        runner.close()

    async def testEngineErrorsAreReportedWithoutDying(self):
        runner = Runner(BrokenEngine(), idleS=60)
        out = await collect(runner, "Hi.")
        self.assertEqual(out, [("error", "no model here")])
        runner.close()


class TestAdmission(unittest.TestCase):

    def testOneGroupPerClient(self):
        service = TTSService(Path("."), engines={})
        a1 = service.claim("pageA", "g1")
        #the sentence fetched ahead has the same group and is kept
        a2 = service.claim("pageA", "g1")
        #another page is not affected
        b1 = service.claim("pageB", "x")
        self.assertFalse(a1.is_set())
        self.assertFalse(a2.is_set())
        #a new say() replaces the old one
        a3 = service.claim("pageA", "g2")
        self.assertTrue(a1.is_set())
        self.assertTrue(a2.is_set())
        self.assertFalse(a3.is_set())
        self.assertFalse(b1.is_set())
        for i in range(maxPerGroup - 1):
            service.claim("pageA", "g2")
        with self.assertRaises(Busy):
            service.claim("pageA", "g2")
        service.release("pageA", a3)
        self.assertEqual(service.active(), maxPerGroup - 1 + 1)
        service.close()
        self.assertTrue(b1.is_set())


#a pocket_tts model class that records its calls
class FakePocketModel:
    #rule 0: pocket-tts names the attribute sample_rate
    sample_rate = 24000
    calls = []

    #rule 0: pocket-tts names the loader load_model
    def load_model(config=None):
        FakePocketModel.calls.append(("load", config, os.environ.get("HF_HUB_OFFLINE")))
        return FakePocketModel()

    #rule 0: the method names below are the ones pocket-tts has
    def get_state_for_audio_prompt(self, path):
        FakePocketModel.calls.append(("state", Path(path).name))
        return {"voice": Path(path).stem}

    #rule 0: the same pocket-tts names
    def generate_audio_stream(self, state, text, stop=None):
        FakePocketModel.calls.append(("gen", state["voice"], text, isinstance(stop, threading.Event)))
        for i in range(2):
            yield np.full(240, 0.5, np.float32)


class TestTtsApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        self.dataDir = self.settings.dataDir

    def testVoicesListingAndSystem(self):
        fakePtts(self)
        listing = self.client.get("/api/tts/voices").json()
        phonon = listing["engines"][0]
        self.assertEqual(phonon["id"], "phonon")
        self.assertFalse(phonon["installed"])
        self.assertIn("./start --get-voice phonon", phonon["detail"])
        ids = []
        for entry in listing["engines"]:
            ids.append(entry["id"])
        self.assertEqual(ids, ["phonon", "pocket", "kitten", "piper", "kokoro"])
        #no browser voice any more, nothing installed means none
        self.assertEqual(listing["best"], "none")
        makePhonon(self.dataDir)
        listing = self.client.get("/api/tts/voices").json()
        phonon = listing["engines"][0]
        self.assertTrue(phonon["installed"])
        self.assertEqual(listing["best"], "phonon")
        self.assertEqual(phonon["default_voice"], "Maeve")
        self.assertIn("quality", phonon)
        self.assertEqual(phonon["voices"], [
            {"id": "Maeve", "label": "Maeve (UK, female)", "accent": "UK", "gender": "female"},
            {"id": "Easton", "label": "Easton (US, male)", "accent": "US", "gender": "male"}])
        voice = self.client.get("/api/system").json()["voice"]
        self.assertEqual(voice["best"], "phonon")
        self.assertTrue(voice["engines"][0]["installed"])
        #the Kokoro fields are kept
        self.assertIn("installed", voice)
        self.assertEqual(self.client.get("/api/tts/voices", headers={"x-la-token": ""}).status_code, 401)

    def testTtsStreamsFramedPcm(self):
        log = fakePtts(self, chunks=3)
        d = makePhonon(self.dataDir)
        body = {"text": "Hello there. Gamma squared is small.", "voice": "Easton", "client": "page1", "group": "g1"}
        answer = self.client.post("/api/tts", json=body)
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.headers["content-type"], "application/octet-stream")
        self.assertEqual(answer.headers["cache-control"], "no-store")
        self.assertEqual(kinds(answer.content), "HAAASAAASE")
        found = frames(answer.content)
        head = json.loads(found[0][1])
        self.assertEqual(head["sample_rate"], 24000)
        self.assertEqual(head["format"], "pcm16le")
        self.assertEqual(head["voice"], "Easton")
        self.assertEqual(head["speed_mode"], "none")
        self.assertIs(head["loaded_now"], True)
        pcm = np.frombuffer(found[1][1], "<i2")
        self.assertEqual(len(pcm), 480)
        self.assertLessEqual(abs(int(pcm[0]) - int(0.25 * 32767)), 1)
        self.assertIs(json.loads(found[-1][1])["cancelled"], False)
        init = None
        streams = []
        for entry in log:
            if entry[0] == "init" and init is None:
                init = entry
            if entry[0] == "stream":
                streams.append(entry[1:])
        #the local folder, never hf://, the local catalog, english and the q8 weights
        self.assertEqual(init, ("init", str(d), "en", "q8", str(d / "voices.jsonl")))
        self.assertEqual(streams, [("Hello there.", "Easton"), ("Gamma squared is small.", "Easton")])
        self.assertIn(("closed", "Hello there.", 3), log)
        #the default voice, and speed time stretched at the same pitch
        answer = self.client.post("/api/tts", json={"text": "Hello there.", "speed": 1.25})
        found = frames(answer.content)
        head = json.loads(found[0][1])
        self.assertEqual(head["voice"], "Maeve")
        self.assertEqual(head["speed_mode"], "stretch")
        self.assertIs(head["loaded_now"], False)
        samples = 0
        for kind, payload in found:
            if kind == "A":
                samples += len(payload) // 2
        self.assertLessEqual(abs(samples - 1440 / 1.25), 2)

    def testTtsInputChecks(self):
        fakePtts(self)
        #not installed, the answer says how
        self.assertEqual(self.client.post("/api/tts", json={"text": "Hi."}).status_code, 409)
        makePhonon(self.dataDir)
        ok = {"text": "Hi.", "engine": "phonon"}
        self.assertEqual(self.client.post("/api/tts", json=ok).status_code, 200)
        bads = ({"text": "x" * (maxChars + 1)}, {"text": ""}, {"text": "   \x00 "}, {"voice": "Zed"},
                {"voice": "../../etc/passwd"}, {"engine": "espeak"}, {"engine": "system"}, {"client": "a b"},
                {"group": "x" * 65}, {"text": 5}, {"speed": 50})
        for bad in bads:
            with self.subTest(bad=bad):
                body = dict(ok)
                body.update(bad)
                self.assertEqual(self.client.post("/api/tts", json=body).status_code, 422)
        pocket = dict(ok)
        pocket["engine"] = "pocket"
        self.assertEqual(self.client.post("/api/tts", json=pocket).status_code, 409)
        self.assertEqual(self.client.post("/api/tts", json=ok, headers={"x-la-token": ""}).status_code, 401)
        evil = self.client.post("/api/tts", json=ok, headers={"origin": "http://evil.example"})
        self.assertEqual(evil.status_code, 403)
        self.assertEqual(self.client.post("/api/tts", json=ok, headers={"host": "evil.example"}).status_code, 421)

    def testTamperedOrLinkedFilesFailClosed(self):
        log = fakePtts(self)
        d = makePhonon(self.dataDir)
        model = d / "model.q8.gguf"
        #same size, different bytes
        model.write_bytes(b"EVIL" + model.read_bytes()[4:])
        answer = self.client.post("/api/tts", json={"text": "Hi."})
        found = frames(answer.content)
        self.assertEqual(kinds(answer.content), "X")
        self.assertIn("checksum", json.loads(found[0][1])["detail"])
        #the native runtime never saw the file
        for entry in log:
            self.assertNotEqual(entry[0], "init")
        #a voice swapped for a link is not installed any more
        d = makePhonon(self.dataDir)
        voice = d / "voices" / "Easton.safetensors"
        outside = self.dataDir / "elsewhere.bin"
        outside.write_bytes(voice.read_bytes())
        voice.unlink()
        os.symlink(outside, voice)
        status = PhononEngine(self.dataDir).status()
        self.assertFalse(status.installed)
        self.assertIn("Easton", status.detail)

    def testPocketEngineWithAFakeRuntime(self):
        FakePocketModel.calls = []
        module = types.ModuleType("pocket_tts")
        module.__spec__ = importlib.machinery.ModuleSpec("pocket_tts", None)
        #rule 0: the class name pocket-tts exports
        module.TTSModel = FakePocketModel
        self.enterContext(mock.patch.dict(sys.modules, {"pocket_tts": module}))
        env = dict(os.environ)
        env.pop("HF_HUB_OFFLINE", None)
        self.enterContext(mock.patch.dict(os.environ, env, clear=True))
        d = self.dataDir / "models" / "pocket"
        (d / "voices").mkdir(parents=True)
        (d / "model.safetensors").write_bytes(b"w" * 100)
        (d / "tokenizer.json").write_text("{}")
        (d / "config.yaml").write_text(f"weights_path: '{d / 'model.safetensors'}'\n")
        (d / "voices" / "anna.safetensors").write_bytes(b"a" * 100)
        files = ["model.safetensors", "tokenizer.json", "config.yaml", "voices/anna.safetensors"]
        voice = {"id": "anna", "file": "voices/anna.safetensors", "accent": "UK", "gender": "female"}
        writeLock(d, files, [voice], "anna", "pocket")
        answer = self.client.post("/api/tts", json={"text": "One. Two.", "engine": "pocket"})
        self.assertEqual(kinds(answer.content), "HAASAASE")
        calls = FakePocketModel.calls
        self.assertEqual(calls[0], ("load", str(d / "config.yaml"), "1"))
        self.assertIn(("gen", "anna", "Two.", True), calls)
        #the voice state is reused
        states = 0
        for call in calls:
            if call[0] == "state":
                states += 1
        self.assertEqual(states, 1)
        (d / "config.yaml").write_text("weights_path: hf://somewhere/else\n")
        writeLock(d, files, [{"id": "anna", "file": "voices/anna.safetensors"}], "anna", "pocket")
        self.client.app.state.tts.runners["pocket"].engine.unload()
        answer = self.client.post("/api/tts", json={"text": "Hi.", "engine": "pocket"})
        found = frames(answer.content)
        self.assertEqual(found[0][0], "X")
        self.assertIn("remote", json.loads(found[0][1])["detail"])


class TestRealPtts(unittest.TestCase):

    #the real wheel without weights, the calls the engine makes exist and our pins are the package pins
    def testRealPttsApiSurface(self):
        from learnanything.voices import install
        saved = sys.modules.pop("ptts", None)
        if saved is not None:
            self.addCleanup(sys.modules.__setitem__, "ptts", saved)
        try:
            import ptts
        except ImportError:
            self.skipTest("ptts is not installed")
        self.assertEqual(ptts.__version__, install.pttsVersion)
        self.assertEqual(ptts.DEFAULT_MODEL, f"hf://{install.phononModel[0]}@{install.phononModel[1]}")
        self.assertEqual(ptts.DEFAULT_VOICE_CATALOG, f"hf://{install.phononVoices[0]}@{install.phononVoices[1]}")
        for name in ("stream", "synth", "voices", "sample_rate", "add_voice", "set_conditions"):
            self.assertTrue(hasattr(ptts.TTS, name), name)
        self.assertTrue(callable(ptts.set_num_threads))
        self.assertIn("q8_0", ptts.available_quants())
        self.assertEqual(ptts.normalize("x = 2.5", lang="en"), "x equals 2 point 5")
        #a missing local folder fails, it is never a download
        with self.assertRaisesRegex(LookupError, "no checkpoint"):
            ptts.TTS(str(Path("/nonexistent/phonon")), lang="en", quant="q8")


if __name__ == "__main__":
    unittest.main()
