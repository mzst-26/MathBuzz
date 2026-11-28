#tests for picking a tool by rules or one model call, and for filling params with one repair round
import json
import unittest

from testing import tempFolder
from toolfixtures import makeBinFolder
from toolfixtures import makeToolsFolder

from learnanything.ai.fake import FakeProvider
from learnanything.ai.router import Router
from learnanything.tools.detect import Detector
from learnanything.tools.fakes import responders
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.router import ToolRouter
from learnanything.tools.router import words


#copy the fake tool under another id with other keywords
def cloneTool(toolsDir, newId, keywords, actionKeywords):
    source = toolsDir / "fakedraw"
    target = toolsDir / newId
    target.mkdir()
    for name in ("guide.md", "run.py"):
        (target / name).write_text((source / name).read_text())
    (target / "templates").mkdir()
    for path in (source / "templates").iterdir():
        (target / "templates" / path.name).write_text(path.read_text())
    manifest = json.loads((source / "tool.json").read_text())
    manifest["id"] = newId
    manifest["name"] = newId
    manifest["keywords"] = keywords
    manifest["actions"][0]["keywords"] = actionKeywords
    (target / "tool.json").write_text(json.dumps(manifest))


#the model calls a provider got for one schema title
def callsFor(provider, title):
    found = []
    for model, called in provider.calls:
        if called == title:
            found.append(model)
    return found


class RouterCase(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        folder = tempFolder(self)
        self.toolsDir = makeToolsFolder(folder)
        cloneTool(self.toolsDir, "fakeplot", ["graph", "plot", "curve"], ["plot", "graph"])
        binDir = makeBinFolder(folder)
        self.registry = ToolRegistry(self.toolsDir, Detector(searchPath=str(binDir)))
        self.registry.load()
        await self.registry.detect()
        self.provider = FakeProvider()
        for title in responders:
            self.provider.responders[title] = responders[title]
        self.ai = Router(self.provider, {"tutor": "auto", "fast": "auto", "vision": "auto", "embed": "auto"})
        await self.ai.refresh()
        self.router = ToolRouter(self.registry, self.ai)


class TestWords(unittest.TestCase):

    def testWordsAreLowerStemmedAndWithoutStopWords(self):
        self.assertEqual(words("Draw the Circles, please!"), ["draw", "circle"])


class TestPickTool(RouterCase):

    async def testClearKeywordsUseRulesOnly(self):
        pick = await self.router.pickTool("draw a circle shape")
        self.assertEqual(pick["tool"], "fakedraw")
        self.assertEqual(pick["action"], "draw")
        self.assertEqual(pick["by"], "rules")
        self.assertEqual(callsFor(self.provider, "ToolPick"), [])

    async def testNoMatchIsNoneWithoutAModel(self):
        pick = await self.router.pickTool("tell me about the french revolution")
        self.assertIsNone(pick["tool"])
        self.assertEqual(pick["by"], "none")
        self.assertEqual(callsFor(self.provider, "ToolPick"), [])

    async def testProfilePreferenceBreaksATie(self):
        pick = await self.router.pickTool("draw a graph", profile={"tools": ["fakeplot"]})
        self.assertEqual(pick["tool"], "fakeplot")
        self.assertEqual(pick["by"], "rules")

    async def testOutputTypeCounts(self):
        pick = await self.router.pickTool("draw a graph", context={"output": "image", "tools": ["fakeplot"]})
        self.assertEqual(pick["tool"], "fakeplot")

    async def testAmbiguousAsksTheModelOnceThenCaches(self):
        pick = await self.router.pickTool("draw a graph")
        self.assertEqual(pick["by"], "model")
        self.assertIn(pick["tool"], ("fakedraw", "fakeplot"))
        self.assertEqual(len(callsFor(self.provider, "ToolPick")), 1)
        again = await self.router.pickTool("draw a graph")
        self.assertEqual(again["tool"], pick["tool"])
        self.assertEqual(len(callsFor(self.provider, "ToolPick")), 1)

    async def testModelMaySayNone(self):
        self.provider.responders["ToolPick"] = noneReply
        pick = await self.router.pickTool("draw a graph")
        self.assertIsNone(pick["tool"])
        self.assertEqual(pick["by"], "model")

    async def testBrokenModelFallsBackToRules(self):
        self.provider.responders["ToolPick"] = badReply
        pick = await self.router.pickTool("draw a graph")
        self.assertEqual(pick["by"], "rules-fallback")
        self.assertIn(pick["tool"], ("fakedraw", "fakeplot"))

    async def testOnlyInstalledToolsAreCandidates(self):
        self.registry.detector.results["fakedraw"]["installed"] = False
        pick = await self.router.pickTool("draw a circle shape")
        self.assertNotEqual(pick["tool"], "fakedraw")


#a pick reply that chooses nothing
def noneReply(request):
    return {"choice": "none"}


#a pick reply that never fits the enum
def badReply(request):
    return {"choice": "hammer"}


class TestPlanCall(RouterCase):

    async def testTemplatesAreRankedByOverlap(self):
        cards = self.router.rankTemplates("fakedraw", "draw", "a big poster of a shape", {})
        self.assertEqual(cards[0]["id"], "bigShape")

    async def testPlanUsesGuideAndExample(self):
        seen = []

        def reply(request):
            seen.append(request)
            return responders["ToolParams"](request)

        self.provider.responders["ToolParams"] = reply
        plan = await self.router.planCall("fakedraw", "draw", "a big poster circle")
        self.assertEqual(plan["tool"], "fakedraw")
        self.assertIn(plan["template"], ("shapeCard", "bigShape"))
        self.assertEqual(plan["params"], {"shape": "circle", "size": 2})
        system = seen[0]["system"]
        self.assertIn("## Action draw", system)
        self.assertIn("Example params for", system)
        self.assertNotIn("<<<REQUEST", system)
        self.assertIn("<<<REQUEST", seen[0]["user"])

    async def testOneRepairRoundFromValidatorErrors(self):
        replies = [{"template": "bigShape", "params": {"shape": "hexagon"}},
                   {"template": "bigShape", "params": {"shape": "square"}}]
        users = []

        def reply(request):
            users.append(request["user"])
            return replies[len(users) - 1]

        self.provider.responders["ToolParams"] = reply
        plan = await self.router.planCall("fakedraw", "draw", "a shape")
        self.assertEqual(plan["params"], {"shape": "square", "size": 3})
        self.assertEqual(len(users), 2)
        self.assertIn("hexagon", users[1])

    async def testSemanticCheckAlsoRepairs(self):
        replies = [{"template": "shapeCard", "params": {"shape": "circle", "size": 7}},
                   {"template": "shapeCard", "params": {"shape": "circle", "size": 4}}]
        count = []

        def reply(request):
            count.append(1)
            return replies[len(count) - 1]

        self.provider.responders["ToolParams"] = reply
        plan = await self.router.planCall("fakedraw", "draw", "a shape")
        self.assertEqual(plan["params"]["size"], 4)

    async def testPlanIsCached(self):
        await self.router.planCall("fakedraw", "draw", "a circle")
        await self.router.planCall("fakedraw", "draw", "a circle")
        self.assertEqual(len(callsFor(self.provider, "ToolParams")), 1)

    async def testUnknownActionGivesAnError(self):
        plan = await self.router.planCall("fakedraw", "nope", "x")
        self.assertIn("error", plan)

    async def testModelFailureGivesAnError(self):
        self.provider.responders["ToolParams"] = brokenParams
        plan = await self.router.planCall("fakedraw", "draw", "a shape")
        self.assertIn("error", plan)


#params that never fit
def brokenParams(request):
    return {"template": "nope", "params": {}}


if __name__ == "__main__":
    unittest.main()
