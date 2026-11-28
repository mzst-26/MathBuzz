#regression tests for the independent audit of 21 Nov 2026, the server items: I2 and M4 explanation check, M1 voice
#files, M2 security headers, document files, I4 voice installer, M9 the start script
#the video items are in test_audit_nov21.py
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from testing import AppTestCase
from testing import makePdf
from testing import tempFolder
from testing import waitJobs
from videohelp import createModule
from videohelp import vdb
from videohelp import waitReady

from learnanything import voice_install as vi
from learnanything.ai.fake import FakeProvider
from learnanything.ai.fake.explain import explainCheck
from learnanything.voice import voiceBytes

root = Path(__file__).resolve().parents[2]


#a folder with a model that looks like an onnx file and voices of the right size
def fakeModel(d, voices=("bf_emma", "bm_george")):
    (d / "voices").mkdir(parents=True, exist_ok=True)
    with (d / "model.onnx").open("wb") as f:
        f.write(b"\x08\x07")
        f.truncate(60000000)
    for v in voices:
        (d / "voices" / f"{v}.bin").write_bytes(b"\0" * voiceBytes)


#a numpy file of the given raw bytes
def npyBytes(raw, shape=(510, 1, 256)):
    header = repr({"descr": "<f4", "fortran_order": False, "shape": shape}).encode("latin1")
    header += b" " * (-(10 + len(header) + 1) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + raw


#the hash of a file
def digestOf(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


#a module with its first unit ready, its id, the unit id and the steps of the stored page
def unitSteps(client):
    mid = createModule(client)
    m = waitReady(client, mid)
    uid = m["units"][0]["id"]
    stored = json.loads(vdb(client).one("SELECT page_json FROM units WHERE id=?", (uid,))["page_json"])
    steps = []
    for sec in stored["sections"]:
        steps.extend(sec.get("steps") or [])
    return mid, uid, steps


def stepWithIdeas(steps, skip=None):
    for s in steps:
        if len(s["key_ideas"]) >= 2 and (skip is None or s["id"] != skip):
            return s
    return None


#a provider that counts the calls of the explanation check
class CountingProvider(FakeProvider):

    def __init__(self):
        super().__init__()
        self.explainCalls = 0
        self.responders["ExplainCheck"] = self.counted

    def counted(self, request):
        self.explainCalls += 1
        return explainCheck(request)


class TestExplainCheck(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp(CountingProvider())

    def testNearEmptyExplanationIsRefusedWithoutAModelCallOrSignal(self):
        client = self.client
        mid, uid, steps = unitSteps(client)
        st = stepWithIdeas(steps)
        before = vdb(client).one("SELECT COUNT(*) AS n FROM step_events")["n"]
        for text in ("x", "?", "it is the thing", "no idea"):
            r = client.post(f"/api/units/{uid}/steps/{st['id']}/explain", json={"text": text})
            self.assertEqual(r.status_code, 422, text)
            self.assertIn("sentence or two", r.json()["detail"], text)
        self.assertEqual(self.provider.explainCalls, 0)
        self.assertEqual(vdb(client).one("SELECT COUNT(*) AS n FROM step_events")["n"], before)
        learning = client.get(f"/api/modules/{mid}/learning").json()
        for s in learning["struggles"]:
            self.assertNotEqual(s["step_id"], st["id"])
        self.assertNotIn(st["id"], client.get(f"/api/units/{uid}").json()["explain_checks"])

    def testMissingKeyIdeasAreNamedOnlyAfterARealAttempt(self):
        client = self.client
        mid, uid, steps = unitSteps(client)
        st = stepWithIdeas(steps)
        url = f"/api/units/{uid}/steps/{st['id']}/explain"
        short = client.post(url, json={"text": "bananas are yellow and grow on trees"}).json()
        self.assertEqual(short["key_ideas_missing"], [])
        self.assertTrue(short["key_ideas_hidden"])
        self.assertGreaterEqual(short["key_ideas_missing_count"], 2)
        for k in st["key_ideas"]:
            if len(k) > 4:
                self.assertNotIn(k, json.dumps(short))
        stored = client.get(f"/api/units/{uid}").json()["explain_checks"][st["id"]]
        self.assertEqual(stored["key_ideas_missing"], [])
        self.assertTrue(stored["key_ideas_hidden"])
        #a real attempt of 8 or more content words that found nothing still counts only, the first real attempt
        longOff = "bananas are yellow fruit that grow on tall green trees in warm sunny places"
        r1 = client.post(url, json={"text": longOff}).json()
        self.assertTrue(r1["real_attempt"])
        self.assertEqual(r1["key_ideas_missing"], [])
        self.assertTrue(r1["key_ideas_hidden"])
        #the second real attempt names them
        r2 = client.post(url, json={"text": longOff + " today"}).json()
        self.assertTrue(r2["key_ideas_missing"])
        self.assertFalse(r2["key_ideas_hidden"])
        #on another step, a real attempt that found one idea names the rest at once
        other = stepWithIdeas(steps, skip=st["id"])
        text = (f"I think {other['key_ideas'][0]} matters here because the step explains it with a small worked "
                "example")
        r3 = client.post(f"/api/units/{uid}/steps/{other['id']}/explain", json={"text": text}).json()
        self.assertTrue(r3["key_ideas_found"])
        self.assertTrue(r3["key_ideas_missing"])
        self.assertFalse(r3["key_ideas_hidden"])
        left = set(other["key_ideas"]) - set(r3["key_ideas_found"])
        self.assertTrue(set(r3["key_ideas_missing"]) <= left)

    def testLegacyStoredChecksAreHiddenToo(self):
        client = self.client
        mid, uid, steps = unitSteps(client)
        st = steps[0]
        u = vdb(client).one("SELECT space_id FROM units WHERE id=?", (uid,))
        old = {"ok": True, "verdict": "not_yet", "key_ideas_found": [], "key_ideas_missing": ["secret idea"],
               "key_ideas_total": 1}
        vdb(client).execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, text, verdict, "
                            "created_at) VALUES ('legacy1', ?, ?, ?, 'explain', ?, 'x', 'not_yet', ?)",
                            (u["space_id"], uid, st["id"], json.dumps(old), time.time() + 10))
        got = client.get(f"/api/units/{uid}").json()["explain_checks"][st["id"]]
        self.assertEqual(got["key_ideas_missing"], [])
        self.assertTrue(got["key_ideas_hidden"])
        self.assertEqual(got["key_ideas_missing_count"], 1)

    def testCheckFeedbackChecksIdFormatAndOwnership(self):
        client = self.client
        mid, uid, steps = unitSteps(client)
        st = None
        for s in steps:
            if s["key_ideas"]:
                st = s
                break
        text = "bananas are yellow and grow on trees"
        cid = client.post(f"/api/units/{uid}/steps/{st['id']}/explain", json={"text": text}).json()["check_id"]
        self.assertEqual(client.post("/api/explain-checks/bad.id!/feedback", json={"value": 1}).status_code, 404)
        self.assertEqual(client.post(f"/api/explain-checks/{'a' * 81}/feedback", json={"value": 1}).status_code, 404)
        sp = vdb(client).one("SELECT id, profile_json FROM spaces WHERE id=?", (mid,))
        prof = json.loads(sp["profile_json"])
        prof.pop("module", None)
        vdb(client).execute("UPDATE spaces SET profile_json=? WHERE id=?", (json.dumps(prof), mid))
        r = client.post(f"/api/explain-checks/{cid}/feedback", json={"value": 1})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"], "legacy")
        rows = vdb(client).all("SELECT 1 FROM step_events WHERE kind='check_feedback' AND text=?", (cid,))
        self.assertFalse(rows)


class TestServing(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testVoiceFilesAreServedOnlyAsRegularFilesOfTheRightSize(self):
        client = self.client
        kd = self.settings.dataDir / "models" / "kokoro"
        fakeModel(kd)
        self.assertEqual(client.get("/models/kokoro/voices/bf_emma.bin").status_code, 200)
        outside = self.folder / "secret.bin"
        outside.write_bytes(b"s" * voiceBytes)
        os.unlink(kd / "voices" / "bm_george.bin")
        os.symlink(outside, kd / "voices" / "bm_george.bin")
        self.assertEqual(client.get("/models/kokoro/voices/bm_george.bin").status_code, 404)
        self.assertNotIn("bm_george", client.get("/models/kokoro/voices/index.json").json())
        #a wrong size is not served
        (kd / "voices" / "af_heart.bin").write_bytes(b"x" * 10)
        self.assertEqual(client.get("/models/kokoro/voices/af_heart.bin").status_code, 404)
        big = self.folder / "big.onnx"
        shutil.move(kd / "model.onnx", big)
        os.symlink(big, kd / "model.onnx")
        self.assertEqual(client.get("/models/kokoro/model.onnx").status_code, 404)
        os.unlink(kd / "model.onnx")
        #far too small
        (kd / "model.onnx").write_bytes(b"\x08" + b"0" * 1000)
        self.assertEqual(client.get("/models/kokoro/model.onnx").status_code, 404)

    def testEarlyRefusalsCarryTheSecurityHeaders(self):
        client = self.client
        replies = [client.get("/api/system", headers={"host": "evil.example"}),
                   client.get("/api/system", headers={"x-la-token": "wrong"}),
                   client.post("/api/modules", headers={"origin": "http://evil.example"})]
        for r in replies:
            self.assertIn(r.status_code, (401, 403, 421))
            self.assertTrue(r.headers["content-security-policy"].startswith("default-src 'self'"))
            self.assertEqual(r.headers["x-content-type-options"], "nosniff")
            self.assertEqual(r.headers["cross-origin-embedder-policy"], "require-corp")
            self.assertEqual(r.headers["cross-origin-opener-policy"], "same-origin")
            self.assertEqual(r.headers["referrer-policy"], "no-referrer")

    def testDocumentFilesAreSameOriginAndSkipCoep(self):
        client = self.client
        sp = client.post("/api/spaces", json={"title": "x"}).json()
        pdf = makePdf(["Clustering groups similar points together."])
        res = client.post(f"/api/spaces/{sp['id']}/documents", files=[("files", ("l.pdf", pdf, "application/pdf"))])
        waitJobs(client, sp["id"])
        r = client.get(f"/api/documents/{res.json()[0]['id']}/file")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "application/pdf")
        self.assertEqual(r.headers["cross-origin-resource-policy"], "same-origin")
        self.assertEqual(r.headers["cross-origin-embedder-policy"], "unsafe-none")
        #pages stay isolated
        self.assertEqual(client.get("/").headers["cross-origin-embedder-policy"], "require-corp")


#pin the fake model and voices hashes, as the real files hashes are pinned
def trusted(src):
    pins = {}
    for f in (src / "voices").glob("*.bin"):
        pins[f.stem] = digestOf(f)
    voices = {}
    for k in vi.keepVoices:
        voices[k] = "0" * 64
    voices.update(pins)
    return mock.patch.object(vi, "modelSha256", {digestOf(src / "model.onnx")}), \
        mock.patch.object(vi, "voiceSha256", voices)


class TestVoiceInstaller(unittest.TestCase):

    def setUp(self):
        self.tmp = tempFolder(self)

    def testCopyChecksPinnedHashesAndChangesNothingOnAMismatch(self):
        src = self.tmp / "src"
        dest = self.tmp / "dest"
        fakeModel(src)
        #real pins, a fake model is not a known Kokoro file
        with self.assertRaisesRegex(vi.InstallError, "not a known Kokoro"):
            vi.copyFrom(src, dest)
        self.assertFalse((dest / "model.onnx").exists())
        self.assertEqual(list(dest.glob(".*.part")), [])
        pinModel, pinVoices = trusted(src)
        with pinModel, pinVoices:
            self.assertEqual(vi.copyFrom(src, dest), ["bf_emma", "bm_george"])
            #a tampered voice is refused and the installed files are untouched
            (src / "voices" / "bm_george.bin").write_bytes(b"\1" * voiceBytes)
            before = (dest / "voices" / "bm_george.bin").read_bytes()
            with self.assertRaisesRegex(vi.InstallError, "pinned SHA-256"):
                vi.copyFrom(src, dest)
            self.assertEqual((dest / "voices" / "bm_george.bin").read_bytes(), before)
            self.assertEqual(list(dest.rglob("*.part")), [])

    def testSymlinksAreNeverFollowed(self):
        src = self.tmp / "src"
        dest = self.tmp / "dest"
        fakeModel(src)
        pinModel, pinVoices = trusted(src)
        with pinModel, pinVoices:
            victim = self.tmp / "victim.txt"
            victim.write_text("keep me")
            (dest / "voices").mkdir(parents=True)
            #the old fixed temp name and a planted destination file
            os.symlink(victim, dest / "model.onnx.part")
            os.symlink(victim, dest / "voices" / "bf_emma.bin")
            vi.copyFrom(src, dest)
            self.assertEqual(victim.read_text(), "keep me")
            planted = dest / "voices" / "bf_emma.bin"
            self.assertFalse(os.path.islink(planted))
            self.assertEqual(os.path.getsize(planted), voiceBytes)
            #symlinked source files are refused
            src2 = self.tmp / "src2"
            fakeModel(src2)
            os.unlink(src2 / "model.onnx")
            os.symlink(src / "model.onnx", src2 / "model.onnx")
            self.assertEqual(vi.validSource(src2), [])
            with self.assertRaises(vi.InstallError):
                vi.install(self.tmp / "d2", src2)
            #a symlinked destination folder is refused
            real = self.tmp / "elsewhere"
            real.mkdir()
            os.symlink(real, self.tmp / "linked")
            with self.assertRaisesRegex(vi.InstallError, "symbolic link"):
                vi.copyFrom(src, self.tmp / "linked")
            self.assertEqual(list(real.iterdir()), [])

    def testSplitVoicesChecksPinsAndWritesThroughNoLink(self):
        raw = b"\0\0\0?" * (510 * 256)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name in vi.keepVoices:
                z.writestr(name + ".npy", npyBytes(raw))
        npz = self.tmp / "voices-v1.0.bin"
        npz.write_bytes(buf.getvalue())
        #real pins, these are not the voices of Kokoro
        with self.assertRaisesRegex(vi.InstallError, "pinned SHA-256"):
            vi.splitVoices(npz, self.tmp / "k")
        pins = {}
        for k in vi.keepVoices:
            pins[k] = hashlib.sha256(raw).hexdigest()
        with mock.patch.object(vi, "voiceSha256", pins):
            victim = self.tmp / "victim.txt"
            victim.write_text("keep me")
            os.symlink(victim, self.tmp / "k" / "voices" / "af_heart.bin")
            self.assertEqual(len(vi.splitVoices(npz, self.tmp / "k")), 9)
            self.assertEqual(victim.read_text(), "keep me")
            self.assertFalse(os.path.islink(self.tmp / "k" / "voices" / "af_heart.bin"))

    def testPinsCoverEveryKeptVoice(self):
        self.assertEqual(set(vi.voiceSha256), set(vi.keepVoices))
        for h in vi.voiceSha256.values():
            self.assertEqual(len(h), 64)
        self.assertIn(vi.releaseFiles["kokoro-v1.0.onnx"], vi.modelSha256)
        self.assertEqual(len(vi.modelSha256), 2)


class TestStartScript(unittest.TestCase):

    def testStartPassesInstallerOptionsThrough(self):
        venv = root / ".venv"
        stamp = venv / ".la-stamp"
        fresh = stamp.exists() and (venv / "bin" / "learn-anything").exists()
        for f in ("pyproject.toml", "uv.lock"):
            if (root / f).exists() and stamp.exists() and stamp.stat().st_mtime < (root / f).stat().st_mtime:
                fresh = False
        if not fresh:
            self.skipTest("the Python environment would be rebuilt by ./start")
        tmp = tempFolder(self)
        empty = tmp / "empty"
        empty.mkdir()
        env = dict(os.environ, LA_DATA_DIR=str(tmp / "data"))
        r = subprocess.run(["bash", str(root / "start"), "--get-voice", "--from", str(empty), "--no-download"],
                           capture_output=True, text=True, timeout=120, env=env, check=False)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"{empty} does not hold a usable voice model", r.stderr, r.stderr + r.stdout)
