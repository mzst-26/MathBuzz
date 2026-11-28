#building, failing and rewriting units and sections through the api with the fake model
import time
import unittest
from unittest import mock

from moduletesting import Bound
from moduletesting import allSteps
from moduletesting import anyHas
from moduletesting import blocksOfType
from moduletesting import createModule
from moduletesting import readyOrder
from moduletesting import sectionById
from moduletesting import waitReady
from moduletesting import waitUntil
from testing import AppTestCase

from learnanything.ai.fake.module import sectionText
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.core.schema import validate
from learnanything.modules.page import PageBuilder
from learnanything.modules.sections import UnitGenerator


#the step ids of a page
def stepIds(page):
    ids = []
    for st in allSteps(page):
        ids.append(st["id"])
    return ids


#a section draft that is invalid for the weighting section
def failWeighting(request):
    if "Section id: weighting" in request["user"]:
        return {"steps": []}
    return sectionText(request["user"])


#a section draft that is invalid for the in-steps section
def failInSteps(request):
    if "Section id: in-steps" in request["user"]:
        return {"steps": []}
    return sectionText(request["user"])


class TestBuildOrder(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #five units listed, else None
    def fiveUnits(self, mid):
        m = self.client.get(f"/api/modules/{mid}").json()
        if len(m["units"]) == 5:
            return m
        return None

    def testRequestedUnitJumpsTheQueueAndSectionsStream(self):
        self.provider.delay = 0.04
        mid = createModule(self.client, files=[])
        m = waitUntil(Bound(self.fiveUnits, mid))
        last = m["units"][4]["id"]
        seenPartial = False
        seenOutlined = False
        deadline = time.time() + 30
        while time.time() < deadline:
            #opening it bumps it to the front of the queue
            u = self.client.get(f"/api/units/{last}").json()
            if u["status"] == "outlined" and u["page"]:
                seenOutlined = True
                states = set()
                for s in u["page"]["sections"]:
                    states.add(s["status"])
                if "ready" in states and states & {"planned", "writing"}:
                    seenPartial = True
            if u["status"] == "ready":
                break
            time.sleep(0.03)
        self.assertTrue(seenOutlined, "a unit is outlined (its sections planned) before it is ready")
        self.assertTrue(seenPartial, "ready sections are served while the rest of the unit is still being written")
        waitReady(self.client, mid)
        order = readyOrder(self.client, mid)
        self.assertLess(order.index(5), order.index(3), order)

    def testSectionRegenerationNeedsAReadyUnit(self):
        self.provider.delay = 0.05
        mid = createModule(self.client, files=[])
        m = waitUntil(Bound(self.fiveUnits, mid))
        r = self.client.post(f"/api/units/{m['units'][4]['id']}/regenerate", json={"section_id": "weighting"})
        self.assertEqual(r.status_code, 409)
        self.provider.delay = 0
        waitReady(self.client, mid)


class TestRegeneration(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #the section once its status is no longer open
    def settled(self, uid, sectionId):
        page = self.client.get(f"/api/units/{uid}").json()["page"]
        sec = sectionById(page, sectionId)
        if sec["status"] in ("planned", "writing", "generating"):
            return None
        return sec

    def testFailedSectionAndRegeneration(self):
        self.provider.responders["SectionDraft"] = failWeighting
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        uid = m["units"][0]["id"]
        page = self.client.get(f"/api/units/{uid}").json()["page"]
        sec = sectionById(page, "weighting")
        self.assertEqual(sec["status"], "failed")
        self.assertEqual(sec["steps"], [])
        for s in page["sections"]:
            if s["id"] != "weighting":
                self.assertEqual(s["status"], "ready")
        before = set(stepIds(page))
        del self.provider.responders["SectionDraft"]
        r = self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "simpler", "section_id": "nope"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(self.client.post("/api/units/nope/regenerate", json={}).status_code, 404)
        r = self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "make it simpler",
                                                                   "section_id": "weighting"})
        self.assertTrue(r.json()["ok"])
        sec = waitUntil(Bound(self.readyWeighting, uid), 30, 0.1)
        self.assertTrue(sec["steps"])
        self.assertFalse(set(stepIds({"sections": [sec]})) & before, "new step ids never collide")
        #whole unit regeneration goes back through the queue
        self.assertTrue(self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "more examples"})
                        .json()["ok"])
        self.assertEqual(waitReady(self.client, mid)["units"][0]["status"], "ready")

    #the weighting section once it is ready
    def readyWeighting(self, uid):
        sec = sectionById(self.client.get(f"/api/units/{uid}").json()["page"], "weighting")
        if sec["status"] == "ready":
            return sec
        return None

    def testFullRegenerationNeverReusesStepIds(self):
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        uid = m["units"][0]["id"]
        oldSteps = stepIds(self.client.get(f"/api/units/{uid}").json()["page"])
        self.client.post(f"/api/units/{uid}/steps/{oldSteps[0]}/rate", json={"rating": "lost"})
        self.client.post(f"/api/units/{uid}/steps/{oldSteps[1]}/explain",
                         json={"text": "bananas are yellow and grow on trees"})
        self.assertTrue(self.client.post(f"/api/units/{uid}/regenerate", json={"instructions": "use lists"})
                        .json()["ok"])
        waitReady(self.client, mid)
        new = self.client.get(f"/api/units/{uid}").json()
        newNumbers = []
        for x in stepIds(new["page"]):
            newNumbers.append(int(x[1:]))
        oldNumbers = []
        for x in oldSteps:
            oldNumbers.append(int(x[1:]))
        self.assertGreater(min(newNumbers), max(oldNumbers))
        self.assertEqual(new["step_ratings"], {})
        learning = self.client.get(f"/api/modules/{mid}/learning").json()
        for s in learning["struggles"]:
            self.assertNotIn(s["kind"], ("lost", "explanation_not_yet"))
        self.assertEqual(learning["explanations"][0]["step"], "A step from an earlier version of this unit")

    def testUnexpectedErrorsFailOneSectionNotTheUnit(self):
        real = PageBuilder.section

        def boom(builder, s, d, *rest):
            if s["id"] == "in-steps":
                raise RuntimeError("converter bug")
            return real(builder, s, d, *rest)

        patch = mock.patch.object(PageBuilder, "section", boom)
        patch.start()
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        for u in m["units"]:
            self.assertEqual(u["status"], "ready")
        uid = m["units"][0]["id"]
        states = {}
        for s in self.client.get(f"/api/units/{uid}").json()["page"]["sections"]:
            states[s["id"]] = s["status"]
        self.assertEqual(states["in-steps"], "failed")
        self.assertEqual(states["big-idea"], "ready")
        self.assertEqual(states["quiz"], "ready")
        #regenerating that section hits the same bug and ends failed, never stuck planned or writing
        self.client.post(f"/api/units/{uid}/regenerate", json={"section_id": "in-steps"})
        sec = waitUntil(Bound(self.inStepsSettled, uid), 20, 0.05)
        self.assertEqual(sec["status"], "failed")
        self.assertIn("converter bug", self.client.get(f"/api/units/{uid}").json()["error"] or "")
        patch.stop()
        self.client.post(f"/api/units/{uid}/regenerate", json={"section_id": "big-idea"})
        waitUntil(Bound(self.bigIdeaReady, uid), 20, 0.05)

    def inStepsSettled(self, uid):
        return self.settled(uid, "in-steps")

    def bigIdeaReady(self, uid):
        sec = sectionById(self.client.get(f"/api/units/{uid}").json()["page"], "big-idea")
        return sec["status"] == "ready"


class TestPageBuilder(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testDuplicateCodeVisualIsDropped(self):
        mid = createModule(self.client, files=[])
        m = waitReady(self.client, mid)
        ctx = self.client.app.state.ctx
        unit = ctx.db.one("SELECT * FROM units WHERE id=?", (m["units"][0]["id"],))
        code = "x = 1\ny = x + 1"
        visual = {"kind": "code", "title": "dup", "lang": "python", "code": code}
        draft = {"steps": [{"title": "Step 1: code", "level": "building", "key_ideas": ["a", "b"],
                            "blocks": [{"type": "code", "lang": "python", "code": code},
                                       {"type": "visual", "visual": visual}]}]}
        d, errors = validate(sectionDraftSchema, draft)
        self.assertEqual(errors, [])
        log = []
        sec = PageBuilder(ctx, unit, [], log, stepStart=900).section(
            {"id": "x", "nav": "x", "kind": "code", "heading": "h", "concepts": []}, d)
        types = []
        for b in sec["steps"][0]["blocks"]:
            types.append(b["type"])
        self.assertEqual(types, ["code"])
        self.assertEqual(sec["steps"][0]["id"], "s900")
        self.assertTrue(anyHas(log, "repeated"))

    def testReloadShowsEarlierAnswersAndExerciseResults(self):
        c = self.client
        mid = createModule(c, files=[])
        uid = waitReady(c, mid)["units"][0]["id"]
        u = c.get(f"/api/units/{uid}").json()
        self.assertEqual(u["answers"], {})
        self.assertEqual(u["exercise_attempts"], {})
        page = u["page"]
        mcq = None
        for b in blocksOfType(page, "check"):
            if mcq is None and b["question"]["type"] == "mcq":
                mcq = b["question"]
        quizQuestion = page["sections"][-1]["questions"][0]
        ex = blocksOfType(page, "exercise")[0]["exercise"]
        first = c.post(f"/api/questions/{mcq['id']}/answer", json={"response": "0", "confidence": 1}).json()
        c.post(f"/api/questions/{quizQuestion['id']}/answer", json={"response": "0"})
        self.assertEqual(c.post(f"/api/questions/{mcq['id']}/answer", json={"response": "0"}).status_code, 409)
        self.assertIn(first["correct_answer"], mcq["options"], "correct_answer is the option text")
        c.post(f"/api/exercises/{ex['id']}/check", json={"code": ex["starter"]})
        again = c.get(f"/api/units/{uid}").json()
        stored = again["answers"][mcq["id"]]
        self.assertEqual(stored["level"], first["level"])
        self.assertEqual(stored["correct_answer"], first["correct_answer"])
        self.assertEqual(stored["attempt_id"], first["attempt_id"])
        self.assertIn("score", stored)
        self.assertNotIn("learning", stored)
        self.assertIn(quizQuestion["id"], again["answers"])
        xr = again["exercise_attempts"][ex["id"]]
        self.assertEqual(xr["attempt"], 1)
        self.assertTrue(xr["ran"])
        self.assertFalse(xr["passed"])
        self.assertEqual(len(xr["tests"]), 3)


if __name__ == "__main__":
    unittest.main()
