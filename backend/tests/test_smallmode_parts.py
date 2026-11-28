#tests for the grounding, coverage, model choice and unit helpers of smallmode
import asyncio
import unittest

from learnanything.ai.fake import FakeProvider
from learnanything.ai.fake.smallmode import responders
from learnanything.ai.fence import fence
from learnanything.ai.router import Router
from learnanything.ai.smallmode import MicroRunner
from learnanything.ai.smallmode import SmallStats
from learnanything.ai.smallmode import checks
from learnanything.ai.smallmode import coverage
from learnanything.ai.smallmode import ground
from learnanything.ai.smallmode.examples import pickExample
from learnanything.ai.smallmode.models import chooseSmall
from learnanything.ai.smallmode.runner import tally
from learnanything.ai.smallmode.unit import draftSectionSmall
from learnanything.ai.smallmode.unit import draftTeaching

gb = 1024 ** 3


def run(coro):
    return asyncio.run(coro)


def makeRouter():
    provider = FakeProvider()
    provider.responders.update(responders)
    return Router(provider, {}), provider


class TestGround(unittest.TestCase):

    def testBestPartsPicksTheRelevantParagraph(self):
        text = "[p. 1] a\nThe cat sat on the mat.\n\n[p. 2] b\nThe mean is the sum divided by the count."
        parts = ground.bestParts(text, "what the mean is", 200)
        self.assertTrue(parts[0].startswith("[p. 2]"))

    def testBudgetIsKept(self):
        text = "\n\n".join(["Word " * 100] * 10)
        used = ground.groundFor(text, "", [], "word")
        self.assertLessEqual(len(used), ground.groundBudget + 50)

    def testRawPassagesDropsFenceLines(self):
        fenced = fence("[p. 1] doc\nhello", "SOURCES")[0]
        self.assertEqual(ground.rawPassages(fenced), "[p. 1] doc\nhello")

    def testContextText(self):
        text = ground.contextText({"previous": "Intro", "next": "Spread", "prerequisites": [],
                                   "glossary": [{"term": "mean", "meaning": "average"}]})
        self.assertIn("Before this section: Intro", text)
        self.assertIn("Term: mean means average", text)


class TestChecks(unittest.TestCase):

    def testInventedLabelsAreRemoved(self):
        value = {"text": "The mean is the sum divided by the count [p. 3] and also this [p. 99] is made up here."}
        checks.textProblems(value, 10, "[p. 3] notes\nthe mean", "zzz", "mean")
        self.assertIn("[p. 3]", value["text"])
        self.assertNotIn("[p. 99]", value["text"])

    def testCopyOfTheExampleIsRejected(self):
        example = "A leaf takes in carbon dioxide and water and chlorophyll catches the light for sugar making"
        value = {"text": example + " today"}
        problems = checks.textProblems(value, 15, "", example, "")
        self.assertTrue(problems)

    def testWrongAnswersMustDiffer(self):
        check = checks.WrongCheck("A rule")
        self.assertTrue(check({"wrong": ["A rule", "b", "c"], "wrong_why": ["xxxxxxxxx"] * 3}))
        self.assertEqual(check({"wrong": ["x one", "y two", "z three"], "wrong_why": ["xxxxxxxxx"] * 3}), [])

    def testNumberAnswerIsRejected(self):
        self.assertTrue(checks.questionProblems({"prompt": "What is the mean of 2 and 4?", "correct": "3",
                                                 "why_right": "It is the middle."}))

    def testWorkedExpressionMustRun(self):
        self.assertTrue(checks.workedProblems({"text": "We try something with 3 and 4 in a long sentence here.",
                                               "expr": "__import__('os')"}))
        self.assertEqual(checks.workedProblems({"text": "We add 3 and 4 in a long sentence to get 7 here.",
                                                "expr": "3 + 4"}), [])


class TestExamplesAndVotes(unittest.TestCase):

    def testExampleIsFromAnotherTopic(self):
        ex = pickExample("How a plant makes glucose from light", "photosynthesis in a leaf")
        self.assertNotEqual(ex["topic"], "photosynthesis")

    def testTally(self):
        self.assertEqual(tally([1, 2, 2]), (2, 2))
        self.assertEqual(tally([]), (None, 0))


class TestCoverage(unittest.TestCase):

    def testVotesJudgeEachIdea(self):
        router, provider = makeRouter()
        runner = MicroRunner(router, ["tiny:0.5b"])
        text = "The mean adds the values and divides by how many there are"
        result = run(coverage.checkExplanation(runner, text, ["adds the values", "uses the median instead"]))
        self.assertEqual(result["covered"], ["adds the values"])
        self.assertEqual(result["missing"], ["uses the median instead"])
        self.assertEqual(result["unknown"], [])


class TestChooseSmall(unittest.TestCase):

    def testTinyAndFallback(self):
        installed = ["qwen2.5:14b", "qwen3:0.6b"]
        self.assertEqual(chooseSmall("section", installed, 40 * gb), ("qwen3:0.6b", "qwen2.5:14b"))

    def testNoTinyInstalledMeansNoSmallmode(self):
        self.assertEqual(chooseSmall("section", ["qwen2.5:14b"], 40 * gb), (None, None))


#a database that knows nothing, enough for the context and research lookups of the unit helper
class StubDb:

    def __init__(self):
        self.events = []

    def one(self, sql, params=()):
        return None

    def all(self, sql, params=()):
        return []

    def logEvent(self, spaceId, kind, payload):
        self.events.append((kind, payload))


class StubCtx:

    def __init__(self, router):
        self.router = router


class StubGen:

    def __init__(self, router):
        self.db = StubDb()
        self.ctx = StubCtx(router)

    async def draftSection(self, unit, module, outline, s, index, concepts, lang, instructions, before=None,
                           after=None, previousUnit=""):
        self.normalModule = module
        return {"normal": True}

    async def passages(self, unit, s):
        return fence("[p. 3] mean.pdf\nThe mean of 2, 4 and 6 is 4 because 12 divided by 3 is 4.", "SOURCES")[0]


class TestUnitHelper(unittest.TestCase):

    def testDraftAndEvent(self):
        router, provider = makeRouter()
        gen = StubGen(router)
        unit = {"id": "u1", "space_id": "s1"}
        section = {"id": "mean", "kind": "teach", "heading": "The mean balances a list", "focus": "mean of numbers",
                   "steps": ["what it is", "how to compute it"], "concepts": ["mean"]}
        concepts = [{"key": "mean", "name": "Mean", "summary": "sum over count"}]
        draft = run(draftSectionSmall(gen, unit, section, concepts, "keep it short", "tiny:0.5b", None,
                                      {"wordsPerStep": 50}))
        self.assertEqual(len(draft["steps"]), 2)
        kind, payload = gen.db.events[0]
        self.assertEqual(kind, "smallmode")
        self.assertEqual(payload["stats"]["fallbackCalls"], 0)
        self.assertGreater(payload["stats"]["calls"], 5)


class TestDraftTeaching(unittest.TestCase):
    unit = {"id": "u1", "space_id": "s1"}
    section = {"id": "mean", "kind": "teach", "heading": "The mean balances a list", "focus": "mean of numbers",
               "steps": ["what it is", "how to compute it"], "concepts": ["mean"]}
    concepts = [{"key": "mean", "name": "Mean", "summary": "sum over count"}]

    def setUp(self):
        router, provider = makeRouter()
        router.installed = ["qwen3:0.6b", "qwen2.5:7b"]
        self.gen = StubGen(router)

    def go(self, plan, section=None):
        module = {"plan": plan}
        return run(draftTeaching(self.gen, self.unit, module, {}, section or self.section, 0, self.concepts, "",
                                 ""))

    def testTinyPlanUsesSmallmode(self):
        plan = {"quality": "tiny", "models": {"section": "qwen3:0.6b"}, "smallFallback": "qwen2.5:7b",
                "wordsPerStep": 50, "stepsPerSection": 3}
        draft = self.go(plan)
        self.assertIn("steps", draft)
        self.assertEqual(self.gen.db.events[0][0], "smallmode")

    def testOtherPlansUseTheNormalWriter(self):
        self.assertEqual(self.go({"quality": "balanced", "models": {"section": "qwen2.5:7b"}}), {"normal": True})
        self.assertEqual(self.go({}), {"normal": True})

    def testCodeSectionUsesTheNormalWriter(self):
        plan = {"quality": "tiny", "models": {"section": "qwen3:0.6b"}}
        section = dict(self.section)
        section["kind"] = "code"
        self.assertEqual(self.go(plan, section), {"normal": True})

    def testFailureFallsBackWithoutTheTinyModel(self):
        def broken(request):
            return {"text": "x"}

        self.gen.ctx.router.provider.responders["SmallText"] = broken
        plan = {"quality": "tiny", "models": {"section": "qwen3:0.6b"}, "smallFallback": "qwen2.5:7b"}
        self.assertEqual(self.go(plan), {"normal": True})
        self.assertEqual(self.gen.normalModule["plan"]["models"]["section"], "qwen2.5:7b")


if __name__ == "__main__":
    unittest.main()
