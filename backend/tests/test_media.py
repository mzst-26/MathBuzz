#tests for the media library and the Commons search, the web is faked
import json
import unittest

from testing import AppTestCase

from learnanything.media.commons import searchCommons
from learnanything.media.library import isOpenLicence

png = b"\x89PNG\r\n\x1a\nfake"


#a fake Commons that answers one search and one picture
def fakeCommons(url):
    if url.startswith("https://commons.wikimedia.org/w/api.php"):
        pages = {"1": {"title": "File:Human heart diagram.png", "imageinfo": [{
            "thumburl": "https://upload.wikimedia.org/heart.png", "descriptionurl": "https://commons.wikimedia.org/x",
            "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": "<a>Jane</a>"}}}]},
            "2": {"title": "File:Closed.png", "imageinfo": [{
                "thumburl": "https://upload.wikimedia.org/closed.png",
                "extmetadata": {"LicenseShortName": {"value": "CC BY-NC 4.0"}}}]}}
        return "application/json", json.dumps({"query": {"pages": pages}}).encode()
    return "image/png", png


class MediaTests(unittest.TestCase):

    #open licences pass, non commercial and no derivatives do not
    def testLicences(self):
        self.assertTrue(isOpenLicence("CC BY-SA 4.0"))
        self.assertTrue(isOpenLicence("Public domain"))
        self.assertFalse(isOpenLicence("CC BY-NC 4.0"))
        self.assertFalse(isOpenLicence("All rights reserved"))

    #only the open picture is offered, with its credit
    def testSearchCommons(self):
        found = searchCommons("heart", 4, fakeCommons)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["credit"], "Jane, CC BY-SA 4.0, via Wikimedia Commons")


class MediaApiTests(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        self.client.app.state.ctx.mediaFetcher = fakeCommons

    #with web lookups off nothing is fetched
    def testOffline(self):
        data = self.client.get("/api/media/search?q=heart").json()
        self.assertEqual(data, {"items": [], "online": False})

    #with web lookups on a Commons picture is saved and then served locally
    def testOnlineSaveAndServe(self):
        self.client.put("/api/research/settings", json={"webEnabled": True})
        data = self.client.get("/api/media/search?q=heart").json()
        self.assertTrue(data["online"])
        item = data["items"][0]
        self.assertTrue(item["src"].startswith("/api/media/file/m_"))
        reply = self.client.get(item["src"])
        self.assertEqual(reply.content, png)
        self.assertIn("sandbox", reply.headers["content-security-policy"])
        again = self.client.get("/api/media/search?q=heart").json()
        self.assertEqual(len(again["items"]), 1)

    #a bad id is not found
    def testBadId(self):
        self.assertEqual(self.client.get("/api/media/file/..%2Fx").status_code, 404)


if __name__ == "__main__":
    unittest.main()
