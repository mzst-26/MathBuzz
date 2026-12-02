#the learning preferences and the build plan through the http api, short courses are short and the first lesson is early
import json
import time
import unittest
from unittest import mock

from moduletesting import Bound
from moduletesting import createModule
from moduletesting import dbOf
from moduletesting import waitReady
from moduletesting import waitUntil
from testing import AppTestCase
from testing import makeClient
from testing import makeSettings
from testing import tempFolder

from learnanything import app as appModule
from learnanything.ai.fake import FakeProvider
from learnanything.ai.fake.research import researchCheck
from learnanything.core.text import loadJson
from learnanything.modules import outline as outlineModule
from learnanything.modules.service import ModuleService

modelWords = ("qwen", "gemma", "llama", "fake-", "ollama", "phi", "mistral", ":8b", ":3b")


#the profile of a module
def profileOf(client, mid):
    row = dbOf(client).one("SELECT profile_json FROM spaces WHERE id=?", (mid,))
    return loadJson(row["profile_json"], {})


#a test app that also serves the preferences routes and has the fake research check
class PlannerCase(AppTestCase):

    def startPlanner(self, provider=None):
        areas = appModule.apiAreas + ("learnanything.api.preferences",)
        patcher = mock.patch.object(appModule, "apiAreas", areas)
        patcher.start()
        self.addCleanup(patcher.stop)
        client = self.startApp(provider)
        self.provider.responders["ResearchCheck"] = researchCheck
        return client


class TestPreferencesApi(PlannerCase, unittest.TestCase):

    def setUp(self):
        self.startPlanner()

    def testChoicesComeWithPlainWordsAndNoModelNames(self):
        r = self.client.get("/api/preferences")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        keys = []
        for f in body["fields"]:
            keys.append(f["key"])
            self.assertTrue(f["label"] and f["help"])
            for o in f["options"]:
                self.assertTrue(o["label"] and o["help"])
        self.assertEqual(keys, ["pace", "length", "depth", "chunk", "detail", "modelSize"])
        self.assertEqual(body["defaults"]["sessionMinutes"], 30)
        self.assertEqual(body["sessionMinutes"]["min"], 5)
        text = json.dumps(body).lower()
        for word in modelWords:
            self.assertNotIn(word, text)

    def testPreviewSaysMinutesAndUnitsInPlainWords(self):
        r = self.client.post("/api/preferences/preview", json={"prefs": {"length": "short", "pace": "quick"}})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["units"], 3)
        self.assertRegex(body["summary"], r"^About (\d+ minutes|a minute) to the first lesson, 3 units\.$")
        self.assertEqual(body["preferences"], {"length": "short", "pace": "quick"})
        text = json.dumps(body).lower()
        for word in modelWords:
            self.assertNotIn(word, text)
        self.assertNotIn("models", body)

    def testShorterChoicesPreviewSmaller(self):
        short = self.client.post("/api/preferences/preview", json={"prefs": {"length": "short"}}).json()
        long = self.client.post("/api/preferences/preview", json={"prefs": {"length": "extensive"}}).json()
        self.assertTrue(short["units"] < long["units"])
        self.assertTrue(short["totalMinutes"] < long["totalMinutes"])

    def testEmptyBodyGivesTheDefaultPreview(self):
        r = self.client.post("/api/preferences/preview")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["units"], 6)

    def testBadChoiceIs422(self):
        r = self.client.post("/api/preferences/preview", json={"prefs": {"pace": "warp"}})
        self.assertEqual(r.status_code, 422)
        self.assertIn("pace", r.json()["detail"])
        r = self.client.post("/api/preferences/preview", json={"prefs": {"sessionMinutes": 1}})
        self.assertEqual(r.status_code, 422)
        r = self.client.post("/api/preferences/preview", json={"prefs": "x"})
        self.assertEqual(r.status_code, 422)


class TestPlannedBuild(PlannerCase, unittest.TestCase):

    def setUp(self):
        self.startPlanner()

    #the section counts of every unit of a module, teaching sections apart from the cheat sheet and quiz
    def sectionKinds(self, mid):
        out = []
        for u in dbOf(self.client).all("SELECT outline_json FROM units WHERE space_id=? ORDER BY position", (mid,)):
            kinds = []
            for s in loadJson(u["outline_json"], {}).get("sections", []):
                kinds.append(s["kind"])
            out.append(kinds)
        return out

    def testOldPreferencesStillBuildTheOldCourse(self):
        mid = createModule(self.client, files=[], prefs={"code_language": "python", "level": "beginner"})
        m = waitReady(self.client, mid)
        self.assertEqual(len(m["units"]), 5)
        self.assertEqual(m["prefs"]["code_language"], "python")
        self.assertEqual(m["level"], "beginner")
        plan = profileOf(self.client, mid)["plan"]
        self.assertEqual(plan["units"], 6)
        self.assertEqual(plan["firstReady"], "unit1-section1")

    def testAShortQuickCourseIsReallyShort(self):
        prefs = {"code_language": "python", "length": "short", "pace": "quick", "chunk": "small"}
        mid = createModule(self.client, files=[], prefs=prefs)
        m = waitReady(self.client, mid)
        self.assertEqual(len(m["units"]), 3)
        self.assertEqual(m["prefs"]["pace"], "quick")
        plan = profileOf(self.client, mid)["plan"]
        for kinds in self.sectionKinds(mid):
            teaching = 0
            for k in kinds:
                if k in ("teach", "toolkit", "code", "connections"):
                    teaching += 1
            self.assertEqual(teaching, plan["sectionsPerUnit"])
            self.assertEqual(kinds[-2:], ["cheatsheet", "quiz"])
        for u in m["units"]:
            self.assertEqual(u["sections_ready"], u["sections_total"])
        full = createModule(self.client, files=[], prefs={"code_language": "python"})
        self.assertTrue(len(waitReady(self.client, full)["units"]) > len(m["units"]))

    def testStepsOfAShortSectionAreFewer(self):
        mid = createModule(self.client, files=[], prefs={"chunk": "small", "pace": "quick", "length": "short"})
        waitReady(self.client, mid)
        for u in dbOf(self.client).all("SELECT outline_json FROM units WHERE space_id=?", (mid,)):
            for s in loadJson(u["outline_json"], {}).get("sections", []):
                self.assertTrue(len(s.get("steps") or []) <= 2)

    def testBadPreferenceIsRefusedWhenCreating(self):
        r = self.client.post("/api/modules", data={"request": "learn x", "prefs": json.dumps({"pace": "warp"})})
        self.assertEqual(r.status_code, 422)

    def testNotEnoughKnowledgeStopsWithQuestions(self):
        mid = createModule(self.client, text="Teach me the obscure rules of probability", files=[])

        #the profile once the build waits for context, else None
        def waiting():
            prof = profileOf(self.client, mid)
            if prof["build"].get("state") == "needs_context":
                return prof
            return None

        prof = waitUntil(waiting)
        self.assertEqual(len(prof["build"]["questions"]), 2)
        time.sleep(0.3)
        self.assertEqual(dbOf(self.client).one("SELECT COUNT(*) AS n FROM units WHERE space_id=?", (mid,))["n"], 0)
        view = self.client.get(f"/api/modules/{mid}").json()
        self.assertEqual(view["status"], "needs_context")
        self.assertEqual(len(view["questions"]), 2)
        url = f"/api/modules/{mid}/context"
        self.assertEqual(self.client.post(url, json={"text": "   "}).status_code, 422)
        answer = self.client.post(url, json={"text": "The rules of rolling two dice and adding them up, for beginners"})
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.json()["status"], "building")
        #the fake research still finds too little, so the build may ask again, a ready module is not waiting
        other = createModule(self.client, text="Linear regression", files=[])
        self.assertEqual(self.client.post(f"/api/modules/{other}/context", json={"text": "more"}).status_code, 409)
        service = ModuleService(self.client.app.state.ctx)
        service.provideContext(mid, "It is the probability of rolling two dice, I want the rules and a sample round.")
        self.assertEqual(profileOf(self.client, mid)["build"]["state"], "queued")

    def testMaterialsMeanNoResearchStop(self):
        mid = createModule(self.client, text="Teach me the obscure rules of probability")
        m = waitReady(self.client, mid)
        self.assertTrue(len(m["units"]) >= 3)

    def testAMissingResearchAreaNeverBlocksTheBuild(self):
        with mock.patch.dict("sys.modules", {"learnanything.research": None}):
            mid = createModule(self.client, text="Teach me the obscure rules of probability", files=[])
            m = waitReady(self.client, mid)
        self.assertEqual(len(m["units"]), 5)

    def testAResearchFailureNeverBlocksTheBuild(self):
        async def broken(*args, **kwargs):
            raise RuntimeError("no network")

        with mock.patch("learnanything.research.gather", broken):
            mid = createModule(self.client, files=[])
            m = waitReady(self.client, mid)
        self.assertEqual(len(m["units"]), 5)


#a hold that never holds, the old order where every unit is outlined before any section is written
def neverHold(self, unit, plan):
    return False


#the seconds from asking for a module to its first written section, with a model that takes a while for each call
def secondsToFirstSection(test, hold):
    folder = tempFolder(test)
    provider = FakeProvider()
    provider.schemaDelays = {"ModuleBlueprint": 0.3, "UnitOutline": 0.15, "SectionDraft": 0.4, "CheatSheetDraft": 0.1,
                             "QuestionSet": 0.1}
    provider.responders["ResearchCheck"] = researchCheck
    patches = []
    if not hold:
        patches.append(mock.patch.object(outlineModule.OutlineWriter, "holdForFirst", neverHold))
    for p in patches:
        p.start()
        test.addCleanup(p.stop)
    with makeClient(makeSettings(folder), provider) as client:
        start = time.time()
        mid = createModule(client, files=[], prefs={"code_language": "python"})
        waitUntil(Bound(sectionsReady, client, mid), 30, 0.01)
        first = time.time() - start
    return round(first, 2)


#the number of written sections of a module
def sectionsReady(client, mid):
    total = 0
    for u in client.get(f"/api/modules/{mid}").json()["units"]:
        total += u.get("sections_ready") or 0
    return total


class TestFirstLesson(unittest.TestCase):

    def testTheFirstSectionIsReadyBeforeTheOtherUnitsAreOutlined(self):
        withHold = secondsToFirstSection(self, True)
        without = secondsToFirstSection(self, False)
        print(f"time to first section, fake model with delays: held outlines {withHold}s, every outline first "
              f"{without}s")
        self.assertTrue(withHold < without)


if __name__ == "__main__":
    unittest.main()
