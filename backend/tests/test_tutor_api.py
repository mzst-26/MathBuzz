#the tutor api, model picker, ratings with reasons, adjustments, memory commands, Compare, Draw it and chips
import unittest

from testing import AppTestCase
from testing import sseEvents


#the events of one kind
def ofType(events, kind):
    found = []
    for event in events:
        if event["type"] == kind:
            found.append(event)
    return found


class TestTutorApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()
        space = self.client.post("/api/spaces", json={"title": "Clustering", "goal": "Pass the ML exam"}).json()
        self.spaceId = space["id"]
        #the first message of a space runs the intake
        self.ask("What is k-means clustering?")

    def ask(self, text, **extra):
        body = {"text": text}
        body.update(extra)
        response = self.client.post(f"/api/spaces/{self.spaceId}/chat", json=body)
        self.assertEqual(response.status_code, 200)
        return sseEvents(response)

    def lastDone(self, text, **extra):
        events = self.ask(text, **extra)
        done = ofType(events, "done")
        self.assertEqual(len(done), 1, events)
        return done[0]

    def testStageEventsComeBeforeTheFirstToken(self):
        events = self.ask("Why does the derivative of x squared equal 2x?")
        kinds = []
        for event in events:
            kinds.append(event["type"])
        first = kinds.index("token")
        stages = []
        for event in events[:first]:
            if event["type"] == "stage":
                stages.append(event)
        stageIds = []
        for stage in stages:
            stageIds.append(stage["id"])
        self.assertEqual(stageIds, ["reading", "context", "model", "writing"])
        self.assertNotIn("stage", kinds[first:])
        self.assertIn("is reading your question", stages[0]["text"])
        self.assertTrue(stages[2]["model"])
        self.assertIn(stages[2]["device"], ("GPU", "CPU"))

    def testModelListLeavesOutEmbeddingModels(self):
        data = self.client.get("/api/tutor/models").json()
        ids = []
        for card in data["models"]:
            ids.append(card["id"])
        self.assertIn("fake-tutor:8b", ids)
        self.assertNotIn("fake-embed", ids)
        self.assertEqual(data["default"], "fake-tutor:8b")
        self.assertEqual(data["auto"], "fake-tutor:8b")
        self.assertTrue(data["compare_ok"])

    def testPinnedModelAnswersAndIsMeasured(self):
        done = self.lastDone("Explain the centroid update", model="fake-fast:3b")
        self.assertEqual(done["model"], "fake-fast:3b")
        self.assertIn(("fake-fast:3b", "stream"), self.provider.calls)
        messages = self.client.get(f"/api/spaces/{self.spaceId}/messages").json()
        meta = messages[-1]["meta"]
        self.assertEqual(meta["model"], "fake-fast:3b")
        self.assertGreater(meta["tok_per_s"], 0)
        self.assertGreater(meta["gen_tokens"], 0)
        self.assertEqual(meta["question"], "Explain the centroid update")
        unknown = self.lastDone("And again", model="not-installed:1b")
        self.assertEqual(unknown["model"], "fake-tutor:8b")

    def testOldChatAndFeedbackShapesStillWork(self):
        done = self.lastDone("Why do centroids move?")
        response = self.client.post(f"/api/spaces/{self.spaceId}/feedback",
                                    json={"message_id": done["message_id"], "value": 1})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        bad = self.client.post(f"/api/spaces/{self.spaceId}/feedback",
                               json={"message_id": done["message_id"], "value": -1, "reasons": ["rude"]})
        self.assertEqual(bad.status_code, 422)

    def testThreeSameReasonsAdjustTheModelUntilReset(self):
        adapted = []
        for i in range(3):
            done = self.lastDone(f"Tell me about inertia number {i}")
            body = {"message_id": done["message_id"], "value": -1, "reasons": ["long"], "note": "too much"}
            result = self.client.post(f"/api/spaces/{self.spaceId}/feedback", json=body).json()
            adapted.append(result["adapted"])
        self.assertEqual(adapted[0], [])
        self.assertEqual(adapted[2], ["shorter answers (60% of the token limit, under 120 words)"])
        board = self.client.get("/api/tutor/board").json()
        self.assertEqual(board["adjustments"][0]["model"], "fake-tutor:8b")
        self.assertEqual(board["adjustments"][0]["rules"][0]["label"], "Too long")
        self.lastDone("One more question about clusters")
        self.assertIn("Keep every answer under 120 words.", self.provider.lastSystem)
        memory = self.client.get(f"/api/spaces/{self.spaceId}/tutor/memory").json()
        texts = []
        for item in memory["items"]:
            texts.append(item["text"])
        self.assertIn("Keep answers short: about 120 words, one idea at a time.", texts)
        self.client.post("/api/tutor/adapt/reset", json={"model": "fake-tutor:8b"})
        self.assertEqual(self.client.get("/api/tutor/board").json()["adjustments"], [])
        self.lastDone("Another question about clusters")
        self.assertNotIn("Keep every answer under 120 words.", self.provider.lastSystem)

    def testScoreboardRows(self):
        done = self.lastDone("What does k mean?")
        self.client.post(f"/api/spaces/{self.spaceId}/feedback", json={"message_id": done["message_id"], "value": 1})
        board = self.client.get("/api/tutor/board").json()
        rows = {}
        for row in board["models"]:
            rows[row["id"]] = row
        self.assertEqual(board["models"][0]["id"], "fake-tutor:8b")
        self.assertEqual(rows["fake-tutor:8b"]["up"], 1)
        self.assertAlmostEqual(rows["fake-tutor:8b"]["rate"], 3 / 5)
        self.assertTrue(rows["fake-tutor:8b"]["in_use"])
        self.assertTrue(rows["fake-tutor:8b"]["auto_pick"])
        self.assertEqual(board["auto_line"], "Auto uses Fake-tutor 8B: the default until a model has 10 ratings.")
        pinned = self.client.get("/api/tutor/board?model=fake-fast:3b").json()
        self.assertIn("You chose Fake-fast 3B", pinned["auto_line"])

    def testThumbsUpKeepsAHelpfulAnswerAndRememberThis(self):
        done = self.lastDone("What is a centroid?", page="u1", step="Centroids")
        result = self.client.post(f"/api/spaces/{self.spaceId}/feedback",
                                  json={"message_id": done["message_id"], "value": 1}).json()
        self.assertTrue(result["remembered"])
        memory = self.client.get(f"/api/spaces/{self.spaceId}/tutor/memory").json()
        item = memory["items"][0]
        self.assertEqual(item["kind"], "good-answer")
        self.assertEqual(item["label"], "Helpful answer")
        self.assertTrue(item["text"].startswith("Q: What is a centroid? A: "))
        self.assertEqual(item["step"], "Centroids")
        again = self.client.post(f"/api/spaces/{self.spaceId}/tutor/remember", json={"message_id": done["message_id"]})
        self.assertEqual(again.status_code, 200)
        self.assertEqual(self.client.get(f"/api/spaces/{self.spaceId}/tutor/memory").json()["count"], 1)

    def testMemoryCommandSavesWithoutAskingTheModel(self):
        before = len(self.provider.calls)
        events = self.ask("I prefer short answers")
        saved = ofType(events, "memory_saved")
        self.assertEqual(saved[0]["text"], "I prefer short answers.")
        self.assertTrue(ofType(events, "done")[0]["memory_only"])
        self.assertEqual(len(self.provider.calls), before)
        self.lastDone("What is an elbow plot?")
        self.assertIn("Preference: I prefer short answers.", self.provider.lastSystem)
        mixed = self.ask("Remember that I use MATLAB. How do I plot clusters?")
        self.assertEqual(ofType(mixed, "memory_saved")[0]["text"], "I use MATLAB.")
        self.assertTrue(ofType(mixed, "token"))

    def testMemoryViewEndpoints(self):
        url = f"/api/spaces/{self.spaceId}/tutor/memory"
        added = self.client.post(url, json={"kind": "note", "text": "Lecture 4 uses mu for centroids"}).json()
        memId = added["item"]["id"]
        self.assertTrue(added["added"])
        refused = self.client.post(url, json={"kind": "good-answer", "text": "not from the form"})
        self.assertEqual(refused.status_code, 422)
        pinned = self.client.patch(f"{url}/{memId}", json={"pinned": True}).json()
        self.assertTrue(pinned["item"]["pinned"])
        edited = self.client.patch(f"{url}/{memId}", json={"text": "Lecture 4 writes mu_k"}).json()
        self.assertEqual(edited["item"]["text"], "Lecture 4 writes mu_k")
        found = self.client.get(url, params={"q": "note"}).json()
        self.assertEqual(found["matches"], 1)
        self.assertEqual(self.client.get(url, params={"q": "zzz"}).json()["matches"], 0)
        exported = self.client.get(f"{url}/export")
        self.assertIn("tutor-memory.json", exported.headers["content-disposition"])
        self.assertEqual(exported.json()["v"], 1)
        self.assertEqual(self.client.delete(f"{url}/{memId}").status_code, 200)
        self.assertEqual(self.client.delete(f"{url}/{memId}").status_code, 404)
        self.client.post(url, json={"kind": "preference", "text": "Use small numbers"})
        self.assertEqual(self.client.post(f"{url}/forget").json()["deleted"], 1)
        self.assertEqual(self.client.get(url).json()["count"], 0)

    def testCompareIsBlindUntilTheVote(self):
        response = self.client.post(f"/api/spaces/{self.spaceId}/tutor/compare", json={"text": "Explain inertia"})
        events = sseEvents(response)
        sides = []
        for event in ofType(events, "compare_side"):
            sides.append(event["side"])
        self.assertEqual(sides, ["A", "B"])
        self.assertNotIn("fake-", response.text)
        for event in events:
            self.assertNotIn("model", event)
        done = ofType(events, "done")[0]
        streamed = []
        for call in self.provider.calls:
            if call[1] == "stream":
                streamed.append(call[0])
        self.assertEqual(len(set(streamed[-2:])), 2)
        self.assertIn("fake-tutor:8b", streamed[-2:])
        voteUrl = f"/api/tutor/compare/{done['compare_id']}/vote"
        result = self.client.post(voteUrl, json={"vote": "B"}).json()
        self.assertEqual([result["a_model"], result["b_model"]], streamed[-2:])
        self.assertEqual(result["winner"], result["b_model"])
        self.assertEqual(self.client.post(voteUrl, json={"vote": "A"}).status_code, 409)
        messages = self.client.get(f"/api/spaces/{self.spaceId}/messages").json()
        self.assertEqual(messages[-1]["content"], done["content_b"])
        board = self.client.get("/api/tutor/board").json()
        games = 0
        for row in board["models"]:
            games += row["games"]
        self.assertEqual(games, 2)

    def testDrawItReturnsValidatedData(self):
        response = self.client.post(f"/api/spaces/{self.spaceId}/tutor/draw", json={"focus": "the sigmoid curve"})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["spec"]["type"], "function")
        self.assertEqual(len(data["spec"]["points"]), 200)
        self.assertEqual(data["content"], f"I drew a function chart: {data['spec']['title']}.")
        flow = self.client.post(f"/api/spaces/{self.spaceId}/tutor/draw", json={"focus": "the training loop"}).json()
        self.assertEqual(flow["spec"]["edges"], [[0, 1, "first"], [1, 2, "then"]])
        bad = self.client.post(f"/api/spaces/{self.spaceId}/tutor/draw", json={"focus": "x"})
        self.assertEqual(bad.status_code, 200)

    def testDrawItRejectsBadFormulas(self):
        def evil(request):
            return {"type": "function", "title": "Bad", "expr": "__import__('os')", "x": [0, 1]}
        self.provider.responders["DrawSpec"] = evil
        response = self.client.post(f"/api/spaces/{self.spaceId}/tutor/draw", json={"focus": "anything"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "I couldn't draw that; try describing it more simply.")

    def testQuickActionChips(self):
        chips = self.client.get(f"/api/spaces/{self.spaceId}/tutor/quick").json()["chips"]
        labels = []
        kinds = {}
        for chip in chips:
            labels.append(chip["label"])
            kinds[chip["label"]] = chip
        self.assertIn("Draw it", labels)
        self.assertEqual(kinds["Draw it"]["kind"], "draw")
        quiz = None
        for chip in chips:
            if chip["kind"] == "quiz":
                quiz = chip
        done = self.lastDone(quiz["label"], chip=quiz["id"])
        self.assertEqual(done["mode"], "quiz")
        self.assertIn("The student pressed the quick action", self.provider.lastSystem)


if __name__ == "__main__":
    unittest.main()
