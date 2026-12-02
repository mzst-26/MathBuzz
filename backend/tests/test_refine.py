#the background improver end to end with the fake model, idle and yield behaviour, hash checks, judge gating,
#revisions and restore, step id stability, back off, settings, the api and migration 5
import asyncio
import json
import sqlite3
import time
import unittest
from unittest import mock

from starlette.testclient import TestClient
from testing import AppTestCase
from testing import lowMemoryOff
from testing import tempFolder

from learnanything import db as dbPackage
from learnanything.ai.fake import FakeProvider
from learnanything.core.coord import activity
from learnanything.core.coord import sectionHash
from learnanything.refine import resources
from learnanything.refine.loop import Improver
from learnanything.refine.revisions import record
from learnanything.refine.settings import loadSettings
from learnanything.refine.targets import Target
from learnanything.refine.targets import applicableKinds

notes = b"""# Reinforcement learning

## Rewards and returns
An agent acts in an environment and receives a reward. The return adds up future rewards.

## Discounting
A discount factor gamma between 0 and 1 makes later rewards count less, so the return stays finite.

## Q-learning
Q-learning updates action values towards the reward plus the discounted best next value.
"""
gb = resources.gb


#hooks, hold the foreground during a call (holdOn) and change the section during the judge (mutate)
class RefineFake(FakeProvider):

    def __init__(self):
        super().__init__()
        self.holdOn = ""
        self.held = None
        self.mutate = None
        self.refineTitles = []

    async def chat(self, model, messages, opts):
        title = (opts.schema or {}).get("title", "")
        if title in ("RefineCritique", "SectionPatch", "RefineJudge"):
            self.refineTitles.append((model, title))
            #the student starts using a model mid pass
            if title == self.holdOn and self.held is None:
                self.held = activity.foreground("student")
                await self.held.__aenter__()
                await asyncio.sleep(5)
            if title == "RefineJudge" and self.mutate:
                self.mutate()
                self.mutate = None
        return await super().chat(model, messages, opts)


#the values of one key of each item
def valuesOf(items, key):
    out = []
    for item in items:
        out.append(item[key])
    return out


#true when any text of a list holds a piece of text
def anyHolds(texts, piece):
    for text in texts:
        if piece in text:
            return True
    return False


#a new module from a small notes file, returns its id
def createModule(client):
    files = [("files", ("rl.md", notes, "text/markdown"))]
    data = {"request": ("I want to learn the maths of reinforcement learning (probability and expected value) "
                        "for my coursework"),
            "prefs": json.dumps({"code_language": "python"})}
    response = client.post("/api/modules", data=data, files=files)
    assert response.status_code == 200, response.text
    return response.json()["id"]


#build a module and wait until its units are ready, returns the module id and the first unit id
def readyModule(client):
    moduleId = createModule(client)
    deadline = time.time() + 90
    while time.time() < deadline:
        module = client.get(f"/api/modules/{moduleId}").json()
        done = True
        for unit in module["units"]:
            if unit["status"] not in ("ready", "failed"):
                done = False
        if module["units"] and done and module["build"] is None:
            time.sleep(0.2)
            return moduleId, module["units"][0]["id"]
        time.sleep(0.1)
    raise AssertionError("module not ready")


#the improver of the app, stopped so the test drives it step by step
def improverOf(client):
    improver = client.app.state.ctx.refiner
    client.portal.call(improver.stop)
    improver.idleSeconds = 0.0
    improver.lightIdleSeconds = 0.0
    improver.sectionGap = 0.0
    return improver


#one step of the improver, after the app own generation is done
def tickOf(client, improver):
    deadline = time.time() + 10
    while activity.isBusy() and time.time() < deadline:
        time.sleep(0.05)
    return client.portal.call(improver.tick)


#the stored page of a unit
def pageOf(client, unitId):
    row = client.app.state.ctx.db.one("SELECT page_json FROM units WHERE id=?", (unitId,))
    return json.loads(row["page_json"])


#one section of a page
def sectionOf(page, sectionId):
    for section in page["sections"]:
        if section["id"] == sectionId:
            return section
    raise AssertionError("no such section")


#the first target of a pass kind, other targets are skipped by recording a rejection
def firstTarget(improver, kind):
    target = improver.pickTarget()
    while target and target.kind != kind:
        record(improver.db, target, target.kind, False, "test skip")
        target = improver.pickTarget()
    return target


class RefineCase(AppTestCase, unittest.TestCase):

    def setUp(self):
        lowMemoryOff(self)
        self.provider = RefineFake()
        self.startApp(self.provider)
        self.moduleId, self.unitId = readyModule(self.client)
        self.improver = improverOf(self.client)
        self.db = self.client.app.state.ctx.db

    def page(self):
        return pageOf(self.client, self.unitId)


class TestImprovement(RefineCase):

    def testDemoImprovesASectionAndKeepsEveryEarlierVersion(self):
        before = self.page()
        target = self.improver.pickTarget()
        self.assertEqual(target.unitId, self.unitId)
        self.assertIn(target.kind, ("explain", "design", "checks", "code"))
        self.assertEqual(tickOf(self.client, self.improver), "accepted", self.improver.state)
        #writer and judge are different models
        writers = set()
        judges = set()
        judgeCalls = 0
        for model, title in self.provider.refineTitles:
            if title == "RefineJudge":
                judges.add(model)
                judgeCalls += 1
            else:
                writers.add(model)
        self.assertTrue(writers and judges)
        self.assertFalse(writers & judges)
        self.assertEqual(judgeCalls, 2)
        after = self.page()
        section = sectionOf(after, target.sectionId)
        self.assertEqual(section["revision"]["rev"], 1)
        self.assertEqual(section["revision"]["by"], "refine")
        self.assertTrue(section["revision"]["summary"])
        old = sectionOf(before, target.sectionId)
        oldIds = valuesOf(old["steps"], "id")
        self.assertEqual(valuesOf(section["steps"], "id")[:len(oldIds)], oldIds)
        self.assertNotEqual(sectionHash(section), sectionHash(old))
        for a, b in zip(before["sections"], after["sections"]):
            if a["id"] != target.sectionId:
                self.assertEqual(a, b)
        url = f"/api/units/{self.unitId}/sections/{target.sectionId}/revisions"
        revs = self.client.get(url).json()
        self.assertEqual(valuesOf(revs["revisions"], "rev"), [0, 1])
        self.assertEqual(revs["current_rev"], 1)
        self.assertTrue(revs["revisions"][1]["current"])
        self.assertFalse(revs["revisions"][0]["current"])
        for revision in revs["revisions"]:
            for step in revision["section"]["steps"]:
                self.assertNotIn("key_ideas", step)
        scores = revs["revisions"][1]["scores"]
        self.assertGreater(scores["new"]["clarity"], scores["old"]["clarity"])
        items = self.client.get(f"/api/modules/{self.moduleId}/improvements").json()["items"]
        self.assertTrue(items[0]["accepted"])
        self.assertEqual(items[0]["section_id"], target.sectionId)
        unit = self.client.get(f"/api/units/{self.unitId}").json()
        self.assertEqual(sectionOf(unit["page"], target.sectionId)["revision"]["rev"], 1)
        counts = self.client.get(f"/api/units/{self.unitId}/revisions").json()
        self.assertEqual(counts["sections"][target.sectionId]["versions"], 2)
        #the same section is not picked again at once
        self.improver.sectionGap = 600.0
        following = self.improver.pickTarget()
        if following is not None:
            self.assertNotEqual((following.unitId, following.sectionId), (target.unitId, target.sectionId))

    def testRestoreGoesBackAndTheSectionIsLeftAlone(self):
        target = self.improver.pickTarget()
        original = sectionOf(self.page(), target.sectionId)
        self.assertEqual(tickOf(self.client, self.improver), "accepted")
        base = f"/api/units/{self.unitId}/sections/{target.sectionId}/revisions"
        response = self.client.post(f"{base}/0/restore")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["changed"])
        self.assertEqual(response.json()["rev"], 2)
        now = sectionOf(self.page(), target.sectionId)
        self.assertEqual(sectionHash(now), sectionHash(original))
        self.assertEqual(now["revision"]["kind"], "restore")
        revs = self.client.get(base).json()["revisions"]
        self.assertEqual(valuesOf(revs, "rev"), [0, 1, 2])
        self.assertTrue(revs[0]["current"])
        self.assertTrue(revs[2]["current"])
        #restoring the version that is already shown changes nothing
        self.assertFalse(self.client.post(f"{base}/2/restore").json()["changed"])
        #the improver leaves that section alone
        for i in range(4):
            other = self.improver.pickTarget()
            if other is None:
                break
            self.assertNotEqual((other.unitId, other.sectionId), (self.unitId, target.sectionId))
            record(self.improver.db, other, other.kind, False, "test skip")

    def testForegroundWorkAbandonsThePassWithNoPartialWrite(self):
        before = self.page()
        questions = self.db.one("SELECT COUNT(*) AS n FROM questions")["n"]
        self.provider.holdOn = "SectionPatch"
        try:
            self.assertEqual(tickOf(self.client, self.improver), "yielded")
            self.assertEqual(self.improver.state["state"], "paused")
            self.assertIn("using the model", self.improver.state["message"])
        finally:
            if self.provider.held:
                self.client.portal.call(self.provider.held.__aexit__, None, None, None)
        self.assertEqual(self.page(), before)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM section_revisions")["n"], 0)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM questions")["n"], questions)

    def testABusyAppDoesNotEvenStart(self):
        improver = self.improver

        async def busyTick():
            async with activity.foreground("student"):
                return await improver.tick()
        self.assertEqual(self.client.portal.call(busyTick), "busy")

    def testASectionChangedMeanwhileDropsTheResult(self):
        target = self.improver.pickTarget()

        def studentRegenerates():
            page = self.page()
            sectionOf(page, target.sectionId)["lead"] = "A rewritten lead from a regeneration."
            self.db.execute("UPDATE units SET page_json=? WHERE id=?", (json.dumps(page), self.unitId))
        self.provider.mutate = studentRegenerates
        self.assertEqual(tickOf(self.client, self.improver), "rejected")
        section = sectionOf(self.page(), target.sectionId)
        self.assertEqual(section["lead"], "A rewritten lead from a regeneration.")
        self.assertNotIn("revision", section)
        row = self.db.one("SELECT * FROM section_revisions")
        self.assertFalse(row["accepted"])
        self.assertIn("changed while", row["reason"])

    def testJudgeGatingRejectsTiesLossesAndAccuracyRegressions(self):
        cases = (("old", "preferred the earlier"), ("tie", "tie"), ("accuracy", "accuracy went down"))
        for mode, why in cases:
            with self.subTest(mode=mode):
                self.provider.refineJudge = mode
                before = self.page()
                questions = self.db.one("SELECT COUNT(*) AS n FROM questions")["n"]
                self.assertEqual(tickOf(self.client, self.improver), "rejected")
                self.assertEqual(self.page(), before)
                row = self.db.one("SELECT * FROM section_revisions ORDER BY created_at DESC")
                self.assertIn(why, row["reason"])
                self.assertIsNone(row["rev"])
                self.assertTrue(json.loads(row["scores_json"])["judgments"])
                #questions written for the rejected version are gone again
                self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM questions")["n"], questions)
                self.db.execute("DELETE FROM section_revisions")

    def testVerificationMustBeClean(self):
        self.provider.refineBadMath = True
        firstTarget(self.improver, "explain")
        before = self.page()
        self.assertEqual(tickOf(self.client, self.improver), "rejected")
        row = self.db.one("SELECT reason FROM section_revisions WHERE reason LIKE 'verification%'")
        self.assertIsNotNone(row)
        self.assertIn("corrected", row["reason"])
        self.assertEqual(self.page(), before)

    def testNothingWorthChangingBacksOff(self):
        self.provider.refineWorthIt = False
        target = self.improver.pickTarget()
        self.assertEqual(tickOf(self.client, self.improver), "rejected")
        hist = self.improver.history()[(target.unitId, target.sectionId)]
        self.assertTrue(hist[-1]["reason"].startswith("nothing worth"))
        self.assertGreaterEqual(self.improver.nextOk(hist, target.kind),
                                hist[-1]["created_at"] + self.improver.nothingSeconds - 1)
        #the back off doubles per further rejection of the same pass kind
        rows = [{"pass_kind": "design", "accepted": 0, "reason": "tie", "created_at": 100.0},
                {"pass_kind": "design", "accepted": 0, "reason": "tie", "created_at": 200.0}]
        self.assertEqual(self.improver.nextOk(rows[:1], "design"), 100.0 + self.improver.backoffSeconds)
        self.assertEqual(self.improver.nextOk(rows, "design"), 200.0 + 2 * self.improver.backoffSeconds)
        rows.append({"pass_kind": "design", "accepted": 1, "reason": "", "created_at": 300.0})
        self.assertEqual(self.improver.nextOk(rows, "design"), 300.0 + self.improver.settleSeconds)

    def testNewStepsGetFreshIdsAndOldIdsNeverMove(self):
        self.provider.refineNewStep = True
        target = firstTarget(self.improver, "explain")
        old = sectionOf(self.page(), target.sectionId)
        first = old["steps"][0]["id"]
        #a rating on a step id higher than any on the page must never be reused
        self.db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, created_at) VALUES "
                        "('e1', ?, ?, 's90', 'rating', 'got', 1)", (self.moduleId, self.unitId))
        self.client.post(f"/api/units/{self.unitId}/steps/{first}/rate", json={"rating": "shaky"})
        self.assertEqual(tickOf(self.client, self.improver), "accepted", self.improver.state)
        section = sectionOf(self.page(), target.sectionId)
        ids = valuesOf(section["steps"], "id")
        self.assertEqual(ids[0], first)
        self.assertEqual(ids[1], "s91")
        self.assertEqual(ids[2:], valuesOf(old["steps"][1:], "id"))
        ratings = self.client.get(f"/api/units/{self.unitId}").json()["step_ratings"]
        self.assertEqual(ratings[first], "shaky")

    def testStrugglesComeFirst(self):
        teach = []
        for section in self.page()["sections"]:
            if section["kind"] == "teach" and section.get("steps"):
                teach.append(section)
        last = teach[-1]
        self.client.post(f"/api/units/{self.unitId}/steps/{last['steps'][0]['id']}/rate", json={"rating": "lost"})
        target = self.improver.pickTarget()
        self.assertEqual((target.unitId, target.sectionId, target.kind), (self.unitId, last["id"], "explain"))
        self.assertTrue(target.struggle)
        self.assertTrue(anyHolds(target.signals, "Lost"))

    def testNotEnoughMemoryPauses(self):
        async def installed(ctx):
            return fewModels()
        with mock.patch.object(resources, "localModels", installed):
            with mock.patch.object(resources, "measureMemory", lowMemory):
                self.assertEqual(tickOf(self.client, self.improver), "memory")
        self.assertIn("not enough free memory", self.improver.state["message"])

    def testRestoreIsRefusedWhileTheUnitIsBeingWritten(self):
        target = self.improver.pickTarget()
        self.assertEqual(tickOf(self.client, self.improver), "accepted")
        self.db.execute("UPDATE units SET status='generating' WHERE id=?", (self.unitId,))
        url = f"/api/units/{self.unitId}/sections/{target.sectionId}/revisions/0/restore"
        self.assertEqual(self.client.post(url).status_code, 409)
        self.db.execute("UPDATE units SET status='ready' WHERE id=?", (self.unitId,))


#the models of the test machine, two small ones
def fewModels():
    tags = {"models": [{"name": "qwen2.5:14b", "size": int(9.0 * gb),
                        "details": {"parameter_size": "14.8B", "family": "qwen2", "quantization_level": "Q4_K_M"}}]}
    return resources.modelsFromOllama(tags, {})


#almost no free memory
def lowMemory():
    return resources.Memory(int(64 * gb), int(7 * gb), "test")


class TestSettingsAndApi(RefineCase):

    def testSettingsOffAndValidation(self):
        self.assertTrue(self.client.get("/api/refine/status").json()["enabled"])
        body = {"enabled": False, "mode": "thorough", "keep_free_gb": 10}
        response = self.client.post("/api/refine/settings", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"enabled": False, "mode": "thorough", "keep_free_gb": 10.0})
        self.assertEqual(loadSettings(self.db)["mode"], "thorough")
        self.assertEqual(tickOf(self.client, self.improver), "off")
        status = self.client.get("/api/refine/status").json()
        self.assertEqual(status["state"], "off")
        self.assertEqual(status["mode"], "thorough")
        self.assertGreater(status["memory"]["total"], 0)
        self.assertEqual(set(status["models"]), {"code", "explain", "design", "checks", "judge"})
        bad = ({"mode": "turbo"}, {"keep_free_gb": 0}, {"keep_free_gb": 1000}, {"enabled": True, "x": 1},
               {"enabled": "maybe"})
        for patch in bad:
            with self.subTest(patch=patch):
                self.assertEqual(self.client.post("/api/refine/settings", json=patch).status_code, 422)
        again = self.client.post("/api/refine/settings", json={"enabled": True})
        self.assertEqual(again.json()["mode"], "thorough")

    def testOwnershipAndInputChecks(self):
        sectionId = ""
        for section in self.page()["sections"]:
            if section["kind"] == "teach" and not sectionId:
                sectionId = section["id"]
        base = f"/api/units/{self.unitId}/sections"
        self.assertEqual(self.client.get(f"{base}/{sectionId}/revisions").json()["revisions"], [])
        self.assertEqual(self.client.get("/api/units/nope/sections/x/revisions").status_code, 404)
        self.assertEqual(self.client.get(f"{base}/nope/revisions").status_code, 404)
        self.assertEqual(self.client.get(f"{base}/bad%20id/revisions").status_code, 422)
        self.assertEqual(self.client.post(f"{base}/{sectionId}/revisions/3/restore").status_code, 404)
        self.assertEqual(self.client.post(f"{base}/{sectionId}/revisions/-1/restore").status_code, 422)
        self.assertEqual(self.client.post(f"{base}/{sectionId}/revisions/x/restore").status_code, 422)
        self.assertEqual(self.client.get("/api/modules/nope/improvements").status_code, 404)
        self.assertEqual(self.client.get(f"/api/units/{self.unitId}/revisions?viewing=bad%20id").status_code, 422)
        #a space from before modules
        moment = time.time()
        self.db.execute("INSERT INTO spaces(id,title,goal,profile_json,created_at,updated_at) "
                        "VALUES ('old1','Old','g','{}',?,?)", (moment, moment))
        self.db.execute("INSERT INTO units(id,space_id,position,title,created_at,updated_at) "
                        "VALUES ('ou1','old1',0,'U',?,?)", (moment, moment))
        self.assertEqual(self.client.get("/api/modules/old1/improvements").status_code, 409)
        self.assertEqual(self.client.get("/api/units/ou1/sections/x/revisions").status_code, 409)
        #no token, no access
        bare = TestClient(self.client.app, base_url="http://localhost")
        self.assertEqual(bare.get("/api/refine/status").status_code, 401)

    def testAllowImproveLetsTheImproverBackIn(self):
        target = self.improver.pickTarget()
        self.assertEqual(tickOf(self.client, self.improver), "accepted")
        base = f"/api/units/{self.unitId}/sections/{target.sectionId}/revisions"
        self.client.post(f"{base}/0/restore")
        self.assertTrue(self.client.get(base).json()["kept_by_student"])
        self.assertEqual(self.client.post(f"{base}/allow-improve").json(), {"ok": True})
        self.assertFalse(self.client.get(base).json()["kept_by_student"])


if __name__ == "__main__":
    unittest.main()
