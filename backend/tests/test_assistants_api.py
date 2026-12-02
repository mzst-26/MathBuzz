#tests for the assistants http api and the module accessor, run inside the real app
import json
import time
import unittest
from unittest import mock

from testing import AppTestCase
from testing import tempFolder
from testing import waitJobs

from learnanything import app as appModule
from learnanything.assistants import store
from learnanything.assistants.select import pickProfile
from learnanything.db.store import Database

areaName = "learnanything.api.assistants"


#put a module row straight into the database, with units and an optional exam goal
def addModule(db, moduleId, request, units=(), module=True, extra=None):
    profile = {"module": module, "request": request, "prefs": {}, "build": {"state": "units"}}
    if extra:
        profile.update(extra)
    stamp = time.time()
    db.execute("INSERT INTO spaces(id, title, goal, profile_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
               (moduleId, request[:40], request, json.dumps(profile), stamp, stamp))
    for i in range(len(units)):
        db.execute("INSERT INTO units(id, space_id, position, title, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                   (f"{moduleId}-u{i}", moduleId, i, units[i], stamp, stamp))


#a stand in router for the blueprint time model call
class FakeRouter:

    def __init__(self, answer):
        self.answer = answer

    async def askJson(self, task, schema, messages, **options):
        return {"profile": self.answer}


class TestAssistantsApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        areas = appModule.apiAreas
        if areaName not in areas:
            areas = areas + (areaName,)
        self.enterContext(mock.patch.object(appModule, "apiAreas", areas))
        self.startApp()
        self.db = self.client.app.state.ctx.db

    #the list holds every assistant with its card fields
    def testList(self):
        response = self.client.get("/api/assistants")
        self.assertEqual(response.status_code, 200)
        cards = response.json()["assistants"]
        ids = []
        for card in cards:
            ids.append(card["id"])
        expectedIds = ["maths", "algebra", "calculus", "linear-algebra", "statistics", "trigonometry", "geometry"]
        self.assertEqual(ids, expectedIds)
        self.assertTrue(cards[0]["automatic"])
        for card in cards[1:]:
            self.assertEqual(card["model"], "mathbuzz-tiny-" + card["id"])
            self.assertFalse(card["trained"])
            self.assertIn("tutor", card["modelRoles"])
            self.assertIn("visuals", card)
        maths = cards[ids.index("maths")]
        for key in ("title", "summary", "differences", "workflow", "tools", "checks", "quick_actions"):
            self.assertIn(key, maths)
        self.assertEqual(maths["title"], "Automatic (maths router)")

    #a module gets its automatic pick with the why and the combined chips
    def testGetAuto(self):
        addModule(self.db, "m1", "COMP3003 machine learning coursework in MATLAB",
                  ["Bayes classifiers", "K-means clustering", "Gaussian mixture models", "MATLAB lab"])
        response = self.client.get("/api/modules/m1/assistant")
        self.assertEqual(response.status_code, 200)
        view = response.json()
        self.assertEqual(view["primary"], "maths")
        self.assertEqual(view["secondary"], "programming")
        self.assertEqual(view["source"], "auto")
        self.assertEqual(view["label"], "Maths tutor + Programming")
        self.assertGreaterEqual(len(view["quick_actions"]), 4)
        self.assertIn("machine learning", view["why"])
        self.assertEqual(view["card"]["id"], "maths")
        self.assertEqual(view["secondary_card"]["id"], "programming")

    #an exam goal due soon adds the exam coach
    def testExamGoal(self):
        addModule(self.db, "m2", "calculus derivatives")
        self.db.execute("INSERT INTO goals(id, space_id, title, kind, due_at, created_at) VALUES (?,?,?,?,?,?)",
                        ("g1", "m2", "Exam", "exam", time.time() + 86400 * 7, time.time()))
        view = self.client.get("/api/modules/m2/assistant").json()
        self.assertEqual(view["overlay"], "exam")
        self.assertEqual(view["overlay_card"]["id"], "exam")
        self.assertIn("exam goal", view["exam_why"])

    #the student override is stored, wins, and auto goes back
    def testOverride(self):
        addModule(self.db, "m3", "calculus derivatives", extra={"prefs": {"level": "beginner"}})
        response = self.client.post("/api/modules/m3/assistant", json={"profile": "algebra", "exam": True})
        self.assertEqual(response.status_code, 200)
        view = response.json()
        self.assertEqual(view["primary"], "algebra")
        self.assertEqual(view["overlay"], "exam")
        self.assertEqual(view["source"], "student")
        self.assertEqual(view["method"], "student")
        again = self.client.get("/api/modules/m3/assistant").json()
        self.assertEqual(again["primary"], "algebra")
        row = self.db.one("SELECT profile_json FROM spaces WHERE id = ?", ("m3",))
        profile = json.loads(row["profile_json"])
        self.assertEqual(profile["prefs"], {"level": "beginner"})
        self.assertEqual(profile["module"], True)
        self.assertEqual(profile["assistant"]["override"]["profile"], "algebra")
        back = self.client.post("/api/modules/m3/assistant", json={"profile": "auto", "exam": None}).json()
        self.assertEqual(back["primary"], "calculus")
        self.assertIsNone(back["overlay"])
        self.assertEqual(back["source"], "auto")

    #bad choices and bad ids are refused
    def testErrors(self):
        addModule(self.db, "m4", "calculus")
        self.assertEqual(self.client.post("/api/modules/m4/assistant", json={"profile": "physics"}).status_code, 422)
        addModule(self.db, "old", "old space", module=False)
        self.assertEqual(self.client.get("/api/modules/nothere/assistant").status_code, 404)
        self.assertEqual(self.client.get("/api/modules/old/assistant").status_code, 409)
        self.assertEqual(self.client.get("/api/modules/bad%20id/assistant").status_code, 422)
        bad = self.client.post("/api/modules/m4/assistant", json={"profile": "astrology"})
        self.assertEqual(bad.status_code, 422)
        self.assertIn("Unknown assistant", bad.json()["detail"])
        overlay = self.client.post("/api/modules/m4/assistant", json={"profile": "exam"})
        self.assertEqual(overlay.status_code, 422)
        empty = self.client.post("/api/modules/m4/assistant", json={})
        self.assertEqual(empty.status_code, 422)
        extra = self.client.post("/api/modules/m4/assistant", json={"profile": "maths", "colour": "red"})
        self.assertEqual(extra.status_code, 422)
        second = self.client.post("/api/modules/m4/assistant", json={"secondary": "exam"})
        self.assertEqual(second.status_code, 422)

    #a module made through the real create route gets a pick from its request
    def testRealModule(self):
        #MathBuzz builds maths modules only: a chemistry request is refused, a maths one gets a maths specialist
        refused = self.client.post("/api/modules", data={"request": "A-level chemistry organic mechanisms"})
        self.assertEqual(refused.status_code, 422)
        response = self.client.post("/api/modules", data={"request": "A-level calculus differentiation exam"})
        self.assertEqual(response.status_code, 200)
        moduleId = response.json()["id"]
        waitJobs(self.client, moduleId)
        view = self.client.get(f"/api/modules/{moduleId}/assistant").json()
        self.assertEqual(view["primary"], "calculus")


class TestStore(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.db = Database(str(tempFolder(self) / "test.db"))

    #the blueprint hook settles an ambiguous pick with the model and stores it
    async def testSettleAtBlueprint(self):
        addModule(self.db, "m5", "I want to understand functions")
        before = store.choiceForModule(self.db, "m5")
        self.assertEqual(before["method"], "ambiguous")
        after = await store.settleAtBlueprint(FakeRouter("maths"), self.db, "m5")
        self.assertEqual(after["primary"], "maths")
        self.assertEqual(after["method"], "model")
        stored = store.readAssistant(self.db, "m5")
        self.assertEqual(stored["auto"]["primary"], "maths")

    #writing the override keeps every other key of profile_json
    def testWriteKeepsOtherKeys(self):
        addModule(self.db, "m6", "calculus", extra={"subtitle": "keep me"})
        store.writeOverride(self.db, "m6", {"secondary": "programming"})
        store.writeOverride(self.db, "m6", {"exam": False})
        row = self.db.one("SELECT profile_json FROM spaces WHERE id = ?", ("m6",))
        profile = json.loads(row["profile_json"])
        self.assertEqual(profile["subtitle"], "keep me")
        self.assertEqual(profile["assistant"]["override"], {"secondary": "programming", "exam": False})
        self.assertIsNone(store.writeOverride(self.db, "missing", {"exam": True}))
        self.assertIsNone(store.choiceForModule(self.db, "missing"))

    #the stored blueprint subject field is read when the blueprint stores one
    def testSubjectField(self):
        addModule(self.db, "m7", "my course", extra={"subject": "Organic chemistry"})
        self.assertEqual(store.choiceForModule(self.db, "m7")["primary"], "chemistry")
        self.assertEqual(pickProfile("my course", "", [], [])["primary"], "general")


if __name__ == "__main__":
    unittest.main()
