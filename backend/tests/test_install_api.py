#http tests of the install api with a fake machine, no network and no real installs
import time
import unittest

from installtesting import FakeOllama
from installtesting import makeManager
from testing import makeClient
from testing import makeSettings
from testing import tempFolder

from learnanything.api.install import routes as installRoutes


class TestInstallApi(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)
        self.server = FakeOllama()
        self.addCleanup(self.server.close)
        self.manager, self.runner, self.world = makeManager(self.folder, "macos", ["brew", "uv"],
                                                            commands=["ollama"], ollama=self.server)
        self.client = makeClient(makeSettings(self.folder))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.app.state.installs = self.manager
        #until the coordinator lists api.install in apiAreas the test mounts the routes itself
        have = []
        for route in self.client.app.router.routes:
            have.append(getattr(route, "path", ""))
        if "/api/install" not in have:
            self.client.app.router.routes[0:0] = installRoutes

    def waitJob(self, jobId):
        for i in range(200):
            job = self.client.get(f"/api/install/jobs/{jobId}").json()
            if job["state"] in ("done", "failed", "cancelled"):
                return job
            time.sleep(0.05)
        self.fail("the job did not end")

    def testCatalogueWithStatusAndPlans(self):
        data = self.client.get("/api/install").json()
        self.assertEqual(data["env"]["os"], "macos")
        by = {}
        for item in data["components"]:
            by[item["id"]] = item
        self.assertFalse(by["tool:graphviz"]["installed"])
        self.assertEqual(by["tool:graphviz"]["plan"]["command"], "brew install graphviz")
        self.assertTrue(by["runtime:ollama"]["installed"])
        self.assertIn("runtime:ollama", data["starter"]["ids"])
        self.assertNotIn("recipes", by["tool:graphviz"])
        self.assertNotIn("manifest", by["tool:graphviz"])

    def testStartPollAndStatus(self):
        job = self.client.post("/api/install/start", json={"ids": ["tool:graphviz"]}).json()
        done = self.waitJob(job["id"])
        self.assertEqual(done["state"], "done")
        self.assertEqual(done["percent"], 100.0)
        one = self.client.get("/api/install/components/tool:graphviz").json()
        self.assertTrue(one["installed"])
        self.assertIsNone(one["job"])

    def testModelIdWithColonsAndSlash(self):
        one = self.client.get("/api/install/components/model:qwen3.5:0.8b").json()
        self.assertEqual(one["id"], "model:qwen3.5:0.8b")
        job = self.client.post("/api/install/start", json={"ids": ["model:qwen3:1.7b"]}).json()
        self.assertEqual(self.waitJob(job["id"])["state"], "done")
        self.assertEqual(self.server.pulls, ["qwen3:1.7b"])

    def testCancelOverHttp(self):
        self.runner.gate = __import__("threading").Event()
        job = self.client.post("/api/install/start", json={"ids": ["tool:graphviz", "tool:ffmpeg"]}).json()
        cancelled = self.client.post(f"/api/install/jobs/{job['id']}/cancel")
        self.assertEqual(cancelled.status_code, 200)
        self.runner.gate.set()
        self.assertEqual(self.waitJob(job["id"])["state"], "cancelled")

    def testErrors(self):
        self.assertEqual(self.client.post("/api/install/start", json={"ids": ["tool:nothing"]}).status_code, 404)
        self.assertEqual(self.client.post("/api/install/start", json={"ids": []}).status_code, 422)
        self.assertEqual(self.client.post("/api/install/start", json={"ids": ["rm -rf /"]}).status_code, 422)
        self.assertEqual(self.client.post("/api/install/start", json={}).status_code, 422)
        self.assertEqual(self.client.get("/api/install/jobs/nope").status_code, 404)
        self.assertEqual(self.client.post("/api/install/jobs/nope/cancel").status_code, 404)
        self.assertEqual(self.client.get("/api/install/components/tool:nothing").status_code, 404)

    def testNeedsAToken(self):
        bare = makeClient(makeSettings(self.folder), headers={})
        with bare:
            self.assertIn(bare.get("/api/install").status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
