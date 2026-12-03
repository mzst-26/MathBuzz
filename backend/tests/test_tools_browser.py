#tests for browser tools in the framework, detection by vendored bundle, skeleton filling and the spec artefact
import json
import unittest
from unittest import mock

from browserfixtures import makeBrowserToolsFolder
from browserfixtures import makeBuiltWebFolder
from browserfixtures import makeWebFolder
from testing import tempFolder
from toolfixtures import Holder

from mathbuzz.core.coord import Activity
from mathbuzz.tools import execute
from mathbuzz.tools.artifacts import ArtifactStore
from mathbuzz.tools.browser import fillSkeleton
from mathbuzz.tools.browser import skeletonParams
from mathbuzz.tools.browser import skeletonProblems
from mathbuzz.tools.detect import Detector
from mathbuzz.tools.registry import ToolRegistry
from mathbuzz.tools.runner import ToolRunner


class TestSkeletons(unittest.TestCase):

    def testSlotsAreReplacedByValuesNeverByText(self):
        skeleton = {"kind": "k", "a": {"$param": "x"}, "b": [{"$param": "y"}, "{{x}}"], "c": {"$param": "z",
                                                                                           "default": 5}}
        params = {"x": "<b>hi</b>", "y": [1, 2]}
        spec = fillSkeleton(skeleton, params)
        self.assertEqual(spec, {"kind": "k", "a": "<b>hi</b>", "b": [[1, 2], "{{x}}"], "c": 5})
        spec["b"][0].append(3)
        self.assertEqual(params["y"], [1, 2])

    def testAnObjectWithOtherKeysIsNotASlot(self):
        skeleton = {"kind": "k", "a": {"$param": "x", "colour": "red"}}
        self.assertEqual(fillSkeleton(skeleton, {"x": 1}), skeleton)
        self.assertEqual(skeletonParams(skeleton), [])

    def testProblemsNameUnknownParamsAndAMissingKind(self):
        schema = {"type": "object", "properties": {"x": {"type": "number"}}}
        problems = skeletonProblems({"a": {"$param": "x"}, "b": {"$param": "nope"}}, schema, "t")
        self.assertEqual(len(problems), 2)
        self.assertIn("no kind", problems[0])
        self.assertIn("nope", problems[1])


class BrowserCase(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.folder = tempFolder(self)
        self.webDir = makeWebFolder(self.folder)
        self.toolsDir = makeBrowserToolsFolder(self.folder)
        self.registry = ToolRegistry(self.toolsDir, Detector(searchPath="", webDir=self.webDir))
        self.problems = self.registry.load()
        await self.registry.detect()
        self.store = ArtifactStore(self.folder / "artifacts")
        self.runner = ToolRunner(self.registry, self.store, Holder(), activity=Activity(),
                                 workRoot=self.folder / "work")

    async def asyncTearDown(self):
        await self.runner.stop()


class TestBrowserRegistry(BrowserCase):

    async def testLoadsAndIsInstalledWhenTheBundleExists(self):
        self.assertEqual(self.problems, [])
        self.assertTrue(self.registry.installed("fakechart"))
        self.assertEqual(self.registry.status("fakechart")["version"], "4.5.6")
        self.assertIn("fakechart", self.registry.catalogueLine())
        info = self.registry.toolInfo()[0]
        self.assertEqual(info["runsIn"], "browser")
        self.assertTrue(info["installed"])

    async def testNotInstalledWhenTheBundleIsMissing(self):
        registry = ToolRegistry(self.toolsDir, Detector(searchPath="", webDir=self.folder / "empty"))
        registry.load()
        await registry.detect()
        self.assertFalse(registry.installed("fakechart"))
        self.assertEqual(registry.status("fakechart")["missing"], ["node_modules/fakechart/dist/fakechart.js"])
        job = await ToolRunner(registry, self.store, Holder()).submit("fakechart", "chart", "bars",
                                                                      {"values": [1]})
        self.assertEqual(job["status"], "rejected")
        self.assertEqual(job["httpStatus"], 409)

    async def testInstalledFromThePrebuiltInterfaceWithoutNodeModules(self):
        webDir = makeBuiltWebFolder(self.folder / "release")
        toolsDir = makeBrowserToolsFolder(self.folder / "built", built="fakechart")
        registry = ToolRegistry(toolsDir, Detector(searchPath="", webDir=webDir))
        self.assertEqual(registry.load(), [])
        await registry.detect()
        self.assertTrue(registry.installed("fakechart"), registry.status("fakechart")["missing"])
        self.assertEqual(registry.status("fakechart")["version"], "4.5.6")
        job = await ToolRunner(registry, self.store, Holder()).submit("fakechart", "chart", "bars",
                                                                      {"values": [1]})
        self.assertEqual(job["status"], "done", job.get("error"))

    async def testAPrebuiltInterfaceWithoutTheChunkOfTheToolIsNotEnough(self):
        webDir = makeBuiltWebFolder(self.folder / "release", chunk=False)
        toolsDir = makeBrowserToolsFolder(self.folder / "built", built="fakechart")
        registry = ToolRegistry(toolsDir, Detector(searchPath="", webDir=webDir))
        registry.load()
        await registry.detect()
        self.assertFalse(registry.installed("fakechart"))
        self.assertEqual(registry.status("fakechart")["missing"], ["node_modules/fakechart/dist/fakechart.js"])

    async def testABuiltChunkNameCannotBeAPath(self):
        toolsDir = makeBrowserToolsFolder(self.folder / "badchunk", built="../../secret")
        registry = ToolRegistry(toolsDir, Detector(searchPath="", webDir=self.webDir))
        problems = registry.load()
        self.assertNotIn("fakechart", registry.tools)
        self.assertIn("built", " ".join(problems))

    async def testABundlePathCannotLeaveTheWebFolder(self):
        outside = self.folder / "secret.js"
        outside.write_text("x", "utf-8")
        toolsDir = makeBrowserToolsFolder(self.folder / "other", files=["../secret.js"])
        registry = ToolRegistry(toolsDir, Detector(searchPath="", webDir=self.webDir))
        registry.load()
        await registry.detect()
        self.assertFalse(registry.installed("fakechart"))

    async def testASkeletonWithAnUnknownParamIsABrokenTool(self):
        skeletons = {"bars": {"kind": "bars", "v": {"$param": "values"}},
                     "line": {"kind": "line", "v": {"$param": "colour"}}}
        toolsDir = makeBrowserToolsFolder(self.folder / "broken", skeletons=skeletons)
        registry = ToolRegistry(toolsDir, Detector(searchPath="", webDir=self.webDir))
        problems = registry.load()
        self.assertNotIn("fakechart", registry.tools)
        self.assertIn("colour", " ".join(problems))

    async def testAManifestWithoutItsBundleListIsRefused(self):
        toolsDir = makeBrowserToolsFolder(self.folder / "nobundle")
        path = toolsDir / "fakechart" / "tool.json"
        data = json.loads(path.read_text("utf-8"))
        data.pop("browser")
        path.write_text(json.dumps(data), "utf-8")
        registry = ToolRegistry(toolsDir, Detector(searchPath="", webDir=self.webDir))
        problems = registry.load()
        self.assertIn("browser", " ".join(problems))


class TestBrowserRuns(BrowserCase):

    async def testTheSpecIsTheArtifactAndNoProcessRuns(self):
        with mock.patch.object(execute, "runProcess", side_effect=AssertionError("no process")):
            job = await self.runner.submit("fakechart", "chart", "bars", {"title": "Rain", "values": [1, 2]})
        self.assertEqual(job["status"], "done", job.get("error"))
        artifact = job["artifact"]
        self.assertEqual(artifact["files"][0]["name"], "spec.json")
        self.assertEqual(artifact["files"][0]["mime"], "application/json")
        doc = artifact["result"]
        self.assertEqual(doc["renderer"], "fakechart")
        self.assertEqual(doc["template"], "bars")
        self.assertEqual(doc["templateVersion"], 2)
        self.assertEqual(doc["toolVersion"], "4.5.6")
        self.assertEqual(doc["spec"], {"kind": "bars", "title": "Rain", "data": {"values": [1, 2]},
                                       "colour": "#336699", "count": 2})
        saved = json.loads(self.store.filePath(artifact["hash"], "spec.json").read_text("utf-8"))
        self.assertEqual(saved, doc)

    async def testDefaultsFillTheSkeleton(self):
        job = await self.runner.submit("fakechart", "chart", "line", {"values": [4]})
        self.assertEqual(job["artifact"]["result"]["spec"], {"kind": "line", "points": [[4]], "note": "",
                                                             "count": 1})

    async def testTheSecondSameCallIsACacheHit(self):
        first = await self.runner.submit("fakechart", "chart", "bars", {"values": [1, 2]})
        second = await self.runner.submit("fakechart", "chart", "bars", {"values": [1, 2]})
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(first["artifact"]["hash"], second["artifact"]["hash"])
        third = await self.runner.submit("fakechart", "chart", "bars", {"values": [1, 3]})
        self.assertNotEqual(first["artifact"]["hash"], third["artifact"]["hash"])

    async def testSchemaAndCheckProblemsAreRefused(self):
        bad = await self.runner.submit("fakechart", "chart", "bars", {"title": "<script>", "values": [1]})
        self.assertEqual(bad["status"], "rejected")
        self.assertEqual(bad["httpStatus"], 422)
        unlucky = await self.runner.submit("fakechart", "chart", "bars", {"values": [6, 7]})
        self.assertEqual(unlucky["httpStatus"], 422)
        self.assertIn("unlucky", unlucky["error"])

    async def testABrokenSpecBuilderFailsOnlyItsJob(self):
        module = self.registry.runModule("fakechart")
        with mock.patch.object(module, "buildSpec", side_effect=RuntimeError("boom")):
            job = await self.runner.submit("fakechart", "chart", "bars", {"values": [2]})
        self.assertEqual(job["status"], "failed")
        self.assertIn("RuntimeError", job["error"])
        again = await self.runner.submit("fakechart", "chart", "bars", {"values": [2]})
        self.assertEqual(again["status"], "done")


if __name__ == "__main__":
    unittest.main()
