#checks that the second batch of tool folders load cleanly and follow the safety rules of the plan
import json
import unittest

from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir

batchTwo = ["anki", "obsidian", "pandoc", "typst", "jupyter", "tesseract", "whisper", "kiwix", "languagetool",
            "lilypond", "rdkit", "rlang", "ffmpeg", "libreoffice"]
needSandbox = ["jupyter", "lilypond", "rlang", "libreoffice"]


class TestBatchTwo(unittest.TestCase):

    def setUp(self):
        self.registry = ToolRegistry(defaultToolsDir, Detector(searchPath=""))
        self.problems = self.registry.load()

    def testEveryToolLoads(self):
        mine = []
        for problem in self.problems:
            if problem.split(":")[0] in batchTwo:
                mine.append(problem)
        self.assertEqual(mine, [])
        for toolId in batchTwo:
            with self.subTest(tool=toolId):
                self.assertIn(toolId, self.registry.tools)

    def testCodeRunningToolsRequireTheSandbox(self):
        for toolId in needSandbox:
            with self.subTest(tool=toolId):
                self.assertEqual(self.registry.tool(toolId)["sandbox"], "required")

    def testEveryToolHasALicenceInstallAndDetect(self):
        for toolId in batchTwo:
            manifest = self.registry.tool(toolId)
            with self.subTest(tool=toolId):
                self.assertTrue(manifest["licence"])
                self.assertTrue(manifest["install"]["mac"])
                detect = manifest["detect"]
                if toolId != "obsidian":
                    self.assertTrue(detect["commands"] or detect["python"])

    def testGuidesAreFullTutorials(self):
        for toolId in batchTwo:
            guide = self.registry.tools[toolId]["guide"]
            with self.subTest(tool=toolId):
                self.assertGreater(len(guide["Overview"]), 200)
                self.assertGreater(len(guide["Mistakes"]), 100)

    def testCodeRunningToolsHaveNoCodeFields(self):
        for toolId in ["jupyter", "lilypond", "rlang"]:
            for card in self.registry.tools[toolId]["cards"].values():
                with self.subTest(template=toolId + "." + card["id"]):
                    names = json.dumps(card["schema"])
                    self.assertNotIn('"code"', names)

    def testTemplateCounts(self):
        counts = {}
        for toolId in batchTwo:
            counts[toolId] = len(self.registry.tools[toolId]["cards"])
        self.assertGreaterEqual(counts["anki"], 10)
        self.assertGreaterEqual(counts["obsidian"], 10)
        for toolId in counts:
            self.assertGreaterEqual(counts[toolId], 2)

    def testCatalogueLinesStayShort(self):
        for toolId in batchTwo:
            manifest = self.registry.tool(toolId)
            self.assertLessEqual(len(manifest["summary"]), 120)


if __name__ == "__main__":
    unittest.main()
