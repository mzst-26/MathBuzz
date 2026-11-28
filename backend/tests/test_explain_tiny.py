#the quick explain it back check, rules first, the tiny model role, the timeout path and the http route
import asyncio
import unittest
from unittest import mock

from test_voice_explain import FixedReply
from test_voice_explain import database
from test_voice_explain import stepWithIdeas
from test_voice_explain import unitFixture
from testing import AppTestCase

from learnanything.ai.module_schema import stepEventResultSchema
from learnanything.ai.providers import ModelInfo
from learnanything.core.schema import validate
from learnanything.orchestrator import explain_check as xc
from learnanything.orchestrator import explain_tiny as tiny


#a router with a list of installed models
class FakeRouter:

    def __init__(self, names, fast="fast-1"):
        self.installed = names
        self.models = []
        for n in names:
            self.models.append(ModelInfo(n, {"completion"}, sizeBytes=500_000_000))
        self.fast = fast

    def modelFor(self, role):
        if role == "fast":
            return self.fast
        return None


class TestRules(unittest.TestCase):

    def testOffTopicIsDecidedByRulesAlone(self):
        score = xc.scoreIdeas([xc.Idea("reward", "term", need=["reward"])], "bananas are yellow")
        out = tiny.precheck("Rewards", "An agent gets a reward.", "bananas are yellow", score)
        self.assertTrue(out["offtopic"])
        self.assertEqual(out["verdict"], "not yet")

    def testSharedWordsLeaveTheJudgingToTheModel(self):
        score = xc.scoreIdeas([xc.Idea("discount", "term", need=["discount"])], "the reward matters")
        self.assertIsNone(tiny.precheck("Rewards", "An agent gets a reward.", "the reward matters", score))

    def testFoundKeyIdeasNeedNoRuleDecision(self):
        score = xc.scoreIdeas([xc.Idea("reward", "term", need=["reward"])], "a reward")
        self.assertIsNone(tiny.precheck("x", "y", "a reward", score))

    def testPromptIsSmallAndFencedAndAsksForStrictJson(self):
        score = xc.scoreIdeas([xc.Idea("reward", "term", need=["reward"])], "a reward")
        msgs = tiny.tinyMessages("Rewards", "S" * 5000, "N" * 5000, score)
        total = len(msgs[0].content) + len(msgs[1].content)
        self.assertLess(total, 3200)
        self.assertIn("JSON only", msgs[1].content)
        self.assertEqual(tiny.tinyCheckSchema["required"], ["verdict"])


class TestModelChoice(unittest.TestCase):

    def testSmallestTierFirst(self):
        router = FakeRouter(["qwen3:4b", "qwen3:0.6b", "fast-1"])
        self.assertEqual(tiny.explainModel(router), "qwen3:0.6b")

    def testNeverUsesAHeavyModel(self):
        #explain it back is checked by a light model only, else by rules alone
        self.assertIsNone(tiny.explainModel(FakeRouter(["qwen2.5:14b", "fast-1"])))
        self.assertIsNone(tiny.explainModel(FakeRouter(["mystery:8b"], fast="mystery:8b")))
        self.assertEqual(tiny.explainModel(FakeRouter(["mystery:3b"], fast="mystery:3b")), "mystery:3b")
        self.assertEqual(tiny.explainModel(FakeRouter(["qwen2.5:14b", "qwen3:1.7b"])), "qwen3:1.7b")


class TestTinyReading(unittest.IsolatedAsyncioTestCase):

    async def testTimeoutRaises(self):
        class Slow:
            installed = ["qwen3:1.7b"]
            models = []

            def modelFor(self, role):
                return "fast-1"

            async def askJson(self, *args, **kwargs):
                await asyncio.sleep(5)

        with mock.patch.object(tiny, "explainTimeout", 0.05):
            with self.assertRaises(tiny.ExplainTimeout):
                await tiny.tinyReading(Slow(), [])

    async def testUsesTheChosenModelAndFillsTheFullCheck(self):
        seen = {}

        class Quick:
            installed = ["qwen3:0.6b"]
            models = [ModelInfo("qwen3:0.6b", {"completion"}, sizeBytes=500_000_000)]

            def modelFor(self, role):
                return None

            async def askJson(self, task, schema, messages, **kwargs):
                seen["models"] = kwargs["models"]
                return {"right": "a", "missing": "", "wrong": "", "verdict": "partly"}

        out = await tiny.tinyReading(Quick(), [])
        self.assertEqual(seen["models"], ["qwen3:0.6b"])
        self.assertFalse(out["offtopic"])
        self.assertEqual(out["verdict"], "partly")
        self.assertEqual(out["tip"], "")


class TestRoute(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def submit(self, unitId, step, text):
        return self.client.post(f"/api/units/{unitId}/steps/{step['id']}/explain", json={"text": text})

    def testOneCallJudgesAndStores(self):
        moduleId, unitId, detail, steps = unitFixture(self.client)
        step = stepWithIdeas(steps)
        before = len(self.provider.calls)
        text = "In my words: " + "; ".join(step["key_ideas"]) + ". " + step["title"]
        out = self.submit(unitId, step, text).json()
        self.assertEqual(validate(stepEventResultSchema, out)[1], [])
        self.assertIn(out["verdict"], ("correct", "partly", "not_yet"))
        #one short model call, not two readings
        calls = []
        for model, title in self.provider.calls[before:]:
            if title == "ExplainCheck":
                calls.append(model)
        self.assertEqual(len(calls), 1)

    def testOffTopicNeverCallsTheModel(self):
        moduleId, unitId, detail, steps = unitFixture(self.client)
        step = stepWithIdeas(steps)
        before = len(self.provider.calls)
        out = self.submit(unitId, step, "bananas are yellow and grow on trees").json()
        self.assertEqual(out["verdict"], "not_yet")
        self.assertTrue(out["offtopic"])
        for model, title in self.provider.calls[before:]:
            self.assertNotEqual(title, "ExplainCheck")

    def testMisconceptionMemoryStillWorks(self):
        moduleId, unitId, detail, steps = unitFixture(self.client)
        step = None
        for s in steps:
            if s.get("concept_id"):
                step = s
                break
        out = self.submit(unitId, step, f"{step['title']}. The agent always gets the reward straight away.").json()
        self.assertTrue(out["wrong"])
        self.assertIs(out["misconception_recorded"], True)

    def testTimeoutSavesTheAnswerAndCountsNothing(self):
        moduleId, unitId, detail, steps = unitFixture(self.client)
        step = stepWithIdeas(steps)
        self.provider.responders["ExplainCheck"] = FixedReply({"verdict": "correct"})
        self.provider.schemaDelays["ExplainCheck"] = 1.0
        text = "In my words: " + "; ".join(step["key_ideas"]) + ". " + step["title"]
        with mock.patch.object(tiny, "explainTimeout", 0.05):
            out = self.submit(unitId, step, text)
        self.assertEqual(out.status_code, 200)
        body = out.json()
        self.assertIs(body["check_pending"], True)
        self.assertIsNone(body["verdict"])
        self.assertIn("Saved", body["feedback"])
        db = database(self.client)
        saved = db.one("SELECT text FROM step_events WHERE kind='explain_pending' AND step_id=?", (step["id"],))
        self.assertEqual(saved["text"], text)
        self.assertIsNone(db.one("SELECT id FROM step_events WHERE kind='explain' AND step_id=?", (step["id"],)))
        again = self.client.get(f"/api/units/{unitId}").json()
        self.assertNotIn(step["id"], again["explain_checks"])
        #nothing counts against the student
        learning = self.client.get(f"/api/modules/{moduleId}/learning").json()
        self.assertEqual(learning["struggles"], [])

    def testTooShortIsRefusedAndNotStored(self):
        moduleId, unitId, detail, steps = unitFixture(self.client)
        out = self.submit(unitId, steps[0], "yes")
        self.assertEqual(out.status_code, 422)

    def testBadBody(self):
        moduleId, unitId, detail, steps = unitFixture(self.client)
        out = self.client.post(f"/api/units/{unitId}/steps/{steps[0]['id']}/explain", json={})
        self.assertEqual(out.status_code, 422)


if __name__ == "__main__":
    unittest.main()


class TestHints(unittest.IsolatedAsyncioTestCase):

    async def testThreeLevelsByRulesWithoutAModel(self):
        router = FakeRouter(["qwen2.5:14b"], fast="qwen2.5:14b")
        body = "The gradient is rise over run. It measures steepness."
        one = await tiny.explainHint(router, "Gradient", body, "it is steep", ["rise", "run"], 1)
        two = await tiny.explainHint(router, "Gradient", body, "it is steep", ["rise", "run"], 2)
        three = await tiny.explainHint(router, "Gradient", body, "it is steep", ["rise", "run"], 9)
        self.assertIn("Gradient", one["hint"])
        self.assertIn("rise, run", two["hint"])
        self.assertEqual(three["level"], 3)
        self.assertIn("rise over run", three["hint"])
        self.assertIsNone(three["model"])

    async def testLightModelWritesTheHint(self):
        seen = {}

        class Light(FakeRouter):
            async def askText(self, task, messages, **kw):
                seen["model"] = kw.get("model")
                seen["system"] = messages[0].content
                return "What happens to y when x goes up by one?"

        out = await tiny.explainHint(Light(["qwen3:1.7b"]), "Gradient", "Rise over run.", "steep", [], 1)
        self.assertEqual(out["model"], "qwen3:1.7b")
        self.assertEqual(seen["model"], "qwen3:1.7b")
        self.assertIn("nudge", seen["system"])
        self.assertEqual(out["hint"], "What happens to y when x goes up by one?")
