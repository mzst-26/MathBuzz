#research gather, the web setting, the allow list, the hardened fetch, marks and the fake web
import asyncio
import json
import unittest
import urllib.error
from unittest import mock

from testing import AppTestCase

from learnanything.ai.fake.research import researchCheck
from learnanything.ingest import web
from learnanything.research import allow
from learnanything.research import marks
from learnanything.research.gather import gather
from learnanything.research.gather import lastResult
from learnanything.research.settings import loadResearchSettings
from learnanything.research.settings import saveResearchSettings
from learnanything.research.settings import webAllowed

page = ("<html><head><title>Photosynthesis basics</title></head><body><h1>Photosynthesis</h1>"
        "<p>Plants turn light, water and carbon dioxide into sugar and oxygen in the chloroplast.</p>"
        "<script>alert(1)</script></body></html>")
searchJson = json.dumps(["x", ["Obscure topic"], [""], ["https://en.wikipedia.org/wiki/Obscure_topic"]])


#a fake fetcher that never uses the network, it answers by address and remembers what was asked
class FakeWeb:

    def __init__(self, pages=None):
        self.pages = pages or {}
        self.asked = []

    def __call__(self, url, isAllowed, accept):
        self.asked.append(url)
        if not isAllowed(url):
            raise web.WebRefused("not allowed")
        for start in self.pages:
            if url.startswith(start):
                return {"url": url, "contentType": "text/html", "text": self.pages[start]}
        raise web.WebRefused("missing")


class FakeReply:

    def __init__(self, body, contentType="text/html", length=None):
        self.body = body
        self.headers = {"Content-Type": contentType}
        if length is not None:
            self.headers["Content-Length"] = str(length)

    def read(self, n):
        return self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestAllowList(unittest.TestCase):

    def setUp(self):
        self.sites = allow.loadSites()

    def testListIsLoaded(self):
        domains = []
        for site in self.sites:
            domains.append(site["domain"])
        self.assertIn("wikipedia.org", domains)
        self.assertIn("openstax.org", domains)

    def testSubSiteAllowedButLookAlikeIsNot(self):
        check = allow.allowChecker(self.sites)
        self.assertTrue(check("https://en.wikipedia.org/wiki/Cat"))
        self.assertFalse(check("https://wikipedia.org.evil.example/wiki/Cat"))
        self.assertFalse(check("https://notwikipedia.org/"))
        self.assertFalse(check("https://example.com/"))

    def testMissingFileMeansNoSites(self):
        self.assertEqual(allow.loadSites("/nonexistent/allowlist.json"), [])


class TestFetchHardening(unittest.TestCase):

    def setUp(self):
        self.check = allow.allowChecker(allow.loadSites())

    def testRefusedAddresses(self):
        for url in ["http://en.wikipedia.org/", "https://user:pw@en.wikipedia.org/", "https://127.0.0.1/",
                    "https://en.wikipedia.org:8443/", "https://example.com/", "file:///etc/passwd"]:
            with self.assertRaises(web.WebRefused, msg=url):
                web.checkUrl(url, self.check)

    def testOkPage(self):
        found = (200, "text/html; charset=utf-8", "text/html", b"hi")
        #rule 0: mock names its own arguments
        with mock.patch.object(web, "requestOnce", return_value=found):
            reply = web.webGet("https://en.wikipedia.org/wiki/Cat", self.check)
        self.assertEqual(reply["text"], "hi")

    def testRedirectOffTheListIsRefused(self):
        answers = [(302, "https://evil.example/x", "", b"")]
        #rule 0: mock names its own arguments
        with mock.patch.object(web, "requestOnce", side_effect=answers):
            with self.assertRaises(web.WebRefused):
                web.webGet("https://en.wikipedia.org/wiki/Cat", self.check)

    def testRedirectOnTheListIsFollowed(self):
        answers = [(301, "/wiki/Felis", "", b""), (200, "text/html", "text/html", b"cat")]
        #rule 0: mock names its own arguments
        with mock.patch.object(web, "requestOnce", side_effect=answers) as once:
            reply = web.webGet("https://en.wikipedia.org/wiki/Cat", self.check)
        self.assertEqual(reply["url"], "https://en.wikipedia.org/wiki/Felis")
        self.assertEqual(once.call_count, 2)

    def testTooManyRedirects(self):
        answers = [(302, "/a", "", b"")] * 10
        #rule 0: mock names its own arguments
        with mock.patch.object(web, "requestOnce", side_effect=answers):
            with self.assertRaises(web.WebRefused):
                web.webGet("https://en.wikipedia.org/wiki/Cat", self.check)

    def testWrongContentType(self):
        found = (200, "application/pdf", "application/pdf", b"x")
        #rule 0: mock names its own arguments
        with mock.patch.object(web, "requestOnce", return_value=found):
            with self.assertRaises(web.WebRefused):
                web.webGet("https://en.wikipedia.org/wiki/Cat", self.check)

    def testSizeLimitByHeaderAndByBytes(self):
        opener = mock.Mock()
        #rule 0: mock names its own attributes
        opener.open.return_value = FakeReply(b"x", length=web.maxPageBytes + 1)
        with self.assertRaises(web.WebRefused):
            web.requestOnce("https://en.wikipedia.org/", "text/html", opener)
        #rule 0: mock names its own attributes
        opener.open.return_value = FakeReply(b"x" * (web.maxPageBytes + 5))
        with self.assertRaises(web.WebRefused):
            web.requestOnce("https://en.wikipedia.org/", "text/html", opener)

    def testNetworkErrorBecomesRefusal(self):
        opener = mock.Mock()
        #rule 0: mock names its own attributes
        opener.open.side_effect = urllib.error.URLError("down")
        with self.assertRaises(web.WebRefused):
            web.requestOnce("https://en.wikipedia.org/", "text/html", opener)

    def testPageUnitsDropScripts(self):
        title, units = web.pageUnits(page, "https://en.wikipedia.org/wiki/P")
        self.assertEqual(title, "Photosynthesis basics")
        joined = ""
        for unit in units:
            joined += unit.text
        self.assertNotIn("alert", joined)


class TestSettings(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        self.db = self.client.app.state.ctx.db

    def testDefaultOffAndRoundTrip(self):
        self.assertFalse(webAllowed(self.db))
        saveResearchSettings(self.db, {"webEnabled": True, "other": 1})
        self.assertTrue(loadResearchSettings(self.db)["webEnabled"])
        saveResearchSettings(self.db, {"webEnabled": False})
        self.assertFalse(webAllowed(self.db))

    def testOnlyTrueTurnsItOn(self):
        saveResearchSettings(self.db, {"webEnabled": "yes"})
        self.assertFalse(webAllowed(self.db))


class TestGather(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        self.provider.responders["ResearchCheck"] = researchCheck
        self.ctx = self.client.app.state.ctx
        self.spaceId = self.client.post("/api/spaces", json={"title": "Biology"}).json()["id"]
        self.fake = FakeWeb({"https://en.wikipedia.org/w/api.php": searchJson,
                             "https://en.wikipedia.org/wiki/Obscure_topic": page})
        self.ctx.webFetcher = self.fake

    def runGather(self, request, prefs=None):
        return asyncio.run(gather(self.ctx, self.spaceId, request, prefs))

    def addNotes(self, text):
        from learnanything.research.store import storeText
        details = {"kind": "document", "trust": "established", "label": "Your material"}
        return asyncio.run(storeText(self.ctx, self.spaceId, "Notes", text, details))

    def testKnownTopicUsesKnowledgeAndNoWeb(self):
        saveResearchSettings(self.ctx.db, {"webEnabled": True})
        result = self.runGather("how do fractions work")
        self.assertTrue(result["sufficient"])
        self.assertEqual(result["basis"], "knowledge")
        self.assertEqual(result["sources"][0]["kind"], "model")
        self.assertEqual(result["sources"][0]["trust"], "uncertain")
        self.assertEqual(self.fake.asked, [])

    def testEnoughDocumentsSkipsTheModel(self):
        lines = []
        for i in range(40):
            lines.append(f"Mitochondria make energy for the cell. Respiration happens in mitochondria {i}.")
        text = "\n\n".join(lines)
        docId = self.addNotes(text)
        before = len(self.provider.calls)
        result = self.runGather("mitochondria respiration energy")
        self.assertTrue(result["sufficient"])
        self.assertEqual(result["basis"], "documents")
        self.assertEqual(result["documents"], [docId])
        self.assertEqual(self.provider.calls[before:], [])
        self.assertEqual(result["sources"][0]["trust"], "established")

    def testNotEnoughAndWebOffGivesQuestions(self):
        result = self.runGather("obscure guild rules")
        self.assertFalse(result["sufficient"])
        self.assertEqual(len(result["questions"]), 2)
        self.assertEqual(result["sources"], [])
        self.assertEqual(self.fake.asked, [])
        self.assertFalse(result["webUsed"])

    def testWebOnFindsAllowedPagesAndStoresThem(self):
        saveResearchSettings(self.ctx.db, {"webEnabled": True})
        result = self.runGather("obscure guild rules")
        self.assertTrue(result["sufficient"])
        self.assertEqual(result["basis"], "web")
        self.assertTrue(result["webUsed"])
        source = result["sources"][0]
        self.assertEqual(source["kind"], "web")
        self.assertEqual(source["trust"], "established")
        self.assertEqual(source["url"], "https://en.wikipedia.org/wiki/Obscure_topic")
        doc = self.ctx.db.one("SELECT status FROM documents WHERE id=?", (source["documentId"],))
        self.assertEqual(doc["status"], "ready")
        self.assertTrue(source["chunkIds"])
        for url in self.fake.asked:
            self.assertTrue(url.startswith("https://en.wikipedia.org/"))

    def testWebOnButNothingFoundStillAsks(self):
        saveResearchSettings(self.ctx.db, {"webEnabled": True})
        self.ctx.webFetcher = FakeWeb({})
        result = self.runGather("obscure guild rules")
        self.assertFalse(result["sufficient"])
        self.assertTrue(result["questions"])

    def testSuggestedAddressOffTheListIsNeverFetched(self):
        saveResearchSettings(self.ctx.db, {"webEnabled": True})
        self.provider.responders["ResearchCheck"] = self.evilCheck
        self.runGather("obscure guild rules")
        for url in self.fake.asked:
            self.assertNotIn("evil", url)

    def evilCheck(self, request):
        return {"enough": False, "confident": [], "needsSources": ["x"], "questions": [],
                "suggestUrls": ["https://evil.example/page", "https://en.wikipedia.org/wiki/Obscure_topic"]}

    def testOfflineArticleCountsAsASource(self):
        async def offline(query):
            return [{"title": "Cell", "path": "A/Cell", "book": "wiki", "text": "A cell is the basic unit of life."}]

        self.ctx.offlineSearch = offline
        result = self.runGather("obscure cell")
        self.assertEqual(result["sources"][0]["kind"], "kiwix")
        self.assertEqual(result["sources"][0]["trust"], "established")

    def testModelDownMeansQuestionsNotInvention(self):
        self.provider.responders["ResearchCheck"] = self.broken
        result = self.runGather("anything")
        self.assertFalse(result["sufficient"])
        self.assertTrue(result["questions"])

    def broken(self, request):
        return {"nonsense": 1}

    def testLastResultIsKept(self):
        self.runGather("how do fractions work")
        saved = lastResult(self.ctx.db, self.spaceId)
        self.assertEqual(saved["request"], "how do fractions work")
        self.assertTrue(saved["sufficient"])


class TestMarks(unittest.TestCase):

    def setUp(self):
        self.sources = [
            {"id": "d1", "kind": "web", "title": "Wiki", "url": "https://en.wikipedia.org/wiki/X",
             "trust": "established", "chunkIds": [1]},
            {"id": "model", "kind": "model", "title": "model", "url": "", "trust": "uncertain"},
            {"id": "d2", "kind": "document", "title": "Notes", "url": "", "trust": "uncertain", "chunkIds": []},
        ]

    def step(self, text):
        return {"id": "s1", "blocks": [{"type": "md", "text": text}]}

    def testCatalogSkipsTheModel(self):
        text = marks.catalogText(self.sources)
        self.assertIn("[1] Wiki", text)
        self.assertIn("[2] Notes", text)
        self.assertNotIn("[3]", text)

    def testCitedEstablishedStep(self):
        step = marks.markStep(self.step("Water boils at 100 C [1]."), self.sources)
        self.assertFalse(step["uncertain"])
        self.assertEqual(step["sources"][0]["id"], "d1")

    def testUncitedStepIsUncertain(self):
        step = marks.markStep(self.step("Water boils at 100 C."), self.sources)
        self.assertTrue(step["uncertain"])
        self.assertEqual(step["sources"], [])
        self.assertIn("uncertainNote", step)

    def testCitingAnUncertainSourceStaysUncertain(self):
        step = marks.markStep(self.step("A claim [2]."), self.sources)
        self.assertTrue(step["uncertain"])
        self.assertEqual(step["sources"][0]["id"], "d2")

    def testBadNumberIgnoredAndNonFactualStep(self):
        step = marks.markStep(self.step("Hello [9]"), self.sources, factual=False)
        self.assertFalse(step["uncertain"])
        self.assertEqual(step["sources"], [])

    def testSectionTrustCounts(self):
        a = marks.markStep(self.step("x [1]"), self.sources)
        b = marks.markStep(self.step("y"), self.sources)
        counts = marks.sectionTrust({"steps": [a, b, {"id": "z"}]})
        self.assertEqual(counts, {"established": 1, "uncertain": 1, "unmarked": 1})

    def testRegisterIsDefensive(self):
        self.assertEqual(marks.registerSources(None, "sp", "sec", self.sources) >= 0, True)
        fake = mock.Mock()
        with mock.patch("importlib.import_module", return_value=fake):
            count = marks.registerSources("db", "sp", "sec", self.sources)
        self.assertEqual(count, 3)
        fake.addSource.assert_called_with("db", "sp", "sec", {"kind": "document", "title": "Notes", "url": "",
                                                              "chunkIds": [], "trust": "uncertain"})


if __name__ == "__main__":
    unittest.main()
