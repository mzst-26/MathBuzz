#the Try again button of a failed module build
import json
import unittest

from moduletesting import createModule
from moduletesting import waitReady
from testing import AppTestCase


class TestRetryBuild(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testOnlyAFailedBuildCanBeTriedAgain(self):
        mid = createModule(self.client, files=[])
        waitReady(self.client, mid)
        url = f"/api/modules/{mid}/retry"
        self.assertEqual(self.client.post(url).status_code, 409)
        db = self.client.app.state.ctx.db
        row = db.one("SELECT profile_json FROM spaces WHERE id=?", (mid,))
        prof = json.loads(row["profile_json"])
        prof["build"] = {"state": "failed", "error": "Cannot reach Ollama"}
        db.execute("UPDATE spaces SET profile_json=? WHERE id=?", (json.dumps(prof), mid))
        again = self.client.post(url)
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["status"], "building")
