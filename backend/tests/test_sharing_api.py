#the sharing api through http, export, inspect, import, and the optional local network link
import io
import socket
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from unittest import mock

from sharingtesting import marker
from sharingtesting import readZip
from sharingtesting import readZipBytes
from sharingtesting import seedCourse
from testing import AppTestCase

from learnanything import app as appModule
from learnanything.sharing.lan import LanShare


#the address text of loopback, tests never need a real network
def loopback():
    return "127.0.0.1"


#no address, as on a machine that is not on a network
def nothing():
    return ""


#fetch a url, returns the status and the body
def fetch(url, method="GET"):
    request = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


class ApiCase(AppTestCase, unittest.TestCase):

    def setUp(self):
        areas = appModule.apiAreas + ("learnanything.api.sharing",)
        patcher = mock.patch.object(appModule, "apiAreas", areas)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.startApp()
        self.db = self.client.app.state.ctx.db
        self.seed = seedCourse(self.db, self.settings.dataDir)
        self.sid = self.seed["spaceId"]
        #the app keeps its built-in maths course too, so counts are compared with the spaces it starts with
        self.baseSpaces = self.spaceCount()

    #export through the api and return the bytes
    def exportBytes(self):
        r = self.client.post(f"/api/sharing/{self.sid}/export")
        self.assertEqual(r.status_code, 200, r.text)
        return r.content

    #the number of courses in the database
    def spaceCount(self):
        return self.db.one("SELECT COUNT(*) n FROM spaces")["n"]

    #upload bytes to inspect
    def inspect(self, data, name="c.lacourse"):
        return self.client.post("/api/sharing/inspect", files={"file": (name, io.BytesIO(data), "application/zip")})


class TestSharingApi(ApiCase):

    def testExportDownloadsAPackageWithoutPrivateData(self):
        r = self.client.post(f"/api/sharing/{self.sid}/export")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "application/zip")
        self.assertIn(".lacourse", r.headers["content-disposition"])
        path = self.folder / "p.lacourse"
        path.write_bytes(r.content)
        for name, data in readZip(path).items():
            self.assertNotIn(marker.encode(), data)
        #the temporary export is removed after sending
        self.assertEqual(list((self.settings.dataDir / "exports").glob("*.lacourse")), [])

    def testExportOfUnknownCourseIs404AndUnfinishedIs409(self):
        self.assertEqual(self.client.post("/api/sharing/nope/export").status_code, 404)
        self.db.execute("UPDATE units SET status='planned' WHERE id='unitbbbbbbbbbb02'")
        r = self.client.post(f"/api/sharing/{self.sid}/export")
        self.assertEqual(r.status_code, 409)
        self.assertIn("still being built", r.json()["detail"])
        r = self.client.post(f"/api/sharing/{self.sid}/export?partial=true")
        self.assertEqual(r.status_code, 200)

    def testInspectImportCopyFlow(self):
        data = self.exportBytes()
        found = self.inspect(data).json()
        self.assertTrue(found["ok"])
        self.assertEqual(found["preview"]["conflicts"][0]["spaceId"], self.sid)
        self.assertEqual(self.spaceCount(), self.baseSpaces)
        r = self.client.post("/api/sharing/import", json={"uploadId": found["uploadId"], "mode": "copy"})
        self.assertEqual(r.status_code, 200, r.text)
        done = r.json()
        self.assertEqual(done["mode"], "copy")
        self.assertEqual(self.spaceCount(), self.baseSpaces + 1)
        #the upload is used up
        again = self.client.post("/api/sharing/import", json={"uploadId": found["uploadId"], "mode": "copy"})
        self.assertEqual(again.status_code, 404)

    def testReplaceNeedsConfirmationAndNeverHappensSilently(self):
        data = self.exportBytes()
        found = self.inspect(data).json()
        body = {"uploadId": found["uploadId"], "mode": f"replace:{self.sid}"}
        r = self.client.post("/api/sharing/import", json=body)
        self.assertEqual(r.status_code, 422)
        self.assertIn("Confirm", r.json()["detail"])
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM mastery")["n"], 1)
        body["confirm"] = True
        r = self.client.post("/api/sharing/import", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["spaceId"], self.sid)
        self.assertEqual(self.db.one("SELECT COUNT(*) n FROM mastery")["n"], 0)

    def testBadUploadsGiveClearAnswers(self):
        found = self.inspect(b"not a zip").json()
        self.assertFalse(found["ok"])
        self.assertIn("not a course package", found["errors"][0])
        self.assertEqual(self.client.post("/api/sharing/inspect").status_code, 422)
        bad = self.client.post("/api/sharing/import", json={"uploadId": "0" * 32, "mode": "copy"})
        self.assertEqual(bad.status_code, 404)
        bad = self.client.post("/api/sharing/import", json={"uploadId": "../etc", "mode": "copy"})
        self.assertEqual(bad.status_code, 422)

    def testInvalidModeIsRefusedAndNothingChanges(self):
        found = self.inspect(self.exportBytes()).json()
        r = self.client.post("/api/sharing/import", json={"uploadId": found["uploadId"], "mode": "overwrite"})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.spaceCount(), self.baseSpaces)

    def testTamperedUploadReportsProblemsAndImportsNothing(self):
        files = readZipBytes(self.exportBytes())
        files["course.json"] = files["course.json"] + b" "
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as zf:
            for name in files:
                zf.writestr(name, files[name])
        found = self.inspect(out.getvalue()).json()
        self.assertFalse(found["ok"])
        self.assertIn("integrity", found["errors"][0])


class TestLanLink(ApiCase):

    def setUp(self):
        super().setUp()
        self.lan = LanShare(addressOf=loopback, ttl=900)
        self.lan.bindHost = "127.0.0.1"
        self.client.app.state.lan = self.lan
        self.addCleanup(self.lan.stop)

    def start(self):
        r = self.client.post(f"/api/sharing/{self.sid}/lan", json={"enable": True})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def testOffByDefaultAndNothingListens(self):
        self.assertEqual(self.client.get("/api/sharing/lan").json(), {"active": False})
        r = self.client.post(f"/api/sharing/{self.sid}/lan", json={})
        self.assertEqual(r.status_code, 422)
        r = self.client.post(f"/api/sharing/{self.sid}/lan", json={"enable": False})
        self.assertEqual(r.status_code, 422)
        self.assertIsNone(self.lan.link)

    def testLinkServesOnlyThePackageWithItsToken(self):
        info = self.start()
        self.assertTrue(info["active"])
        self.assertEqual(info["secondsLeft"] <= 900, True)
        status, body = fetch(info["url"])
        self.assertEqual(status, 200)
        files = readZipBytes(body)
        self.assertIn("course.json", files)
        self.assertNotIn(marker.encode(), b"".join(files.values()))
        base = info["url"].rsplit("/", 2)[0]
        self.assertEqual(fetch(base + "/")[0], 404)
        self.assertEqual(fetch(base + "/wrong-token/x.lacourse")[0], 404)
        self.assertEqual(fetch(info["url"] + "x")[0], 404)
        self.assertEqual(fetch(info["url"], "POST")[0], 405)
        self.assertEqual(fetch(base + "/../../etc/passwd")[0], 404)
        status = self.client.get("/api/sharing/lan").json()
        self.assertEqual(status["downloads"], 1)

    def testTokenIsRandomAndLongAndSeparatePerLink(self):
        one = self.start()
        two = self.start()
        self.assertNotEqual(one["url"], two["url"])
        self.assertGreaterEqual(len(two["url"].rsplit("/", 2)[1]), 30)
        #the older link is closed when a new one starts
        with self.assertRaises(Exception):
            fetch(one["url"])

    def testStopClosesThePort(self):
        info = self.start()
        r = self.client.delete("/api/sharing/lan")
        self.assertEqual(r.json(), {"active": False})
        with self.assertRaises(Exception):
            fetch(info["url"])
        sock = socket.socket()
        sock.settimeout(1)
        self.assertNotEqual(sock.connect_ex(("127.0.0.1", info["port"])), 0)
        sock.close()

    def testLinkExpires(self):
        self.lan.ttl = 1
        info = self.start()
        self.assertEqual(fetch(info["url"])[0], 200)
        time.sleep(1.4)
        self.assertEqual(self.client.get("/api/sharing/lan").json(), {"active": False})
        with self.assertRaises(Exception):
            fetch(info["url"])

    def testTooManyWrongRequestsCloseTheLink(self):
        info = self.start()
        base = info["url"].rsplit("/", 2)[0]
        for i in range(25):
            try:
                fetch(base + f"/guess{i}/x")
            except Exception:
                break
        time.sleep(0.3)
        self.assertEqual(self.client.get("/api/sharing/lan").json(), {"active": False})

    def testNoNetworkGivesAClearAnswer(self):
        self.lan.addressOf = nothing
        self.lan.bindHost = None
        r = self.client.post(f"/api/sharing/{self.sid}/lan", json={"enable": True})
        self.assertEqual(r.status_code, 409)
        self.assertIn("No local network", r.json()["detail"])


if __name__ == "__main__":
    unittest.main()
