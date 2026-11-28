#scene recipes on the server, orchestrator recipes, speak, scenes and the scene checks of module_verify
import json
import math
import unittest
from pathlib import Path
from unittest import mock

from learnanything.ai.providers import GenOptions
from learnanything.ai.router import Router
from learnanything.orchestrator import recipes as R
from learnanything.modules.visuals import cleanScene
from learnanything.modules.visuals import sceneIssues
from learnanything.orchestrator.scenes import makeScene
from learnanything.orchestrator.speak import speakIssues
from learnanything.orchestrator.speak import speakable
from learnanything.orchestrator.recipe_validate import tidyExpr

root = Path(__file__).resolve().parents[2]
cases = json.loads((root / "web" / "src" / "kit" / "speak-cases.json").read_text("utf-8"))["cases"]
bank = json.loads((root / "backend" / "learnanything" / "data" / "recipe_examples.json").read_text("utf-8"))


#a known good fill of a recipe, a copy of the first example
def good(rid):
    return json.loads(json.dumps(R.examplesFor(rid)[0]["slots"]))


#true when any text of the list contains the part
def hasText(texts, part):
    for t in texts:
        if part in t:
            return True
    return False


class TestSpeech(unittest.TestCase):

    #the same cases are checked against web/src/kit/speak.js by the vitest in kit.test.ts
    def testSpeechMatchesTheBrowserKitOnEverySharedCase(self):
        self.assertGreater(len(cases), 300)
        for c in cases:
            with self.subTest(case=c["in"]):
                self.assertEqual(speakable(c["in"]), c["speakable"])
                self.assertEqual(speakable(c["in"], part=True), c["part"])
                self.assertEqual(speakIssues(c["in"], "line"), c["issues"])
                self.assertEqual(speakIssues(c["in"], "line", part=True), c["issues_part"])

    def testSpeakableTurnsMathsIntoWords(self):
        self.assertEqual(speakable("P(spam|free) = 0.8"), "P of spam given free equals 0.8.")
        self.assertEqual(speakable("ε = 0.1"), "Epsilon equals 0.1.")
        self.assertTrue(speakIssues("Q(a) is used."))
        self.assertEqual(speakIssues("The value of Q of a rises."), [])


class TestCatalogue(unittest.TestCase):

    def testCatalogueCardsAndSchemas(self):
        ids = R.recipeIds()
        self.assertEqual(len(ids), 38)
        self.assertEqual(len(set(ids)), 38)
        self.assertEqual(set(R.families()), {"story", "process", "numbers", "graphs", "structure", "check"})
        full = R.catalogueText()
        short = R.catalogueText(short=True)
        for i in ids:
            self.assertIn(f"- {i} [", full)
            self.assertIn(f"- {i} [", short)
        self.assertLess(len(short), len(full))
        self.assertLess(len(full), 8000)
        notation = R.catalogueText(moves=["notation"])
        self.assertIn("equation-parts", notation)
        self.assertNotIn("agent-loop", notation)
        card = R.recipeCard("nudge-update")
        self.assertTrue(card.startswith('Recipe "nudge-update"'))
        self.assertIn("say_new", card)
        self.assertIn("Placeholders", card)
        s = R.slotSchema("nudge-update")
        self.assertEqual(s["title"], "Scene_nudge_update")
        self.assertEqual(s["type"], "object")
        self.assertIs(s["additionalProperties"], False)
        self.assertEqual(set(s["required"]), set(R.recipe("nudge-update")["slots"]))
        self.assertEqual(R.slotSchema("nudge-update", "SceneSlots")["title"], "SceneSlots")
        self.assertIsNone(R.slotSchema("nope"))
        self.assertEqual(R.recipeCard("nope"), "")
        self.assertEqual(R.recipe("nudge-update")["placeholders"], ["gap", "step", "new"])

    def testNearestExamplesComeFromTheSameRecipeAndMatchTheTopic(self):
        ex = R.nearestExamples("cycle", "k-means: assign points to the nearest centroid, then update centroids", 2)
        self.assertEqual(len(ex), 2)
        for e in ex:
            self.assertEqual(e["recipe"], "cycle")
        self.assertTrue("kmeans" in ex[0]["id"] or "k-means" in json.dumps(ex[0]).lower())
        self.assertEqual(R.nearestExamples("not-a-recipe", "anything"), [])
        self.assertTrue(R.nearestPlans("bellman equation value of a state", 1))

    def testFindArtResolvesNamesLikeTheKit(self):
        self.assertEqual(R.findArt("light bulb")["name"], "light-bulb")
        self.assertIn(R.findArt("robot", "3d")["key"], ("3d:robot", "flat:robot"))
        self.assertTrue(R.findArt("")["miss"])
        miss = R.findArt("zzqqxx")
        self.assertTrue(miss["miss"])
        self.assertEqual(miss["near"], [])

    def testEvalExprMatchesTheKit(self):
        self.assertAlmostEqual(R.evalExpr("(12.5 × 3 + 4) ÷ 2 − 0.75 × 2"), 19.25)
        self.assertEqual(R.evalExpr("2^-1"), 0.5)
        self.assertEqual(R.evalExpr("sqrt(16)+ln(1)"), 4)
        self.assertAlmostEqual(R.evalExpr("30%"), 0.3)
        self.assertTrue(math.isnan(R.evalExpr("abc")))
        self.assertTrue(math.isnan(R.evalExpr("__import__('os')")))
        self.assertTrue(math.isinf(R.evalExpr("1/0")))

class TestValidation(unittest.TestCase):

    def testEveryBankExampleValidatesCleanly(self):
        self.assertEqual(len(bank["examples"]), 452)
        self.assertEqual(len(bank["plans"]), 70)
        for e in bank["examples"]:
            clean, issues = R.validateSlots(e["recipe"], e["slots"])
            self.assertIsNotNone(clean, e["id"])
            self.assertEqual(issues, [], e["id"])

    def testNumbersTextAndPlaceholdersAreChecked(self):
        self.assertIsNone(R.validateSlots("nope", {})[0])
        self.assertEqual(R.validateSlots("key-point", "text")[1], ["not a JSON object"])
        s = good("nudge-update")
        s.update(old="abc", rate="2", thing="x" * 30, say_gap="The gap is {gap} here.", say_new="Move by {foo} now.")
        del s["say_rule"]
        clean, issues = R.validateSlots("nudge-update", s)
        joined = " | ".join(issues)
        self.assertIn('old must be a plain number like 0.5 (got "abc")', joined)
        self.assertIn("rate must be between 0 and 1", joined)
        self.assertIn("thing is too long (30 characters, at most 20)", joined)
        self.assertIn("{foo} is not a placeholder", joined)
        self.assertNotIn("{gap}", joined.split("{foo}")[0][-5:])
        self.assertIn("say_rule is missing", joined)
        self.assertEqual(clean["old"], "0")
        self.assertEqual(len(clean["thing"]), 20)

    def testListsPicksAndSpokenLines(self):
        s = good("cycle")
        s["steps"] = s["steps"][:2]
        s["steps"][0]["icon"] = "spaceship"
        clean, issues = R.validateSlots("cycle", s)
        self.assertTrue(hasText(issues, "steps needs 3 to 4 items (has 2)"))
        self.assertTrue(hasText(issues, "steps[1].icon must be one of"))
        self.assertEqual(clean["steps"][0]["icon"], "target")
        s = good("key-point")
        s["say_main"] = "α(r − Q) is the step"
        issues = R.validateSlots("key-point", s)[1]
        self.assertTrue(hasText(issues, "symbols the voice cannot read"))
        #the missing full stop and the minus sign are fixed by code, only the alpha goes back to the model
        clean, issues = R.validateSlots("key-point", s)
        self.assertFalse(hasText(issues, "must end with a full stop"))
        self.assertEqual(clean["say_main"], "α(r minus Q) is the step.")

    def testAlgebraStepsDoNotGetTheArithmeticRecipe(self):
        self.assertNotIn("worked-calc", R.allowedRecipes("To solve 2x + 3 = 11, subtract 3 from both sides."))
        self.assertIn("worked-calc", R.allowedRecipes("20% of 150: multiply 150 by 0.2 to get 30."))

    def testTidyKeepsTheRepairForRealMistakes(self):
        s = good("key-point")
        s["say_main"] = "the gradient = 4/2 = 2"
        clean, issues = R.validateSlots("key-point", s)
        self.assertFalse(hasText(issues, "symbols the voice cannot read"))
        self.assertEqual(clean["say_main"], "The gradient equals 4 over 2 equals 2.")
        self.assertEqual(tidyExpr("20% of 150"), "20 / 100 × 150")
        self.assertEqual(tidyExpr("3 x 4 = 12"), "3 × 4")

    def testPicturesNumbersCalcAndFormulas(self):
        s = good("key-point")
        s["pic"] = "light bulb"
        self.assertEqual(R.validateSlots("key-point", s)[0]["pic"], "light-bulb")
        s["pic"] = "zzqqxx"
        self.assertEqual(R.validateSlots("key-point", s)[0]["pic"], "light-bulb")
        #numbers given as json numbers are accepted, the grammar sends strings but a repair may not
        s = good("bell-curve")
        s["mean"] = 170
        s["sd"] = 7.5
        clean, issues = R.validateSlots("bell-curve", s)
        self.assertEqual(issues, [])
        self.assertEqual(clean["mean"], "170")
        self.assertEqual(clean["sd"], "7.5")
        s = good("worked-calc")
        s["lines"][0]["expr"] = "import os"
        self.assertTrue(hasText(R.validateSlots("worked-calc", s)[1], "is not arithmetic code can compute"))
        s = good("black-box")
        s["formula"] = "\\href{javascript:alert(1)}{x}"
        self.assertTrue(hasText(R.validateSlots("black-box", s)[1], "not allowed"))

    def testSpokenLinesInReadingOrder(self):
        s = good("cycle")
        lines = R.spokenLines("cycle", s)
        self.assertEqual(lines[0], speakable(s["say_intro"]))
        self.assertEqual(lines[-1], speakable(s["say_stop"]))
        self.assertEqual(len(lines), 2 + len(s["steps"]))

    @unittest.skipUnless(R.nodeAvailable(), "node is not installed")
    def testNodeCheckRunsTheRealKit(self):
        self.assertEqual(R.nodeCheck("key-point", good("key-point")), [])
        bad = good("key-point")
        bad["say_main"] = "Q(a)"
        self.assertTrue(R.nodeCheck("key-point", bad))


class TestVerifyPath(unittest.TestCase):

    def testCleanSceneBuildsAContractVisualOrDropsIt(self):
        log = []
        v = cleanScene("cycle", good("cycle"), "The k-means loop", "", log)
        self.assertEqual(v["kind"], "scene")
        self.assertEqual(v["recipe"], "cycle")
        self.assertTrue(v["slots"]["steps"])
        self.assertIsNone(cleanScene("cycle", {"steps": []}, "x", "", log))
        self.assertIn("scene 'cycle' dropped", log[-1])
        self.assertIsNone(cleanScene("nope", {}, "x", "", log))

    def testSceneIssuesUsesTheKitLayoutCheckWhenAvailable(self):
        seen = []

        def layout(rid, slots):
            seen.append(rid)
            return ["text runs off the frame"]

        with mock.patch.object(R, "nodeCheck", layout):
            clean, issues = sceneIssues("cycle", good("cycle"))
            self.assertEqual(issues, ["text runs off the frame"])
            self.assertEqual(seen, ["cycle"])
            clean, issues = sceneIssues("cycle", good("cycle"), layout=False)
            self.assertEqual(issues, [])


#a provider that answers ScenePick with a fixed recipe and SceneSlots with the given replies in turn
class SeqProvider:
    name = "seq"

    def __init__(self, recipe, replies):
        self.recipe = recipe
        self.replies = list(replies)
        self.calls = []

    async def listModels(self):
        return []

    async def chat(self, model, messages, opts):
        title = (opts.schema or {}).get("title")
        self.calls.append(title)
        if title == "ScenePick":
            return json.dumps({"recipe": self.recipe})
        reply = {}
        if self.replies:
            reply = self.replies.pop(0)
        return json.dumps(reply)


#a step of a draft the way the page builder hands it over
def draftStep(picture):
    return {"title": "Step 1: the loop", "picture": picture,
            "blocks": [{"type": "md", "text": "Assign points, then move centres, until nothing changes."}]}


#a router that always has one model
def oneModelRouter(provider, test):
    router = Router(provider, {})

    def route(task):
        return ["m"]

    test.enterContext(mock.patch.object(router, "routeFor", route))
    return router


class TestMakeScene(unittest.IsolatedAsyncioTestCase):

    async def testMakeSceneRepairsOnceThenGivesUp(self):
        goodSlots = good("cycle")
        bad = dict(goodSlots, say_intro="loop")
        log = []
        #bad first, good after the repair message
        p = SeqProvider("cycle", [bad, goodSlots])
        v = await makeScene(oneModelRouter(p, self), "M", "H", draftStep("the k-means loop"), log)
        self.assertEqual(v["kind"], "scene")
        self.assertEqual(p.calls, ["ScenePick", "SceneSlots", "SceneSlots"])
        #bad twice, no scene and the step keeps its other visuals
        p = SeqProvider("cycle", [bad, bad])
        self.assertIsNone(await makeScene(oneModelRouter(p, self), "M", "H", draftStep("the k-means loop"), log))
        self.assertIn("not made", log[-1])
        #a step without a picture never calls the model
        p = SeqProvider("cycle", [goodSlots])
        self.assertIsNone(await makeScene(oneModelRouter(p, self), "M", "H", draftStep(""), log))
        self.assertEqual(p.calls, [])
