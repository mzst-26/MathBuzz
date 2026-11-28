#tests for the tool runner, validation, cache, timeouts, caps, the sandbox rule and the job lanes
import asyncio
import os
import unittest
from unittest import mock

from testing import tempFolder
from toolfixtures import FakeSandbox
from toolfixtures import Holder
from toolfixtures import makeBinFolder
from toolfixtures import makeToolsFolder

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.runner import ToolRunner


class RunnerCase(unittest.IsolatedAsyncioTestCase):
    cost = "fast"
    sandbox = "none"

    async def asyncSetUp(self):
        self.folder = tempFolder(self)
        toolsDir = makeToolsFolder(self.folder, cost=self.cost, sandbox=self.sandbox)
        self.binDir = makeBinFolder(self.folder)
        self.registry = ToolRegistry(toolsDir, Detector(searchPath=str(self.binDir)))
        self.registry.load()
        await self.registry.detect()
        self.store = ArtifactStore(self.folder / "artifacts")
        self.activity = Activity()
        self.holder = Holder()
        self.runner = ToolRunner(self.registry, self.store, self.holder, activity=self.activity,
                                 workRoot=self.folder / "work")

    async def asyncTearDown(self):
        await self.runner.stop()

    async def submit(self, params, template="shapeCard", wait=True, quality="preview"):
        return await self.runner.submit("fakedraw", "draw", template, params, quality=quality, wait=wait)


class TestFastRuns(RunnerCase):

    async def testRunMakesAnArtifact(self):
        with mock.patch.dict(os.environ, {"HTTPS_PROXY": "http://proxy.example:1"}):
            job = await self.submit({"shape": "circle"})
        self.assertEqual(job["status"], "done", job.get("error"))
        artifact = job["artifact"]
        names = []
        for item in artifact["files"]:
            names.append(item["name"])
        self.assertEqual(names, ["result.json", "shape.svg"])
        self.assertEqual(artifact["result"]["shape"], "circle")
        #the tool gets its own home in the work folder and no proxy settings
        self.assertIn("la-tool-", artifact["result"]["home"])
        self.assertEqual(artifact["result"]["proxy"], "")
        path = self.store.filePath(artifact["hash"], "shape.svg")
        self.assertIn("circle", path.read_text())
        self.assertFalse(job["cached"])

    async def testDefaultsAreFilledBeforeTheKey(self):
        first = await self.submit({"shape": "circle"})
        second = await self.submit({"shape": "circle", "size": 3})
        self.assertEqual(first["artifact"]["hash"], second["artifact"]["hash"])
        self.assertTrue(second["cached"])

    async def testWorkFoldersAreRemoved(self):
        await self.submit({"shape": "square"})
        left = os.listdir(self.folder / "work")
        self.assertEqual(left, [])

    async def testInvalidParamsAreRejected(self):
        job = await self.submit({"shape": "hexagon"})
        self.assertEqual(job["status"], "rejected")
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("shape", job["error"])

    async def testSemanticCheckRejects(self):
        job = await self.submit({"shape": "circle", "size": 7})
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("size 7", job["error"])

    async def testUnknownNamesAre404(self):
        cases = [("nope", "draw", "shapeCard"), ("fakedraw", "nope", "shapeCard"), ("fakedraw", "draw", "nope")]
        for toolId, actionId, templateId in cases:
            with self.subTest(case=(toolId, actionId, templateId)):
                job = await self.runner.submit(toolId, actionId, templateId, {"shape": "circle"}, wait=True)
                self.assertEqual(job["httpStatus"], 404)

    async def testTemplateNeededWhenTheActionHasSeveral(self):
        job = await self.runner.submit("fakedraw", "draw", None, {"shape": "circle"}, wait=True)
        self.assertEqual(job["httpStatus"], 422)
        self.assertIn("template", job["error"])

    async def testNotInstalledIs409WithInstallHint(self):
        registry = ToolRegistry(self.registry.toolsDir, Detector(searchPath=str(self.folder)))
        registry.load()
        await registry.detect()
        runner = ToolRunner(registry, self.store, self.holder, activity=self.activity)
        job = await runner.submit("fakedraw", "draw", "shapeCard", {"shape": "circle"}, wait=True)
        self.assertEqual(job["httpStatus"], 409)
        self.assertIn("brew install fakedraw", job["error"])

    async def testFailedProcessShowsTheErrorLine(self):
        job = await self.submit({"shape": "circle", "size": 6})
        self.assertEqual(job["status"], "failed")
        self.assertIn("Error: the shape broke", job["error"])

    async def testTimeoutStopsTheProcess(self):
        self.runner.timeouts["fast"] = 0.5
        job = await self.submit({"shape": "circle", "size": 8})
        self.assertEqual(job["status"], "failed")
        self.assertIn("longer than", job["error"])

    async def testBigOutputIsCut(self):
        self.runner.outputCap = 1000
        job = await self.submit({"shape": "circle", "size": 5})
        self.assertEqual(job["status"], "done", job.get("error"))
        self.assertLess(len(job["artifact"].get("log", "")), 3000)

    async def testBuildCommandRefusal(self):
        job = await self.submit({"shape": "square", "size": 9})
        self.assertEqual(job["status"], "failed")
        self.assertIn("could not be prepared", job["error"])

    async def testJobsCanBeReadBack(self):
        job = await self.submit({"shape": "circle"})
        again = self.runner.job(job["id"])
        self.assertEqual(again["status"], "done")
        self.assertIsNone(self.runner.job("missing"))


class TestSandboxRule(RunnerCase):
    sandbox = "required"

    async def testNoSandboxRefuses(self):
        job = await self.submit({"shape": "circle"})
        self.assertEqual(job["httpStatus"], 409)
        self.assertIn("sandbox", job["error"])

    async def testSandboxNotReadyRefuses(self):
        self.holder.sandbox = FakeSandbox(ok=False)
        job = await self.submit({"shape": "circle"})
        self.assertEqual(job["httpStatus"], 409)

    async def testSandboxWithoutTheHookRefuses(self):
        self.holder.sandbox = FakeSandbox(ok=True, wraps=False)
        job = await self.submit({"shape": "circle"})
        self.assertEqual(job["httpStatus"], 409)
        self.assertIn("wrapCommand", job["error"])

    async def testSandboxWrapsTheCommand(self):
        sandbox = FakeSandbox()
        self.holder.sandbox = sandbox
        job = await self.submit({"shape": "circle"})
        self.assertEqual(job["status"], "done", job.get("error"))
        self.assertEqual(len(sandbox.calls), 1)
        call = sandbox.calls[0]
        self.assertIn("la-tool-", call["workDir"])
        self.assertTrue(call["argv"][0].endswith("fakedraw"))
        self.assertIn(str(self.registry.folder("fakedraw")), call["readRoots"])
        self.assertEqual(call["env"]["LANG"], "C.UTF-8")


class TestSlowLane(RunnerCase):
    cost = "slow"

    async def testSlowJobIsQueuedAndFinishes(self):
        job = await self.submit({"shape": "circle"}, wait=False)
        self.assertIn(job["status"], ("queued", "running"))
        done = await self.runner.waitJob(job["id"], 20)
        self.assertEqual(done["status"], "done", done.get("error"))

    async def testSlowJobWaitsForModelWork(self):
        self.activity.begin("ai")
        job = await self.submit({"shape": "circle"}, wait=False)
        await asyncio.sleep(0.4)
        self.assertEqual(self.runner.job(job["id"])["status"], "queued")
        self.activity.end("ai")
        done = await self.runner.waitJob(job["id"], 20)
        self.assertEqual(done["status"], "done", done.get("error"))

    async def testOneSlowJobAtATime(self):
        first = await self.submit({"shape": "circle"}, wait=False)
        second = await self.submit({"shape": "square"}, wait=False)
        one = await self.runner.waitJob(first["id"], 20)
        two = await self.runner.waitJob(second["id"], 20)
        self.assertEqual(two["status"], "done")
        self.assertGreaterEqual(two["startedAt"], one["finishedAt"])


class TestMediumLane(RunnerCase):
    cost = "medium"

    async def testMediumJobRunsInTheBackground(self):
        job = await self.submit({"shape": "circle"}, wait=False)
        self.assertIn(job["status"], ("queued", "running"))
        done = await self.runner.waitJob(job["id"], 20)
        self.assertEqual(done["status"], "done", done.get("error"))
        self.assertEqual(done["cost"], "medium")


if __name__ == "__main__":
    unittest.main()
