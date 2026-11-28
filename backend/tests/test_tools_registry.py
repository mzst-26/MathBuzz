#tests for the tool registry, tool.json loading, detection, the catalogue and the guide parts
import json
import unittest

from testing import tempFolder
from toolfixtures import makeBinFolder
from toolfixtures import makeToolsFolder

from learnanything.tools.detect import Detector
from learnanything.tools.guide import guideSections
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir


class TestGuideSections(unittest.TestCase):

    def testSplitsOnSecondLevelHeadings(self):
        text = "# T\nintro\n## Overview\nA\n## Action draw\nB\nmore\n## Template x\nC\n## Mistakes\nD\n"
        sections = guideSections(text)
        self.assertEqual(sections["Overview"], "## Overview\nA")
        self.assertEqual(sections["Action draw"], "## Action draw\nB\nmore")
        self.assertEqual(sections["Template x"], "## Template x\nC")
        self.assertEqual(sections["Mistakes"], "## Mistakes\nD")
        self.assertEqual(sections["Title"], "# T\nintro")


class TestRegistry(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        folder = tempFolder(self)
        self.toolsDir = makeToolsFolder(folder, extraTools={"broken": "{not json", "bad": json.dumps({"id": "bad"})})
        self.binDir = makeBinFolder(folder)
        self.registry = ToolRegistry(self.toolsDir, Detector(searchPath=str(self.binDir)))
        self.problems = self.registry.load()

    async def testLoadsGoodToolsAndReportsBrokenOnes(self):
        self.assertIn("fakedraw", self.registry.tools)
        self.assertNotIn("broken", self.registry.tools)
        self.assertNotIn("bad", self.registry.tools)
        joined = " ".join(self.problems)
        self.assertIn("broken", joined)
        self.assertIn("bad", joined)

    async def testActionAndTemplates(self):
        action = self.registry.action("fakedraw", "draw")
        self.assertEqual(action["id"], "draw")
        self.assertIsNone(self.registry.action("fakedraw", "nope"))
        self.assertIsNone(self.registry.action("nope", "draw"))
        cards = self.registry.templatesFor("fakedraw", "draw")
        ids = []
        for card in cards:
            ids.append(card["id"])
        self.assertEqual(ids, ["shapeCard", "bigShape"])
        self.assertEqual(self.registry.template("fakedraw", "bigShape")["id"], "bigShape")

    async def testDetectFindsTheBinaryAndVersion(self):
        await self.registry.detect()
        status = self.registry.status("fakedraw")
        self.assertTrue(status["installed"])
        self.assertEqual(status["version"], "1.2.3")
        self.assertTrue(self.registry.installed("fakedraw"))

    async def testMissingBinaryMeansNotInstalled(self):
        registry = ToolRegistry(self.toolsDir, Detector(searchPath=str(self.toolsDir)))
        registry.load()
        await registry.detect()
        status = registry.status("fakedraw")
        self.assertFalse(status["installed"])
        self.assertIn("fakedraw", status["missing"])
        self.assertEqual(registry.catalogueLine({}), "")

    async def testMissingPythonModuleMeansNotInstalled(self):
        folder = tempFolder(self)
        toolsDir = makeToolsFolder(folder, python=[{"module": "notARealModule123"}])
        registry = ToolRegistry(toolsDir, Detector(searchPath=str(self.binDir)))
        registry.load()
        await registry.detect()
        self.assertFalse(registry.installed("fakedraw"))
        self.assertIn("notARealModule123", registry.status("fakedraw")["missing"])

    async def testDetectionIsCachedUntilRefresh(self):
        await self.registry.detect()
        first = self.registry.status("fakedraw")["checkedAt"]
        await self.registry.detect()
        self.assertEqual(self.registry.status("fakedraw")["checkedAt"], first)
        await self.registry.detect(refresh=True)
        self.assertGreaterEqual(self.registry.status("fakedraw")["checkedAt"], first)

    async def testCatalogueLineIsShort(self):
        await self.registry.detect()
        text = self.registry.catalogueLine({})
        lines = text.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("fakedraw"))
        self.assertLessEqual(len(lines[0].split()), 15)
        self.assertIn("draw", lines[0])

    async def testCatalogueLineFollowsContextTools(self):
        await self.registry.detect()
        self.assertEqual(self.registry.catalogueLine({"tools": ["sympy"]}), "")
        self.assertNotEqual(self.registry.catalogueLine({"tools": ["fakedraw"]}), "")

    async def testToolGuideOnlyHasTheParts(self):
        text = self.registry.toolGuide("fakedraw", "draw", ["bigShape"])
        self.assertIn("## Overview", text)
        self.assertIn("## Action draw", text)
        self.assertIn("## Template bigShape", text)
        self.assertNotIn("## Template shapeCard", text)
        self.assertIn("## Mistakes", text)
        self.assertIn("Example params for bigShape", text)
        self.assertEqual(self.registry.toolGuide("nope", "draw", []), "")

    async def testToolInfoForTheUi(self):
        await self.registry.detect()
        info = self.registry.toolInfo()
        self.assertEqual(len(info), 1)
        item = info[0]
        self.assertEqual(item["id"], "fakedraw")
        self.assertTrue(item["installed"])
        self.assertEqual(item["version"], "1.2.3")
        self.assertEqual(item["licence"], "MIT")
        self.assertEqual(item["install"]["mac"], "brew install fakedraw")
        self.assertIn("circle", item["adds"])
        self.assertEqual(item["actions"][0]["templates"], ["shapeCard", "bigShape"])

    async def testRunModuleLoads(self):
        module = self.registry.runModule("fakedraw")
        self.assertTrue(callable(module.buildCommand))
        self.assertTrue(callable(module.collect))


class TestRealTools(unittest.TestCase):

    def testEveryShippedToolLoadsCleanly(self):
        registry = ToolRegistry(defaultToolsDir, Detector(searchPath=""))
        problems = registry.load()
        self.assertEqual(problems, [])
        for toolId in ("sympy", "graphviz", "manim", "blender", "octave"):
            with self.subTest(tool=toolId):
                self.assertIn(toolId, registry.tools)

    def testRenderingToolsHaveTenTemplates(self):
        registry = ToolRegistry(defaultToolsDir, Detector(searchPath=""))
        registry.load()
        for toolId in ("sympy", "graphviz", "manim", "blender", "octave"):
            with self.subTest(tool=toolId):
                self.assertGreaterEqual(len(registry.tools[toolId]["cards"]), 10)


if __name__ == "__main__":
    unittest.main()
