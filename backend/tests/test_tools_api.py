#tests for the tools api, catalogue, run, jobs, suggest and safe artefact serving
import time
import unittest

from testing import AppTestCase
from testing import tempFolder
from toolfixtures import makeBinFolder
from toolfixtures import makeToolsFolder

from learnanything.tools.fakes import responders
from learnanything.tools.service import ToolService


class TestToolsApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        folder = tempFolder(self)
        toolsDir = makeToolsFolder(folder, cost="fast")
        slowDir = makeToolsFolder(folder / "slow", cost="medium")
        binDir = makeBinFolder(folder)
        ctx = self.client.app.state.ctx
        ctx.tools = ToolService(self.settings.dataDir, ctx.router, ctx, toolsDir=toolsDir, searchPath=str(binDir))
        self.slowService = ToolService(self.settings.dataDir, ctx.router, ctx, toolsDir=slowDir,
                                       searchPath=str(binDir))
        for title in responders:
            self.provider.responders[title] = responders[title]

    def runCircle(self):
        body = {"tool": "fakedraw", "action": "draw", "template": "shapeCard", "params": {"shape": "circle"}}
        return self.client.post("/api/tools/run", json=body)

    def testCatalogue(self):
        reply = self.client.get("/api/tools")
        self.assertEqual(reply.status_code, 200)
        data = reply.json()
        self.assertEqual(data["tools"][0]["id"], "fakedraw")
        self.assertTrue(data["tools"][0]["installed"])
        self.assertIn("toolHook", data["sandbox"])
        again = self.client.get("/api/tools?refresh=true")
        self.assertEqual(again.status_code, 200)

    def testRunFastToolIsDoneAtOnce(self):
        reply = self.runCircle()
        self.assertEqual(reply.status_code, 200, reply.text)
        job = reply.json()
        self.assertEqual(job["status"], "done")
        self.assertNotIn("httpStatus", job)
        again = self.client.get(f"/api/tools/jobs/{job['id']}")
        self.assertEqual(again.json()["status"], "done")

    def testRunRefusalsKeepTheirStatus(self):
        bad = {"tool": "fakedraw", "action": "draw", "template": "shapeCard", "params": {"shape": "hexagon"}}
        self.assertEqual(self.client.post("/api/tools/run", json=bad).status_code, 422)
        unknown = {"tool": "nothing", "action": "draw", "params": {}}
        self.assertEqual(self.client.post("/api/tools/run", json=unknown).status_code, 404)
        missing = {"action": "draw"}
        self.assertEqual(self.client.post("/api/tools/run", json=missing).status_code, 422)
        self.assertEqual(self.client.get("/api/tools/jobs/nope").status_code, 404)

    def testMediumJobIsPolled(self):
        ctx = self.client.app.state.ctx
        ctx.tools = self.slowService
        reply = self.runCircle()
        job = reply.json()
        self.assertIn(job["status"], ("queued", "running", "done"))
        deadline = time.time() + 20
        while job["status"] not in ("done", "failed") and time.time() < deadline:
            time.sleep(0.1)
            job = self.client.get(f"/api/tools/jobs/{job['id']}").json()
        self.assertEqual(job["status"], "done", job.get("error"))

    def testArtifactServing(self):
        job = self.runCircle().json()
        hashText = job["artifact"]["hash"]
        reply = self.client.get(f"/api/artifacts/{hashText}/shape.svg")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.headers["content-type"], "image/svg+xml")
        self.assertIn("sandbox", reply.headers["content-security-policy"])
        self.assertIn("default-src 'none'", reply.headers["content-security-policy"])
        #the browser must not sniff a tool file into another type
        self.assertEqual(reply.headers["x-content-type-options"], "nosniff")
        self.assertEqual(reply.headers["x-content-type-options"], "nosniff")
        for path in (f"/api/artifacts/{hashText}/manifest.json", f"/api/artifacts/{hashText}/..%2Fmanifest.json",
                     f"/api/artifacts/{hashText}/missing.svg", "/api/artifacts/abc/shape.svg",
                     f"/api/artifacts/{hashText}/%2E%2E"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def testArtifactNeedsTheToken(self):
        job = self.runCircle().json()
        hashText = job["artifact"]["hash"]
        reply = self.client.get(f"/api/artifacts/{hashText}/shape.svg", headers={"x-la-token": "wrong"})
        self.assertIn(reply.status_code, (401, 403))

    def testSuggestPlansWithoutRunning(self):
        reply = self.client.post("/api/tools/suggest", json={"request": "draw a circle shape"})
        self.assertEqual(reply.status_code, 200, reply.text)
        data = reply.json()
        self.assertEqual(data["pick"]["tool"], "fakedraw")
        self.assertEqual(data["plan"]["params"]["shape"], "circle")
        self.assertEqual(self.client.app.state.ctx.tools.runner.jobs, {})

    def testSuggestWithNoToolGivesNoPlan(self):
        reply = self.client.post("/api/tools/suggest", json={"request": "tell me a story"})
        self.assertIsNone(reply.json()["plan"])
        empty = self.client.post("/api/tools/suggest", json={"request": ""})
        self.assertEqual(empty.status_code, 422)


class TestToolsApiDefaultService(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testShippedToolsAreListed(self):
        data = self.client.get("/api/tools").json()
        ids = []
        for item in data["tools"]:
            ids.append(item["id"])
        for toolId in ("graphviz", "manim", "octave", "sympy"):
            self.assertIn(toolId, ids)
        #MathBuzz hides the tools that are not maths tools
        for toolId in ("blender", "lilypond", "rdkit"):
            self.assertNotIn(toolId, ids)
        self.assertEqual(data["problems"], [])


if __name__ == "__main__":
    unittest.main()
