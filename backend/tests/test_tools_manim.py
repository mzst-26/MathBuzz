#tests for the manim integration with a fake manim command that runs each scene against a stub module
import unittest

from testing import tempFolder
from toolfixtures import Holder
from toolfixtures import writeFakeTools

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir
from learnanything.tools.runner import ToolRunner


class TestManim(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        folder = tempFolder(self)
        binDir = folder / "bin"
        binDir.mkdir()
        writeFakeTools(binDir)
        self.registry = ToolRegistry(defaultToolsDir, Detector(searchPath=str(binDir)))
        self.registry.load()
        await self.registry.detect()
        self.runner = ToolRunner(self.registry, ArtifactStore(folder / "artifacts"), Holder(), activity=Activity())
        self.module = self.registry.runModule("manim")

    async def asyncTearDown(self):
        await self.runner.stop()

    async def testDetectedWithVersion(self):
        self.assertTrue(self.registry.installed("manim"))
        self.assertEqual(self.registry.status("manim")["version"], "0.22.1")

    async def testEverySceneRunsAndMakesAVideo(self):
        for card in self.registry.templatesFor("manim", "animate"):
            with self.subTest(template=card["id"]):
                job = await self.runner.submit("manim", "animate", card["id"], card["example"], wait=True)
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(job["artifact"]["files"][0]["name"], "animation.mp4")
                self.assertEqual(job["cost"], "medium")

    async def testFinalQualityIsSlowAndQueued(self):
        card = self.registry.template("manim", "vectorAddition")
        job = await self.runner.submit("manim", "animate", "vectorAddition", card["example"], quality="final")
        self.assertEqual(job["cost"], "slow")
        self.assertEqual(job["status"], "queued")
        done = await self.runner.waitJob(job["id"], 30)
        self.assertEqual(done["status"], "done", done.get("error"))

    def testCommandHasNoModelText(self):
        call = {"quality": "preview", "templateFile": "/t/x.py", "templatesDir": "/t"}
        argv = self.module.buildCommand(call, {"steps": "anything"}, "/w")
        self.assertEqual(argv[-1], "Main")
        self.assertIn("-ql", argv)
        self.assertNotIn("anything", " ".join(argv))

    def testProbabilitiesMustAddUp(self):
        call = {"template": "probabilityTree"}
        params = {"first": [{"label": "A", "p": 0.5}, {"label": "B", "p": 0.6}],
                  "second": [{"label": "C", "p": [0.5, 0.5]}, {"label": "D", "p": [0.5, 0.5]}], "highlight": [0, 0]}
        self.assertIn("add up", self.module.check(call, params)[0])
        params["first"][1]["p"] = 0.5
        self.assertEqual(self.module.check(call, params), [])
        params["second"][0]["p"] = [0.5]
        self.assertIn("one probability", self.module.check(call, params)[0])

    def testLatexIsAllowListed(self):
        call = {"template": "equationSteps"}
        params = {"steps": [{"tex": "x = 1", "plain": "x = 1"}, {"tex": r"\input{/etc/passwd}", "plain": "x"}]}
        self.assertNotEqual(self.module.check(call, params), [])

    def testWrongAlgebraIsCaught(self):
        call = {"template": "equationSteps"}
        steps = [{"tex": "2x + 3 = 11", "plain": "2x + 3 = 11"}, {"tex": "2x = 9", "plain": "2x = 9"}]
        self.assertIn("does not follow", self.module.check(call, {"steps": steps})[0])
        steps[1] = {"tex": "2x = 8", "plain": "2x = 8"}
        self.assertEqual(self.module.check(call, {"steps": steps}), [])


if __name__ == "__main__":
    unittest.main()
