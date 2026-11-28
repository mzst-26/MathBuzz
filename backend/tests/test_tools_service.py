#tests for the tool service facade used by the tutor, creator, generator and improver
import unittest

from testing import tempFolder
from toolfixtures import Holder
from toolfixtures import makeBinFolder
from toolfixtures import makeToolsFolder

from learnanything.ai.fake import FakeProvider
from learnanything.ai.router import Router
from learnanything.tools.fakes import responders
from learnanything.tools.service import ToolService
from learnanything.tools.service import toolService


class AppLike:

    def __init__(self, settings, router):
        self.settings = settings
        self.router = router
        self.sandbox = None


class SettingsLike:

    def __init__(self, dataDir):
        self.dataDir = dataDir


class TestToolService(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        folder = tempFolder(self)
        toolsDir = makeToolsFolder(folder)
        binDir = makeBinFolder(folder)
        provider = FakeProvider()
        for title in responders:
            provider.responders[title] = responders[title]
        self.ai = Router(provider, {"tutor": "auto", "fast": "auto", "vision": "auto", "embed": "auto"})
        await self.ai.refresh()
        self.folder = folder
        self.service = ToolService(folder / "data", self.ai, Holder(), toolsDir=toolsDir, searchPath=str(binDir))

    async def asyncTearDown(self):
        await self.service.stop()

    async def testCatalogueAndInfo(self):
        line = await self.service.catalogueLine()
        self.assertIn("fakedraw", line)
        info = await self.service.info()
        self.assertEqual(info["tools"][0]["id"], "fakedraw")
        self.assertFalse(info["sandbox"]["toolHook"])

    async def testSuggestPicksAndPlans(self):
        out = await self.service.suggest("draw a circle shape")
        self.assertEqual(out["pick"]["tool"], "fakedraw")
        self.assertEqual(out["plan"]["params"]["shape"], "circle")

    async def testSuggestWithNoToolHasNoPlan(self):
        out = await self.service.suggest("tell me a story about kings")
        self.assertIsNone(out["plan"])

    async def testMakeVisualGivesTheBlockContract(self):
        block = await self.service.makeVisual("draw a circle shape")
        self.assertEqual(block["kind"], "artifact")
        self.assertEqual(block["tool"], "fakedraw")
        self.assertEqual(block["action"], "draw")
        self.assertIn(block["template"], ("shapeCard", "bigShape"))
        self.assertEqual(block["params"], {"shape": "circle", "size": 2})
        self.assertEqual(len(block["artifact"]["hash"]), 64)
        self.assertIn("shape.svg", block["artifact"]["files"])

    async def testToolServiceIsMadeOncePerContext(self):
        ctx = AppLike(SettingsLike(self.folder / "data2"), self.ai)
        first = toolService(ctx)
        self.assertIs(toolService(ctx), first)
        self.assertIs(ctx.tools, first)


if __name__ == "__main__":
    unittest.main()
