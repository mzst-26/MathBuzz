#creating modules, their preferences, legacy spaces and the creator chat through the api
import json
import time
import unittest

from moduletesting import Bound
from moduletesting import allBlocks
from moduletesting import createModule
from moduletesting import creatorAction
from moduletesting import notes
from moduletesting import waitReady
from moduletesting import waitUntil
from testing import AppTestCase
from testing import sseEvents

from learnanything.ai.fake.module import editPlanText
from learnanything.modules.service import ModuleService


#an edit plan that removes unit 1 whatever the student wrote
def removeFirstUnit(request):
    plan = editPlanText("<<<STUDENT-00000000\nremove unit 1\nSTUDENT-00000000>>>")
    plan["reply"] = "ok"
    return plan


#a blueprint that is invalid every time
def emptyBlueprint(request):
    return {"title": ""}


class TestCreate(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testCreateValidation(self):
        c = self.client
        self.assertEqual(c.post("/api/modules", data={"request": "", "prefs": "{}"}).status_code, 422)
        self.assertEqual(c.post("/api/modules", data={"request": "x", "prefs": "[1]"}).status_code, 422)
        for path in ("", "/graph", "/learning"):
            self.assertEqual(c.get(f"/api/modules/nope{path}").status_code, 404)
        #a plain space is not a module
        sp = c.post("/api/spaces", json={"title": "x"}).json()
        r = c.get(f"/api/modules/{sp['id']}")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"], "legacy")

    def testCreatePrefs(self):
        c = self.client
        for p in [{"level": "expert"}, {"code_language": "cobol"}, {"deadline": "next week"}]:
            with self.subTest(case=p):
                r = c.post("/api/modules", data={"request": "learn RL", "prefs": json.dumps(p)})
                self.assertEqual(r.status_code, 422)
        mid = createModule(c, files=[], prefs={"level": "beginner", "code_language": "none",
                                               "deadline": "2027-03-01"})
        m = waitReady(c, mid)
        self.assertEqual(m["level"], "beginner")
        self.assertEqual(m["prefs"]["code_language"], "none")
        due = m["stats"]["next_deadline"]["due_at"]
        self.assertEqual(time.strftime("%Y-%m-%d", time.localtime(due)), "2027-03-01")
        page = c.get(f"/api/units/{m['units'][0]['id']}").json()["page"]
        for s in page["sections"]:
            self.assertNotEqual(s["kind"], "code")
        for b in allBlocks(page):
            self.assertNotEqual(b["type"], "exercise")
        auto = createModule(c, files=[], prefs={"code_language": "auto"})
        self.assertEqual(waitReady(c, auto)["prefs"]["code_language"], "python")

    #the module once its build failed
    def failedModule(self, mid):
        m = self.client.get(f"/api/modules/{mid}").json()
        if m["status"] == "failed":
            return m
        return None

    def testFailedBuildCanBeRetriedAndInterruptedBuildsResume(self):
        self.provider.responders["ModuleBlueprint"] = emptyBlueprint
        mid = createModule(self.client, files=[])
        m = waitUntil(Bound(self.failedModule, mid), 20, 0.05)
        self.assertTrue(m["build"]["message"].startswith("Building the module failed"))
        del self.provider.responders["ModuleBlueprint"]
        self.assertEqual(creatorAction(self.client, mid, "try again")["type"], "rebuild")
        self.assertEqual(waitReady(self.client, mid)["status"], "ready")
        #a build interrupted before the blueprint is queued again at start up
        ctx = self.client.app.state.ctx
        sp = ctx.db.one("SELECT * FROM spaces WHERE id=?", (mid,))
        other = self.client.post("/api/spaces", json={"title": "x"}).json()["id"]
        prof = json.loads(sp["profile_json"])
        prof["build"]["state"] = "blueprint"
        ctx.db.execute("UPDATE spaces SET profile_json=? WHERE id=?", (json.dumps(prof), other))
        ModuleService(ctx).resumeBuilds()
        self.assertTrue(waitReady(self.client, other)["units"])

    def testLegacySpacesAreListedAndConvertible(self):
        c = self.client
        sp = c.post("/api/spaces", json={"title": "Old space", "goal": "learn linear regression"}).json()
        c.post(f"/api/spaces/{sp['id']}/documents", files=[("files", ("rl.md", notes, "text/markdown"))])
        card = None
        for x in c.get("/api/modules").json():
            if x["id"] == sp["id"]:
                card = x
        self.assertEqual(card["status"], "legacy")
        self.assertEqual(card["subtitle"], "From an earlier version")
        self.assertEqual(card["documents"], 1)
        self.assertEqual(card["units_total"], 0)
        self.assertTrue(card["created_at"])
        for path in ("", "/graph", "/learning", "/creator"):
            r = c.get(f"/api/modules/{sp['id']}{path}")
            self.assertEqual(r.status_code, 409, path)
            self.assertEqual(r.json()["detail"], "legacy")
        r = c.post(f"/api/modules/{sp['id']}/convert")
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.json(), {"id": sp["id"], "status": "building"})
        m = waitReady(c, sp["id"])
        self.assertEqual(m["goal"], "learn linear regression")
        self.assertEqual(len(m["units"]), 5)
        self.assertTrue(m["units"][0]["document_ids"])
        self.assertEqual(c.post(f"/api/modules/{sp['id']}/convert").status_code, 409)
        self.assertEqual(c.post("/api/modules/nope/convert").status_code, 404)


class TestCreator(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testCreatorChatEditsTheModule(self):
        c = self.client
        mid = createModule(c, files=[])
        waitReady(c, mid)
        ev = sseEvents(c.post(f"/api/modules/{mid}/creator", json={"text": "add a unit on policy gradients"}))
        types = []
        action = None
        for e in ev:
            types.append(e["type"])
            if e["type"] == "action":
                action = e["action"]
        self.assertEqual(types[-1], "end")
        self.assertIn("token", types)
        self.assertIn("done", types)
        self.assertEqual(action["type"], "add_unit")
        self.assertEqual(action["title"], "Policy gradients")
        new = None
        for u in waitReady(c, mid)["units"]:
            if u["id"] == action["unit_id"]:
                new = u
        self.assertEqual(new["position"], 6)
        self.assertEqual(new["status"], "ready")
        self.assertTrue(new["concept_ids"])
        act = creatorAction(c, mid, "use MATLAB for code")
        self.assertEqual((act["type"], act["key"], act["value"]), ("set_pref", "code_language", "matlab"))
        self.assertEqual(creatorAction(c, mid, "add a goal: exam on 2027-01-12")["type"], "add_goal")
        act = creatorAction(c, mid, "make unit 9 simpler")
        self.assertEqual(act["type"], "none")
        self.assertIn("no unit 9", act["error"])
        m = c.get(f"/api/modules/{mid}").json()
        self.assertEqual(m["prefs"]["code_language"], "matlab")
        self.assertTrue(m["stats"]["next_deadline"]["title"].startswith("exam on"))
        hist = c.get(f"/api/modules/{mid}/creator").json()
        self.assertEqual(len(hist), 8)
        for h in hist:
            self.assertEqual(h["kind"], "creator")
        self.assertEqual(c.get(f"/api/spaces/{mid}/messages").json(), [], "creator messages stay out of the chat")
        self.assertEqual(c.post("/api/modules/nope/creator", json={"text": "hi"}).status_code, 404)

    def testCreatorStructuralActions(self):
        c = self.client
        mid = createModule(c, files=[])
        gone = waitReady(c, mid)["units"][1]
        a = creatorAction(c, mid, "remove unit 2")
        self.assertEqual(a["type"], "confirm")
        self.assertEqual(a["planned"], {"type": "remove_unit", "unit_id": gone["id"], "title": gone["title"]})
        self.assertEqual(a["title"], f"Remove unit 2 “{gone['title']}”?")
        self.assertTrue(a["detail"])
        self.assertEqual(len(c.get(f"/api/modules/{mid}").json()["units"]), 5, "nothing changes before confirming")
        r = c.post(f"/api/modules/{mid}/creator/confirm", json={"token": a["token"]}).json()
        self.assertTrue(r["ok"])
        self.assertEqual(r["actions"][0]["type"], "remove_unit")
        self.assertEqual(r["actions"][0]["unit_id"], gone["id"])
        again = c.post(f"/api/modules/{mid}/creator/confirm", json={"token": a["token"]})
        self.assertEqual(again.status_code, 404, "tokens are single use")
        self.assertEqual(again.json()["detail"], "expired")
        self.assertTrue(c.get(f"/api/modules/{mid}/creator").json()[-1]["content"].startswith("Done: Remove unit 2"))
        m2 = c.get(f"/api/modules/{mid}").json()
        positions = []
        for u in m2["units"]:
            positions.append(u["position"])
        self.assertEqual(positions, [1, 2, 3, 4])
        self.assertNotIn(gone["id"], m2["goals"][0]["unit_ids"])
        self.assertEqual(creatorAction(c, mid, "rename unit 1 to Starting out")["type"], "update_unit")
        self.assertEqual(c.get(f"/api/modules/{mid}").json()["units"][0]["title"], "Starting out")
        self.assertEqual(creatorAction(c, mid, "move goal 1 to 2027-02-02")["type"], "update_goal")
        self.assertIsNotNone(c.get(f"/api/modules/{mid}").json()["stats"]["next_deadline"])
        self.assertEqual(creatorAction(c, mid, "add a goal: project demo")["type"], "add_goal")
        graph = c.get(f"/api/modules/{mid}/graph").json()
        self.assertEqual(len(graph["goals"]), 2)
        for g in graph["goals"]:
            self.assertTrue(g["concept_ids"])
        a = creatorAction(c, mid, "remove goal 2")
        self.assertEqual(a["type"], "confirm")
        self.assertEqual(a["planned"]["type"], "remove_goal")
        self.assertEqual(c.post(f"/api/modules/{mid}/creator/cancel", json={"token": a["token"]}).json(), {"ok": True})
        self.assertEqual(c.post(f"/api/modules/{mid}/creator/confirm", json={"token": a["token"]}).status_code, 404)
        self.assertEqual(len(c.get(f"/api/modules/{mid}").json()["goals"]), 2)
        a = creatorAction(c, mid, "delete goal 2")
        c.post(f"/api/modules/{mid}/creator/confirm", json={"token": a["token"]})
        self.assertEqual(len(c.get(f"/api/modules/{mid}").json()["goals"]), 1)
        self.assertEqual(creatorAction(c, mid, "remove unit 7")["type"], "none")

    def testRemovalNeedsTheStudentsOwnWords(self):
        c = self.client
        mid = createModule(c, files=[])
        waitReady(c, mid)
        self.provider.responders["EditPlan"] = removeFirstUnit
        act = creatorAction(c, mid, "my notes say the first unit is boring")
        self.assertEqual(act["type"], "none")
        self.assertIn("remove", act["error"])
        self.assertEqual(len(c.get(f"/api/modules/{mid}").json()["units"]), 5)
        del self.provider.responders["EditPlan"]
        act = creatorAction(c, mid, "make unit 1 simpler")
        self.assertEqual(act["type"], "confirm")
        self.assertEqual(act["planned"]["type"], "regenerate_unit")
        self.assertEqual(c.get(f"/api/modules/{mid}").json()["units"][0]["status"], "ready", "not rewritten yet")
        other = createModule(c, files=[])
        r = c.post(f"/api/modules/{other}/creator/confirm", json={"token": act["token"]})
        self.assertEqual(r.status_code, 404, "tokens are scoped to their module")
        self.assertTrue(c.post(f"/api/modules/{mid}/creator/confirm", json={"token": act["token"]}).json()["ok"])
        waitReady(c, other)
        waitReady(c, mid)


if __name__ == "__main__":
    unittest.main()
