#tests for the blender and octave integrations with fake commands, blender scenes run against a stub bpy
import unittest

from testing import tempFolder
from toolfixtures import FakeSandbox
from toolfixtures import Holder
from toolfixtures import writeFakeTools

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir
from learnanything.tools.runner import ToolRunner


class FakeToolsCase(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        folder = tempFolder(self)
        binDir = folder / "bin"
        binDir.mkdir()
        writeFakeTools(binDir)
        self.registry = ToolRegistry(defaultToolsDir, Detector(searchPath=str(binDir)))
        self.registry.load()
        await self.registry.detect()
        self.sandbox = FakeSandbox()
        self.runner = ToolRunner(self.registry, ArtifactStore(folder / "artifacts"), Holder(self.sandbox),
                                 activity=Activity())

    async def asyncTearDown(self):
        await self.runner.stop()

    def fileNames(self, job):
        names = []
        for item in job["artifact"]["files"]:
            names.append(item["name"])
        return names


class TestBlender(FakeToolsCase):

    async def testDetectedWithVersion(self):
        self.assertEqual(self.registry.status("blender")["version"], "5.3.0")

    async def testEverySceneRunsAndGivesStillAndModel(self):
        for card in self.registry.templatesFor("blender", "model"):
            with self.subTest(template=card["id"]):
                job = await self.runner.submit("blender", "model", card["id"], card["example"], wait=True)
                self.assertEqual(job["status"], "done", job.get("error"))
                self.assertEqual(self.fileNames(job), ["still.png", "model.glb"])

    async def testUserFoldersAreEmptyAndPrivate(self):
        module = self.registry.runModule("blender")
        call = {"templateFile": "/t/molecule.py", "templatesDir": "/t", "quality": "final"}
        argv = module.buildCommand(call, {}, "/w")
        self.assertEqual(argv[-1], "final")
        self.assertIn("--factory-startup", argv)
        self.assertIn("--offline-mode", argv)
        folder = tempFolder(self)
        found = module.env(call, str(folder))
        self.assertTrue(found["BLENDER_USER_SCRIPTS"].startswith(str(folder)))

    async def testMoleculeBondsAreChecked(self):
        module = self.registry.runModule("blender")
        params = {"preset": "none", "atoms": [{"element": "O", "x": 0, "y": 0, "z": 0}], "bonds": [[0, 3]],
                  "labels": False}
        self.assertNotEqual(module.check({"template": "molecule"}, params), [])
        params["bonds"] = []
        self.assertEqual(module.check({"template": "molecule"}, params), [])


class TestOctave(FakeToolsCase):

    async def testEveryTemplateRunsInTheSandbox(self):
        manifest = self.registry.tool("octave")
        for action in manifest["actions"]:
            for card in self.registry.templatesFor("octave", action["id"]):
                with self.subTest(template=card["id"]):
                    job = await self.runner.submit("octave", action["id"], card["id"], card["example"], wait=True)
                    self.assertEqual(job["status"], "done", job.get("error"))
                    self.assertIn("figure1.png", self.fileNames(job))
                    self.assertIn("template " + card["id"], job["artifact"]["result"]["output"])
        self.assertGreaterEqual(len(self.sandbox.calls), 12)

    async def testWithoutTheSandboxHookOctaveIsRefused(self):
        self.runner.holder = Holder(FakeSandbox(wraps=False))
        card = self.registry.template("octave", "studentCode")
        job = await self.runner.submit("octave", "run", "studentCode", card["example"], wait=True)
        self.assertEqual(job["status"], "rejected")
        self.assertEqual(job["httpStatus"], 409)
        self.assertIn("sandbox", job["error"])

    async def testStudentErrorComesBack(self):
        job = await self.runner.submit("octave", "run", "studentCode", {"code": "error('boom')"}, wait=True)
        self.assertEqual(job["status"], "failed")
        self.assertIn("error", job["error"])

    async def testDangerousCallsAreRefusedFirst(self):
        for code in ("system('ls')", "x = 1;\n!ls", "urlread('http://x')", "pkg install -forge io"):
            with self.subTest(code=code):
                job = await self.runner.submit("octave", "run", "studentCode", {"code": code}, wait=True)
                self.assertEqual(job["httpStatus"], 422)

    async def testEvalHoldsOnlyOurPaths(self):
        module = self.registry.runModule("octave")
        call = {"templatesDir": "/t'x", "template": "kmeansDemo"}
        argv = module.buildCommand(call, {"code": "evil"}, "/w")
        self.assertIn("cd('/w')", argv[-1])
        self.assertIn("addpath('/t''x')", argv[-1])
        self.assertNotIn("evil", argv[-1])

    async def testCovarianceMustBeValid(self):
        module = self.registry.runModule("octave")
        params = {"means": [[0, 0], [1, 1]], "covs": [[1, 2, 2, 1], [1, 0, 0, 1]], "n": 10, "seed": 1}
        self.assertNotEqual(module.check({"template": "gaussianData2d"}, params), [])


if __name__ == "__main__":
    unittest.main()
