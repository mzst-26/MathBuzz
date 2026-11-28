#tests for the jupyter integration, notebooks really run with nbclient and an ipykernel when they are installed
import unittest

from toolfixtures_more import ToolCase
from toolfixtures_more import hasModule

ready = hasModule("nbclient") and hasModule("ipykernel") and hasModule("matplotlib")


@unittest.skipUnless(ready, "nbclient, ipykernel and matplotlib are not installed")
class TestJupyter(ToolCase):

    async def testEveryTemplateRunsAndMakesFigures(self):
        self.runner.timeouts["medium"] = 120
        for card in self.registry.templatesFor("jupyter", "run"):
            with self.subTest(template=card["id"]):
                job = await self.call("jupyter", "run", card["id"], card["example"])
                self.assertEqual(job["status"], "done", job.get("error"))
                names = self.fileNames(job)
                self.assertIn("notebook.ipynb", names)
                self.assertIn("figure1.png", names)
                self.assertTrue(self.artifactFile(job, "figure1.png").read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(len(self.sandbox.calls), 4)

    async def testOutputIsSeededAndReal(self):
        self.runner.timeouts["medium"] = 120
        params = {"n": 100, "mean": 10, "sd": 2, "bins": 10, "seed": 5}
        job = await self.call("jupyter", "run", "dataExploration", params)
        first = job["artifact"]["result"]["cells"][1]["output"]
        self.assertIn("n = 100 mean =", first)
        params["seed"] = 5
        again = await self.call("jupyter", "run", "dataExploration", params)
        self.assertTrue(again["cached"])

    async def testRangeMustBeOrdered(self):
        job = await self.call("jupyter", "run", "plotFunction", {"function": "sin", "xMin": 3, "xMax": 3})
        self.assertEqual(job["httpStatus"], 422)

    async def testWithoutTheSandboxHookNothingRuns(self):
        self.runner.holder.sandbox.wrapCommand = None
        job = await self.call("jupyter", "run", "plotFunction", self.example("jupyter", "plotFunction"))
        self.assertEqual(job["httpStatus"], 409)

    async def testNoCodeFieldsExist(self):
        for card in self.registry.templatesFor("jupyter", "run"):
            for name in card["schema"]["properties"]:
                self.assertNotIn(name.lower(), ("code", "source", "cell"))


if __name__ == "__main__":
    unittest.main()
