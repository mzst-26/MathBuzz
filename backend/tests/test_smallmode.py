#tests for smallmode, the fake provider answers every micro task and no model is downloaded
import asyncio
import unittest

from learnanything.ai.errors import AIUnavailable
from learnanything.ai.errors import StructuredOutputError
from learnanything.ai.fake import FakeProvider
from learnanything.ai.fake.smallmode import responders
from learnanything.ai.module_checks import checkSection
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.ai.router import Router
from learnanything.ai.smallmode import MicroRunner
from learnanything.ai.smallmode import SmallStats
from learnanything.ai.smallmode import draftSection
from learnanything.ai.smallmode import supports
from learnanything.core.schema import validate

section = {"id": "mean", "kind": "teach", "heading": "The mean is a balance point",
           "focus": "the mean of a small list of numbers", "steps": ["what the mean is", "adding and dividing",
                                                                  "why it balances"]}
concepts = [{"key": "mean", "name": "Mean", "summary": "The sum of the values divided by how many there are."}]
passages = "[p. 3] mean.pdf\nThe mean of 2, 4 and 6 is 4. Add the values and divide by how many there are."


#a router over the fake provider with the smallmode responders added
def makeRouter(extra=None):
    provider = FakeProvider()
    provider.responders.update(responders)
    if extra:
        provider.responders.update(extra)
    return Router(provider, {}), provider


def run(coro):
    return asyncio.run(coro)


class TestSmallDraft(unittest.TestCase):

    def testDraftHasTheNormalShape(self):
        router, provider = makeRouter()
        runner = MicroRunner(router, ["tiny:0.5b"])
        draft = run(draftSection(runner, section, concepts, passages, plan={"wordsPerStep": 60}))
        clean, errors = validate(sectionDraftSchema, draft)
        self.assertEqual(errors, [])
        self.assertEqual(checkSection(clean, "teach"), [])
        self.assertEqual(len(draft["steps"]), 3)
        self.assertTrue(draft["summary"])
        types = []
        for st in draft["steps"]:
            for b in st["blocks"]:
                types.append(b["type"])
        self.assertIn("check", types)
        self.assertIn("worked", types)
        for model, title in provider.calls:
            self.assertEqual(model, "tiny:0.5b")

    def testCheckKeyIsVerifiedAndShuffled(self):
        router, provider = makeRouter()
        runner = MicroRunner(router, ["tiny:0.5b"])
        draft = run(draftSection(runner, section, concepts, passages))
        block = None
        for st in draft["steps"]:
            for b in st["blocks"]:
                if b["type"] == "check":
                    block = b
        self.assertIsNotNone(block)
        self.assertIn("rule you apply", block["options"][block["correct"]])
        self.assertEqual(len(block["options"]), 4)
        self.assertGreaterEqual(runner.stats.votes, 3)

    def testWrongKeyIsRejectedAndDropped(self):
        #the voter always picks a wrong answer so no check survives
        def pickD(request):
            return {"choice": "D"}

        router, provider = makeRouter({"SmallPick": pickD})
        stats = SmallStats()
        runner = MicroRunner(router, ["tiny:0.5b"], None, stats)
        with self.assertRaises(StructuredOutputError):
            run(draftSection(runner, section, concepts, passages))
        self.assertGreater(stats.rejected, 0)

    def testFallbackOnlyForTheFailingPart(self):
        calls = []

        router, provider = makeRouter()
        original = provider.chat

        #the tiny model cannot write a valid question, the larger one can
        async def chat(model, messages, opts):
            calls.append((model, (opts.schema or {}).get("title")))
            if model == "tiny:0.5b" and (opts.schema or {}).get("title") == "SmallQuestion":
                return "not json at all"
            return await original(model, messages, opts)

        provider.chat = chat
        stats = SmallStats()
        runner = MicroRunner(router, ["tiny:0.5b"], ["big:7b"], stats)
        draft = run(draftSection(runner, section, concepts, passages))
        self.assertEqual(len(draft["steps"]), 3)
        bigTitles = set()
        for model, title in calls:
            if model == "big:7b":
                bigTitles.add(title)
        self.assertIn("SmallQuestion", bigTitles)
        self.assertNotIn("SmallText", bigTitles)
        self.assertIn("question", stats.fallbacks)

    def testWorkedResultIsComputedByCode(self):
        def worked(request):
            return {"text": "We take 3 and 5 and 7 and find 3 + 5 + 7 = 99 as the total.", "expr": "3 + 5 + 7"}

        router, provider = makeRouter({"SmallWorked": worked})
        runner = MicroRunner(router, ["tiny:0.5b"])
        draft = run(draftSection(runner, section, concepts, passages))
        for st in draft["steps"]:
            for b in st["blocks"]:
                if b["type"] == "worked":
                    self.assertEqual(b["result"], "15")
                    self.assertIn("**15**", b["text"])

    def testCodeSectionIsNotSupported(self):
        self.assertFalse(supports("code"))
        router, provider = makeRouter()
        runner = MicroRunner(router, ["tiny:0.5b"])
        with self.assertRaises(AIUnavailable):
            run(draftSection(runner, {"id": "c", "kind": "code", "heading": "Code"}, concepts, passages))

    def testStrayNumbersAreSentBack(self):
        seen = []

        def text(request):
            seen.append(request["user"])
            if len(seen) == 1:
                return {"text": "The mean of the list is 4821.37 which is far more than any single value in it at "
                                "all, and this sentence is long enough to count as an explanation of the mean."}
            return {"text": "The mean is the sum of the values divided by how many values there are, a balance "
                            "point of the list. Add them and divide, as in the sources given here."}

        router, provider = makeRouter({"SmallText": text})
        runner = MicroRunner(router, ["tiny:0.5b"])
        run(draftSection(runner, section, concepts, passages, plan={"wordsPerStep": 40}))
        found = False
        for s in seen:
            if "not in the sources" in s:
                found = True
        self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()
