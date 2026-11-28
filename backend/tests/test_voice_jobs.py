#the in app voice installer, one pinned installer at a time in the background with its progress
import sys
import time
import unittest

from testing import AppTestCase
from testing import tempFolder

from learnanything.voices.installs import InstallManager
from learnanything.voices.installs import lastPercent


class TestInstallManager(unittest.TestCase):

    def waitDone(self, manager):
        for i in range(200):
            if not manager.running():
                return manager.status()
            time.sleep(0.02)
        self.fail("the installer did not finish")

    def testRunsOneAtATimeAndKeepsATail(self):
        script = ("import sys, time\nprint('Checking files')\nsys.stdout.write('### 42.5%\\r')\nsys.stdout.flush()\n"
                  "time.sleep(0.3)\nprint('  downloading model.onnx')\nprint('Ready')\n")

        def command(engine):
            return [sys.executable, "-c", script]

        manager = InstallManager(tempFolder(self), command=command)
        started, why = manager.start("kitten")
        self.assertTrue(started, why)
        again, why = manager.start("piper")
        self.assertFalse(again)
        self.assertIn("Another voice is being installed (kitten)", why)
        status = self.waitDone(manager)
        self.assertEqual(status["state"], "done")
        self.assertEqual(status["exit_code"], 0)
        self.assertEqual(status["percent"], 100.0)
        self.assertEqual(status["log"], ["Checking files", "downloading model.onnx", "Ready"])
        self.assertFalse(manager.start("espeak")[0])

    def testFailureIsReported(self):
        def command(engine):
            script = "import sys\nprint('Voice not installed: no curl', file=sys.stderr)\nsys.exit(1)"
            return [sys.executable, "-c", script]

        manager = InstallManager(tempFolder(self), command=command)
        manager.start("phonon")
        status = self.waitDone(manager)
        self.assertEqual(status["state"], "failed")
        self.assertEqual(status["log"], ["Voice not installed: no curl"])

    def testPercent(self):
        self.assertEqual(lastPercent("##### 12.0%\r###### 13.5%"), 13.5)
        self.assertIsNone(lastPercent("no number"))

    def testTheRealCommandIsThePinnedInstaller(self):
        from learnanything.voices.installs import installerCommand
        self.assertEqual(installerCommand("piper")[1:], ["-m", "learnanything.voice_install", "piper"])


class TestInstallApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        manager = self.client.app.state.tts.installs
        script = "import time\nprint('installing')\ntime.sleep(0.4)\nprint('done')\n"

        def command(engine):
            return [sys.executable, "-c", script]

        manager.command = command
        self.manager = manager

    def testStartProgressAndRefusal(self):
        before = self.client.get("/api/voices/install").json()
        self.assertEqual(before["state"], "idle")
        self.assertFalse(before["running"])
        choices = {}
        for choice in before["choices"]:
            choices[choice["id"]] = choice
        self.assertEqual(sorted(choices), ["kitten", "kokoro", "phonon", "piper", "pocket"])
        for key in choices:
            for field in ("size", "licence", "quality"):
                self.assertTrue(choices[key][field], (key, field))
            self.assertFalse(choices[key]["installed"])
        answer = self.client.post("/api/voices/install", json={"engine": "piper"})
        self.assertEqual(answer.status_code, 202)
        self.assertTrue(answer.json()["running"])
        busy = self.client.post("/api/voices/install", json={"engine": "kitten"})
        self.assertEqual(busy.status_code, 409)
        self.assertIn("Another voice is being installed (piper)", busy.json()["detail"])
        status = {}
        for i in range(100):
            status = self.client.get("/api/voices/install").json()
            if not status["running"]:
                break
            time.sleep(0.05)
        self.assertEqual(status["state"], "done")
        self.assertEqual(status["engine"], "piper")
        self.assertEqual(status["log"], ["installing", "done"])

    def testBadRequests(self):
        self.assertEqual(self.client.post("/api/voices/install", json={"engine": "system"}).status_code, 422)
        self.assertEqual(self.client.post("/api/voices/install", json={}).status_code, 422)
        self.assertEqual(self.client.post("/api/voices/install", content=b"{").status_code, 422)
        noToken = self.client.post("/api/voices/install", json={"engine": "piper"}, headers={"x-la-token": ""})
        self.assertEqual(noToken.status_code, 401)
        evil = self.client.post("/api/voices/install", json={"engine": "piper"},
                                headers={"origin": "http://evil.example"})
        self.assertEqual(evil.status_code, 403)
        self.assertFalse(self.manager.running())


if __name__ == "__main__":
    unittest.main()
