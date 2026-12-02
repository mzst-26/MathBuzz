#the module system end to end through the http api with the deterministic fake model (docs/MODULE_SYSTEM.md)
import json
import unittest
from pathlib import Path

from moduletesting import allSteps
from moduletesting import anyHas
from moduletesting import blocksOfType
from moduletesting import createModule
from moduletesting import dbOf
from moduletesting import pageInventory
from moduletesting import readyOrder
from moduletesting import waitReady
from moduletesting import walkVisuals
from testing import AppTestCase
from testing import sseEvents

from learnanything.ai import module_schema as ms
from learnanything.core.schema import errorText
from learnanything.core.schema import validate

fixtures = Path(__file__).resolve().parents[2] / "web" / "src" / "fixtures"
allBlockTypes = {"md", "equation", "worked", "check", "code", "note", "warn", "goal", "table", "visual", "exercise"}
allVisualKinds = {"cycle", "flow", "cards", "table", "sequence", "plot", "bars", "grid", "process", "code", "scene"}
#what must never reach the browser in a page
answerKeys = ("correct_index", "why_right", "option_feedback", "misconception", "total += (gamma ** k) * r",
              "assert discounted_sum", "\"solution\"", "\"answer\"", "key_ideas")


#fail with the schema errors when data does not fit
def assertFits(test, schema, data):
    clean, errors = validate(schema, data)
    test.assertEqual(errors, [], errorText(errors))


class TestContract(unittest.TestCase):

    def testFixturesMatchTheContract(self):
        cases = [("unit-rl", ms.unitDetailSchema), ("module-rl", ms.moduleViewSchema), ("graph-rl", ms.graphSchema),
                 ("learning-rl", ms.learningViewSchema)]
        for name, schema in cases:
            with self.subTest(case=name):
                assertFits(self, schema, json.loads((fixtures / f"{name}.json").read_text("utf-8")))

    def testFixtureFieldsAreConsistent(self):
        unit = json.loads((fixtures / "unit-rl.json").read_text("utf-8"))
        steps = []
        for st in allSteps(unit["page"]):
            steps.append(st["id"])
        self.assertEqual(len(steps), len(set(steps)), "step ids are unique within a unit")
        self.assertLessEqual(set(unit["step_ratings"]), set(steps))
        self.assertEqual(unit["page"]["sections"][-1]["kind"], "quiz")
        self.assertEqual(unit["page"]["sections"][-2]["kind"], "cheatsheet")
        mod = json.loads((fixtures / "module-rl.json").read_text("utf-8"))
        unitIds = set()
        for u in mod["units"]:
            unitIds.add(u["id"])
        for g in mod["goals"]:
            self.assertLessEqual(set(g["unit_ids"]), unitIds)
        graph = json.loads((fixtures / "graph-rl.json").read_text("utf-8"))
        cids = set()
        for c in graph["concepts"]:
            cids.add(c["id"])
        for e in graph["edges"]:
            self.assertIn(e["src"], cids)
            self.assertIn(e["dst"], cids)

class TestJourney(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #the module is built in order and every block type and visual kind reaches the page
    def checkBuilt(self, mid, m):
        assertFits(self, ms.moduleViewSchema, m)
        self.assertEqual(m["status"], "ready")
        self.assertEqual(len(m["units"]), 5)
        for u in m["units"]:
            self.assertEqual(u["status"], "ready")
        self.assertEqual(m["prefs"]["code_language"], "python")
        self.assertTrue(m["goals"])
        self.assertTrue(m["how_to"])
        self.assertEqual(readyOrder(self.client, mid), [1, 2, 3, 4, 5])
        #the built-in maths fundamentals module is listed beside the generated one
        cards = []
        for c in self.client.get("/api/modules").json():
            if c["id"] != "fundamentals":
                cards.append(c)
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["id"], mid)
        self.assertEqual(cards[0]["units_total"], 5)
        assertFits(self, ms.moduleCardSchema, cards[0])

    #the page of the first unit, its tags, source and the answer keys kept on the server
    def checkPage(self, unit):
        assertFits(self, ms.unitDetailSchema, unit)
        page = unit["page"]
        blocks, visuals = pageInventory(page)
        self.assertEqual(blocks, allBlockTypes)
        self.assertEqual(visuals, allVisualKinds)
        kinds = []
        for s in page["sections"]:
            kinds.append(s["kind"])
        self.assertEqual(kinds[-2:], ["cheatsheet", "quiz"])
        self.assertIn("code", kinds)
        self.assertGreaterEqual(len(page["sections"][-1]["questions"]), 4)
        tagKinds = set()
        for t in page["tags"]:
            tagKinds.add(t["kind"])
            #model slug tags are ignored
            self.assertFalse("-" in t["text"] and " " not in t["text"])
        self.assertLessEqual({"source", "goal"}, tagKinds)
        src = page["sections"][0]["source"]
        self.assertTrue(src["document_id"])
        self.assertEqual(src["page"], 1)
        self.assertTrue(src["label"].endswith("· p. 1"))
        ids = set()
        for st in allSteps(page):
            ids.add(st["id"])
            self.assertTrue(st["concept_id"])
        self.assertEqual(len(ids), len(allSteps(page)))
        raw = json.dumps(page)
        for secret in answerKeys:
            self.assertNotIn(secret, raw, f"answer key leaked: {secret}")

    #the verify step corrected the wrong worked result and dropped the bad edge and code line
    def checkVerified(self, page):
        worked = []
        for b in blocksOfType(page, "worked"):
            worked.append(b["text"])
        self.assertTrue(anyHas(worked, "2.71"))
        self.assertFalse(anyHas(worked, "2.81"))
        flows = []
        for b in blocksOfType(page, "visual"):
            if b["visual"]["kind"] == "flow":
                flows.append(b["visual"])
        self.assertTrue(flows)
        for f in flows:
            for e in f["edges"]:
                self.assertNotEqual(e["to"], "nowhere")
        panels = {}
        for s in page["sections"]:
            if s.get("panel"):
                panels[s["panel"]["kind"]] = s["panel"]
        code = panels["code"]
        n = len(code["code"].splitlines())
        grids = []
        for st in code["stages"]:
            for ln in st["lines"]:
                self.assertTrue(1 <= ln <= n)
            if st.get("visual"):
                for v in walkVisuals(st["visual"]):
                    if v["kind"] == "grid":
                        grids.append(v)
        widths = set()
        for row in grids[0]["cells"]:
            widths.add(len(row))
        self.assertEqual(len(widths), 1, "grid padded to a rectangle")
        self.assertEqual(panels["plot"]["params"][0]["name"], "g")
        self.assertIn("{g^10}", panels["plot"]["readout"])

    #the checks answer through the question endpoint with option feedback
    def checkAnswers(self, page):
        checks = []
        mcqs = []
        for b in blocksOfType(page, "check"):
            checks.append(b["question"])
            if b["question"]["type"] == "mcq":
                mcqs.append(b["question"])
        db = dbOf(self.client)
        data = json.loads(db.one("SELECT data_json FROM questions WHERE id=?", (mcqs[0]["id"],))["data_json"])
        right = self.client.post(f"/api/questions/{mcqs[0]['id']}/answer",
                                 json={"response": str(data["correct_index"]), "confidence": 2}).json()
        self.assertEqual(right["level"], "correct")
        self.assertTrue(right["feedback"].startswith("Correct."))
        self.assertGreater(len(right["feedback"]), 9)
        data2 = json.loads(db.one("SELECT data_json FROM questions WHERE id=?", (mcqs[1]["id"],))["data_json"])
        wrongIndex = 0
        if data2["correct_index"] == 0:
            wrongIndex = 1
        wrong = self.client.post(f"/api/questions/{mcqs[1]['id']}/answer",
                                 json={"response": str(wrongIndex), "confidence": 3}).json()
        self.assertEqual(wrong["level"], "incorrect")
        self.assertIn(data2["options"][wrongIndex]["feedback"], wrong["feedback"])
        for q in checks:
            if q["type"] == "numeric":
                r = self.client.post(f"/api/questions/{q['id']}/answer", json={"response": "9"}).json()
                self.assertEqual(r["level"], "correct")
                break

    #ratings and explanations
    def checkSignals(self, uid, steps):
        c = self.client
        self.assertTrue(c.post(f"/api/units/{uid}/steps/{steps[0]['id']}/rate", json={"rating": "got"}).json()["ok"])
        self.assertTrue(c.post(f"/api/units/{uid}/steps/{steps[1]['id']}/rate", json={"rating": "lost"}).json()["ok"])
        self.assertEqual(c.post(f"/api/units/{uid}/steps/nope/rate", json={"rating": "got"}).status_code, 404)
        self.assertEqual(c.post(f"/api/units/{uid}/steps/{steps[0]['id']}/rate", json={"rating": "meh"}).status_code,
                         422)
        self.assertEqual(c.get(f"/api/units/{uid}").json()["step_ratings"],
                         {steps[0]["id"]: "got", steps[1]["id"]: "lost"})
        stored = json.loads(dbOf(c).one("SELECT page_json FROM units WHERE id=?", (uid,))["page_json"])
        ideas = None
        for st in allSteps(stored):
            if st["id"] == steps[1]["id"]:
                ideas = st["key_ideas"]
        text = "y is " + ", ".join(ideas) + " because the weight scales the input"
        good = c.post(f"/api/units/{uid}/steps/{steps[1]['id']}/explain", json={"text": text}).json()
        assertFits(self, ms.stepEventResultSchema, good)
        self.assertIn(good["verdict"], ("correct", "partly"))
        self.assertTrue(good["key_ideas_found"])
        bad = c.post(f"/api/units/{uid}/steps/{steps[0]['id']}/explain",
                     json={"text": "bananas are yellow and grow on trees"}).json()
        #a short attempt gets counts, not the names of the hidden key ideas it missed
        self.assertEqual(bad["verdict"], "not_yet")
        self.assertTrue(bad["key_ideas_missing_count"])
        self.assertEqual(bad["key_ideas_missing"], [])
        #a unit cannot be marked studied before its steps were rated
        early = c.post(f"/api/units/{uid}/studied", json={"studied": True})
        self.assertEqual(early.status_code, 409)
        for st in steps[2:]:
            c.post(f"/api/units/{uid}/steps/{st['id']}/rate", json={"rating": "got"})
        self.assertTrue(c.post(f"/api/units/{uid}/studied", json={"studied": True}).json()["ok"])

    #my learning sees the struggles, explanations and mastery
    def checkLearning(self, mid, uid, steps):
        learning = self.client.get(f"/api/modules/{mid}/learning").json()
        assertFits(self, ms.learningViewSchema, learning)
        kinds = set()
        for s in learning["struggles"]:
            kinds.add(s["kind"])
        self.assertLessEqual({"lost", "confident_error", "explanation_not_yet"}, kinds)
        self.assertIn(learning["next"]["kind"], ("remediate", "review"))
        explained = set()
        for e in learning["explanations"]:
            explained.add(e["step_id"])
        self.assertEqual(explained, {steps[0]["id"], steps[1]["id"]})
        mine = None
        notStarted = set()
        for x in learning["mastery_by_unit"]:
            if x["unit_id"] == uid:
                mine = x
        for x in learning["not_started"]:
            notStarted.add(x["unit_id"])
        self.assertTrue(mine["studied"])
        self.assertEqual(mine["checks"], 3)
        self.assertEqual(mine["correct"], 2)
        self.assertNotIn(uid, notStarted)
        self.assertEqual(len(notStarted), 4)
        titles = []
        for tip in learning["coach"]:
            titles.append(tip["title"].lower())
        self.assertTrue(anyHas(titles, "confident"))
        m2 = self.client.get(f"/api/modules/{mid}").json()
        self.assertEqual(m2["stats"]["units_studied"], 1)
        self.assertGreaterEqual(m2["stats"]["struggles"], 3)
        return m2

    #the concept map
    def checkGraph(self, mid):
        graph = self.client.get(f"/api/modules/{mid}/graph").json()
        assertFits(self, ms.graphSchema, graph)
        colours = []
        for u in graph["units"]:
            colours.append(u["colour"])
        self.assertEqual(colours, [0, 1, 2, 3, 4])
        self.assertTrue(graph["concepts"])
        for c in graph["concepts"]:
            self.assertTrue(c["unit_id"])
        self.assertTrue(graph["edges"])
        self.assertTrue(graph["goals"][0]["concept_ids"])
        self.assertEqual(graph["documents"][0]["filename"], "rl.md")
        self.assertTrue(graph["documents"][0]["unit_ids"])

    def testModuleJourney(self):
        mid = createModule(self.client)
        m = waitReady(self.client, mid)
        self.checkBuilt(mid, m)
        unit = self.client.get(f"/api/units/{m['units'][0]['id']}").json()
        self.checkPage(unit)
        self.checkVerified(unit["page"])
        self.checkAnswers(unit["page"])
        uid = unit["id"]
        steps = allSteps(unit["page"])
        self.checkSignals(uid, steps)
        m2 = self.checkLearning(mid, uid, steps)
        self.checkGraph(mid)
        #the ask dock, step text arrives fenced and the title of the module is not replaced by intake
        r = self.client.post(f"/api/spaces/{mid}/chat", json={"text": "Why is it 2.71?",
                                                              "context": "Step 3: a discounted sum"})
        self.assertEqual(sseEvents(r)[-1]["type"], "end")
        self.assertIn("Step 3: a discounted sum", self.provider.lastSystem)
        self.assertIn("<<<STEP-", self.provider.lastSystem)
        self.assertEqual(self.client.get(f"/api/modules/{mid}").json()["title"], m2["title"])
        #deleting the module removes everything it owns
        self.assertTrue(self.client.delete(f"/api/spaces/{mid}").json()["ok"])
        for table in ("units", "goals", "exercises", "step_events", "questions"):
            n = dbOf(self.client).one(f"SELECT COUNT(*) AS n FROM {table} WHERE space_id=?", (mid,))["n"]
            self.assertEqual(n, 0)
        self.assertEqual(self.client.get(f"/api/modules/{mid}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/units/{uid}").status_code, 404)


if __name__ == "__main__":
    unittest.main()


class TestMathsScope(unittest.TestCase):

    def testScopedOnlyForMaths(self):
        from learnanything.modules.common import scoped
        self.assertIn("foundation-year maths", scoped("fractions", {"subject": "maths"}))
        self.assertEqual(scoped("fractions", {}), "fractions")
