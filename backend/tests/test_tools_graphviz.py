#tests for the graphviz integration, dot built from json by our code and a real run when dot is installed
import shutil
import unittest

from testing import tempFolder
from toolfixtures import Holder

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir
from learnanything.tools.runner import ToolRunner


#the registry with only the shipped tools
def shippedRegistry(searchPath=""):
    registry = ToolRegistry(defaultToolsDir, Detector(searchPath=searchPath))
    registry.load()
    return registry


class TestGraphvizDot(unittest.TestCase):

    def setUp(self):
        self.registry = shippedRegistry()
        self.module = self.registry.runModule("graphviz")

    def call(self, templateId):
        return {"id": "draw", "tool": "graphviz", "template": templateId}

    def testEveryExampleBuildsDot(self):
        for card in self.registry.templatesFor("graphviz", "draw"):
            with self.subTest(template=card["id"]):
                call = self.call(card["id"])
                self.assertEqual(self.module.check(call, card["example"]), [])
                text = self.module.dotText(call, card["example"])
                self.assertTrue(text.startswith("digraph") or text.startswith("graph"))
                self.assertIn("}", text)

    def testLabelsCannotBreakOut(self):
        params = {"nodes": [{"id": "a", "label": "x"}, {"id": "b", "label": "y"}],
                  "edges": [{"from": "a", "to": "b", "label": "z"}], "layout": "dot"}
        text = self.module.dotText(self.call("conceptMap"), params)
        self.assertNotIn("image", text)
        quoted = self.module.renderDot({"directed": True, "engine": "dot", "graph": {"image": "/etc/passwd"},
                                     "node": {}, "edge": {}, "nodes": [{"id": 'a"];x[', "attrs":
                                                                         {"label": 'q"}', "shapefile": "/x"}}],
                                     "edges": [], "clusters": []})
        self.assertNotIn("/etc/passwd", quoted)
        self.assertNotIn("shapefile", quoted)
        self.assertIn('"a\\"];x["', quoted)

    def testUnknownReferencesAreProblems(self):
        params = {"nodes": [{"id": "a", "label": "x"}, {"id": "a", "label": "y"}],
                  "edges": [{"from": "a", "to": "zz"}]}
        problems = self.module.check(self.call("conceptMap"), params)
        self.assertEqual(len(problems), 2)


@unittest.skipUnless(shutil.which("dot"), "graphviz is not installed")
class TestGraphvizRealRun(unittest.IsolatedAsyncioTestCase):

    async def testConceptMapRendersSvgAndPng(self):
        folder = tempFolder(self)
        registry = shippedRegistry(None)
        await registry.detect()
        self.assertTrue(registry.installed("graphviz"))
        runner = ToolRunner(registry, ArtifactStore(folder / "artifacts"), Holder(), activity=Activity())
        runner.timeouts["fast"] = 15
        card = registry.template("graphviz", "conceptMap")
        job = await runner.submit("graphviz", "draw", "conceptMap", card["example"], wait=True)
        await runner.stop()
        self.assertEqual(job["status"], "done", job.get("error"))
        names = []
        for item in job["artifact"]["files"]:
            names.append(item["name"])
        self.assertIn("diagram.svg", names)
        self.assertIn("diagram.png", names)
        svg = runner.store.filePath(job["artifact"]["hash"], "diagram.svg").read_text()
        self.assertIn("<svg", svg)
        self.assertIn(card["example"]["nodes"][0]["label"], svg)


if __name__ == "__main__":
    unittest.main()
