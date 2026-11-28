#the research http api through the app with the fake model and a fake web
import unittest
from unittest import mock

from testing import AppTestCase

from learnanything import app as appModule
from learnanything.ai.fake.research import researchCheck
from test_research import FakeWeb
from test_research import page
from test_research import searchJson


class TestResearchApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        areas = appModule.apiAreas + ("learnanything.api.research",)
        patcher = mock.patch.object(appModule, "apiAreas", areas)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.startApp()
        self.provider.responders["ResearchCheck"] = researchCheck
        ctx = self.client.app.state.ctx
        ctx.webFetcher = FakeWeb({"https://en.wikipedia.org/w/api.php": searchJson,
                                  "https://en.wikipedia.org/wiki/Obscure_topic": page})
        self.fake = ctx.webFetcher
        space = {"title": "Obscure guilds", "goal": "obscure guilds"}
        self.spaceId = self.client.post("/api/spaces", json=space).json()["id"]

    def testSettingsDefaultOffAndToggle(self):
        data = self.client.get("/api/research/settings").json()
        self.assertFalse(data["webEnabled"])
        self.assertTrue(data["sites"])
        data = self.client.put("/api/research/settings", json={"webEnabled": True}).json()
        self.assertTrue(data["webEnabled"])
        again = self.client.get("/api/research/settings").json()
        self.assertTrue(again["webEnabled"])

    def testSettingsRejectsBadBody(self):
        self.assertEqual(self.client.put("/api/research/settings", json={"webEnabled": "yes"}).status_code, 422)
        self.assertEqual(self.client.put("/api/research/settings", json={"x": 1}).status_code, 422)

    def testFindWithWebOffGivesQuestionsThenContextHelps(self):
        reply = self.client.post(f"/api/spaces/{self.spaceId}/research/find", json={})
        result = reply.json()["result"]
        self.assertFalse(result["sufficient"])
        self.assertTrue(result["questions"])
        self.assertEqual(self.fake.asked, [])
        saved = self.client.get(f"/api/spaces/{self.spaceId}/research").json()["result"]
        self.assertEqual(saved["questions"], result["questions"])
        answer = "Obscure guilds of Venice, a library book."
        body = {"answers": [{"question": result["questions"][0], "answer": answer}]}
        again = self.client.post(f"/api/spaces/{self.spaceId}/research/context", json=body).json()["result"]
        self.assertEqual(again["documents"] != [], True)
        docs = self.client.get(f"/api/spaces/{self.spaceId}/documents").json()
        self.assertEqual(docs[0]["status"], "ready")

    def testFindWithWebOn(self):
        self.client.put("/api/research/settings", json={"webEnabled": True})
        url = f"/api/spaces/{self.spaceId}/research/find"
        result = self.client.post(url, json={"request": "obscure guilds"}).json()
        self.assertTrue(result["result"]["sufficient"])
        self.assertEqual(result["result"]["sources"][0]["kind"], "web")

    def testMissingSpaceAndEmptyAnswers(self):
        self.assertEqual(self.client.post("/api/spaces/nope/research/find", json={}).status_code, 404)
        self.assertEqual(self.client.get("/api/spaces/nope/research").status_code, 404)
        body = {"answers": [{"question": "q", "answer": "   "}]}
        url = f"/api/spaces/{self.spaceId}/research/context"
        self.assertEqual(self.client.post(url, json=body).status_code, 422)


if __name__ == "__main__":
    unittest.main()
