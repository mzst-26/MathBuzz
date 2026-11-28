#audit 4 regressions, H a check answered during a pass and student activity, the minor findings I9 and M2 to M9
import re
import time
import types
import unittest
from unittest import mock

from test_audit4_guard import checkAndAnswer
from test_audit4_guard import keepAll
from test_audit4_refine import AuditRefineCase
from test_refine import firstTarget
from testing import AppTestCase
from testing import tempFolder

from learnanything.ai.fake import refine as fakeRefine
from learnanything.core.coord import activity
from learnanything.modules.service import ModuleService
from learnanything.refine import resources
from learnanything.refine.revisions import record
from learnanything.refine.targets import studentKept
from learnanything.voices import hub
from learnanything.voices import install
from learnanything.voices import store

#a check that replaces the one the student answers during the judge
newCheck = {"type": "check", "check_type": "mcq", "prompt": "Which statement about this step is right?",
            "options": ["It turns what you know into a number", "It only works for the example",
                        "It gives the same answer for every input"],
            "correct": 0, "option_feedback": ["Right.", "Tempting, but the rule is general.",
                                              "Tempting, but the output depends on the inputs."],
            "why_right": "The rule maps inputs to a number.", "hint": "Reread it.", "bloom": "understand",
            "difficulty": "easy"}


#a patch writer that replaces one check of a step in the checks pass
class ReplaceCheck:

    def __init__(self, k, st, j):
        self.k = k
        self.st = st
        self.j = j
        self.real = fakeRefine.patch

    def __call__(self, user, provider=None):
        out = self.real(user, provider)
        if re.search(r"^Pass: checks", user, re.M):
            blocks = keepAll(self.st)
            blocks[self.j - 1] = dict(newCheck)
            out["steps"] = [{"step": self.k, "title": self.st["title"], "level": self.st.get("level", "building"),
                             "blocks": blocks}]
        return out


#counts the calls of a function
class Counted:

    def __init__(self, fn):
        self.fn = fn
        self.calls = 0

    def __call__(self, *args):
        self.calls += 1
        return self.fn(*args)


class TestStudentDuringAPass(AuditRefineCase):

    def testACheckAnsweredDuringAPassIsNeverReplaced(self):
        target = firstTarget(self.improver, "checks")
        k, st, answer = checkAndAnswer(self, target.sectionId)
        j = 0
        for n in range(len(st["blocks"])):
            if st["blocks"][n]["type"] == "check" and not j:
                j = n + 1
        qid = st["blocks"][j - 1]["question"]["id"]
        self.enterContext(mock.patch.object(fakeRefine, "patch", ReplaceCheck(k, st, j)))
        questions = self.db.one("SELECT COUNT(*) AS n FROM questions")["n"]
        db = self.db
        moduleId = self.moduleId

        #the student answers that check while the judge is comparing
        def studentAnswers():
            q = db.one("SELECT concept_id FROM questions WHERE id=?", (qid,))
            db.execute("INSERT INTO attempts(id, space_id, question_id, concept_id, response, score, created_at) "
                       "VALUES ('att1', ?, ?, ?, '0', 1.0, ?)", (moduleId, qid, q["concept_id"], time.time()))

        self.provider.mutate = studentAnswers
        self.assertEqual(self.tick(), "rejected")
        self.assertIn("answered a check", self.lastReason())
        ids = set()
        for s in self.section(target.sectionId)["steps"]:
            for b in s["blocks"]:
                if b["type"] == "check":
                    ids.add(b["question"]["id"])
        self.assertIn(qid, ids)
        self.assertIn(qid, self.client.get(f"/api/units/{self.unitId}").json()["answers"])
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM questions")["n"], questions, "the new row is gone")

    def testStudentActivityAndTheViewedSectionHoldTheImprover(self):
        self.improver.idleSeconds = 5.0
        activity.lastEnd -= 60
        self.assertTrue(activity.idleFor(5))
        step = self.page()["sections"][0]["steps"][0]["id"]
        self.client.post(f"/api/units/{self.unitId}/steps/{step}/rate", json={"rating": "got"})
        self.assertFalse(activity.idleFor(5), "an instant action resets the idle time")
        self.assertEqual(self.client.portal.call(self.improver.tick), "busy")
        self.improver.idleSeconds = 0.0
        target = self.improver.pickTarget()
        #the poll of the unit page
        self.client.get(f"/api/units/{self.unitId}/revisions", params={"viewing": target.sectionId})
        again = self.improver.pickTarget()
        if again is not None:
            self.assertNotEqual((again.unitId, again.sectionId), (self.unitId, target.sectionId))


class TestMinorFindings(AuditRefineCase):

    def testVerifyNotesComeFromSectionWrittenEvents(self):
        sid = None
        for s in self.page()["sections"]:
            if s["kind"] == "teach" and sid is None:
                sid = s["id"]
        note = "worked example without a calculation shown as a paragraph: 'Some text here that'"
        self.db.logEvent(self.moduleId, "section_written", {"unit": self.unitId, "section": sid, "ok": True,
                                                            "verify": [note]})
        notes = self.improver.verifyNotes(self.moduleId, self.unitId, self.page())
        self.assertEqual(notes, {sid: ["a worked example without a calculation"]})

    def testTheStatusMeasuresMemoryRarelyAndNotWhileOff(self):
        counter = Counted(resources.measureMemory)
        self.enterContext(mock.patch.object(resources, "measureMemory", counter))
        refiner = self.client.app.state.ctx.refiner
        refiner.statusCache = (0.0, None)
        refiner.planCache = (0.0, None)
        for i in range(3):
            self.assertEqual(self.client.get("/api/refine/status").status_code, 200)
        self.assertEqual(counter.calls, 1)
        self.client.post("/api/refine/settings", json={"enabled": False})
        refiner.statusCache = (0.0, None)
        state = self.client.get("/api/refine/status").json()
        self.assertEqual(counter.calls, 1)
        self.assertEqual(state["state"], "off")

    def testRowsFromAPassThatFailsPartWayAreDeleted(self):
        target = firstTarget(self.improver, "checks")
        questions = self.db.one("SELECT COUNT(*) AS n FROM questions")["n"]
        cls = type(self.improver)
        real = cls.applyPatch

        #writes the question row of the new check, then fails
        async def broken(improver, *args, **kw):
            await real(improver, *args, **kw)
            raise RuntimeError("a bug after the rows were written")

        self.enterContext(mock.patch.object(cls, "applyPatch", broken))
        with self.assertRaises(RuntimeError):
            self.client.portal.call(self.improver.improve, target, "fake-tutor:8b", "fake-fast:3b")
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM questions")["n"], questions)

    def testOddMemoryReadingsNeverBreakTheStatus(self):
        self.assertEqual(resources.parseInt("68719476736\n"), 68719476736)
        self.assertEqual(resources.parseInt("hw.memsize: 17179869184"), 17179869184)
        self.assertEqual(resources.parseInt("sysctl: unknown oid"), 0)
        self.assertEqual(resources.parseInt(""), 0)
        self.enterContext(mock.patch.object(resources, "sys", types.SimpleNamespace(platform="darwin")))
        self.enterContext(mock.patch.object(resources, "runCommand", garbageSysctl))
        self.assertGreaterEqual(resources.measureMemory().total, 0)
        self.enterContext(mock.patch.object(resources, "localModels", brokenModels))
        refiner = self.client.app.state.ctx.refiner
        refiner.statusCache = (0.0, None)
        refiner.planCache = (0.0, None)
        r = self.client.get("/api/refine/status")
        self.assertEqual(r.status_code, 200)
        self.assertIn("memory", r.json())

    def testOnlyModelsTheImproverLoadedAreUnloaded(self):
        calls = []

        async def unload(ctx, name):
            calls.append(name)
            return True

        self.enterContext(mock.patch.object(resources, "unload", unload))
        self.improver.preloaded = {"qwen2.5:32b"}
        self.client.portal.call(self.improver.unloadModels, {"qwen2.5:32b", "qwen2.5:14b", None})
        self.assertEqual(calls, ["qwen2.5:14b"])

    def testARestoredSectionStaysAsTheStudentChose(self):
        target = self.improver.pickTarget()
        sid = target.sectionId
        self.assertEqual(self.tick(), "accepted")
        url = f"/api/units/{self.unitId}/sections/{sid}/revisions"
        r = self.client.post(f"{url}/0/restore")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["changed"])
        n = self.db.one("SELECT COUNT(*) AS n FROM section_revisions")["n"]
        #restoring what is already shown adds nothing
        self.assertIs(self.client.post(f"{url}/0/restore").json()["changed"], False)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM section_revisions")["n"], n)
        #a week later it is still left alone
        self.db.execute("UPDATE section_revisions SET created_at = created_at - 8 * 86400 WHERE unit_id=?",
                        (self.unitId,))
        self.improver.settleSeconds = 0.0
        self.improver.backoffSeconds = 0.0
        self.improver.nothingSeconds = 0.0
        picked = []
        for i in range(12):
            t = self.improver.pickTarget()
            if t is None:
                break
            picked.append((t.unitId, t.sectionId))
            record(self.db, t, t.kind, False, "test skip")
            self.db.execute("UPDATE section_revisions SET created_at = created_at - 86400 WHERE reason='test skip'")
        self.assertNotIn((self.unitId, sid), picked)
        self.assertIs(self.client.get(url).json()["kept_by_student"], True)
        chain = self.section(sid).get("chain", "")
        self.assertTrue(studentKept(self.improver.history()[(self.unitId, sid)], chain))
        #until the student asks for improvements again
        self.assertEqual(self.client.post(f"{url}/allow-improve").status_code, 200)
        self.assertFalse(studentKept(self.improver.history()[(self.unitId, sid)], chain))
        self.assertIs(self.client.get(url).json()["kept_by_student"], False)

    def testCheckMyExplanationJudgesTheVersionOnScreen(self):
        target = firstTarget(self.improver, "explain")
        old = self.section(target.sectionId)
        self.assertEqual(self.tick(), "accepted")
        service = ModuleService(self.client.app.state.ctx)
        current = self.section(target.sectionId)
        sid = old["steps"][0]["id"]
        #the version without revision metadata is rev 0 here
        held = service.heldStep(self.unitId, current, sid, -1)
        self.assertIsNotNone(held)
        self.assertEqual(held["blocks"], old["steps"][0]["blocks"])
        self.assertIsNone(service.heldStep(self.unitId, current, sid, current["revision"]["rev"]))
        r = self.client.post(f"/api/units/{self.unitId}/steps/{sid}/explain",
                             json={"text": "It turns the counts into a probability by dividing by the total.",
                                   "rev": -1})
        self.assertEqual(r.status_code, 200, r.text)


#sysctl answering nonsense
def garbageSysctl(args):
    if "sysctl" in args[0]:
        return "garbage"
    return ""


#a runtime that answers nonsense about its models
async def brokenModels(ctx):
    raise RuntimeError("runtime answered nonsense")


#records pip commands and the requirement file each one got
class PipSpy:

    def __init__(self):
        self.calls = []

    def __call__(self, cmd):
        with open(cmd[cmd.index("-r") + 1]) as f:
            self.calls.append((cmd, f.read()))
        return 0


class TestInstallerAndOrigin(AppTestCase, unittest.TestCase):

    def testInstallerPinsHashesAndRechecksSmallFiles(self):
        spy = PipSpy()
        self.enterContext(mock.patch.object(install, "run", spy))
        versions = iter([None, "0.7.1"])
        self.enterContext(mock.patch.object(install, "packageVersion", VersionsOf(versions)))
        self.enterContext(mock.patch.object(install.shutil, "which", noCommand))
        install.ensurePackage("ptts", "0.7.1")
        cmd, req = spy.calls[0]
        self.assertIn("--require-hashes", cmd)
        self.assertIn("--no-deps", cmd)
        self.assertNotIn("--extra-index-url", cmd)
        self.assertTrue(req.startswith("ptts==0.7.1 "))
        self.assertEqual(req.count("--hash=sha256:"), 8)
        #the macOS arm64 wheel
        self.assertIn("97bebb4eb58835bec018861dc83d935832e8edba0ca2d2dd12d6f7dfa2442067", req)
        #a reused small file is checked against the blob hash of the new revision
        dest = tempFolder(self) / "eng"
        dest.mkdir()
        (dest / "config.json").write_bytes(b'{"x": 1}')
        sha = store.sha256File(dest / "config.json")
        old = {"files": {"config.json": {"sha256": sha, "size": 8, "repo": "r", "path": "config.json", "rev": "a"}}}
        same = hub.gitBlobSha1(dest / "config.json", 8)
        want = hub.Want(hub.Remote("r", "b", "config.json", 8, None, same), "config.json", (1, 100))
        self.assertEqual(hub.haveFile(dest, want, old), sha)
        other = hub.Want(hub.Remote("r", "b", "config.json", 8, None, "0" * 40), "config.json", (1, 100))
        self.assertIsNone(hub.haveFile(dest, other, old))

    def testAnOriginWithoutThePortOfTheAppIsRefused(self):
        self.startApp()
        c = self.client
        self.assertEqual(c.post("/api/spaces", json={"title": "x"}, headers={"origin": "http://localhost"})
                         .status_code, 403)
        self.assertEqual(c.post("/api/spaces", json={"title": "x"}, headers={"origin": "http://127.0.0.1:1"})
                         .status_code, 403)
        ok = c.post("/api/spaces", json={"title": "x"}, headers={"origin": f"http://localhost:{self.settings.port}"})
        self.assertNotEqual(ok.status_code, 403)


#the next version from a list, for a faked package lookup
class VersionsOf:

    def __init__(self, versions):
        self.versions = versions

    def __call__(self, name):
        return next(self.versions)


#no command is installed
def noCommand(name):
    return None


if __name__ == "__main__":
    unittest.main()
