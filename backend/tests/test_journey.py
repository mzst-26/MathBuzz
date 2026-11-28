#end to end student journeys through the http api with the deterministic fake model
import io
import json
import unittest

from testing import AppTestCase
from testing import makePdf
from testing import sseEvents
from testing import waitJobs

notes = """# Bayesian classification

## Bayes theorem
The posterior probability combines the likelihood and the prior. Posterior = likelihood × prior / evidence.
A classifier picks the class with the highest posterior probability.

## Gaussian likelihood
Each class is modelled with a Gaussian likelihood defined by a mean and a covariance matrix.
The covariance describes the spread and correlation of the features.

## Naive Bayes
Naive Bayes assumes features are conditionally independent given the class, so the covariance is diagonal.
"""
lessonStrategies = {"intuition", "worked_example", "analogy", "formal"}


class TestJourney(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    #a new space
    def makeSpace(self, goal=""):
        return self.client.post("/api/spaces", json={"title": "New space", "goal": goal}).json()

    #the space with a plan for a goal, the planning job has finished
    def plannedSpace(self, goal):
        space = self.makeSpace()
        self.client.post(f"/api/spaces/{space['id']}/plan", json={"goal": goal})
        waitJobs(self.client, space["id"])
        return space

    def testConversationFirstBuildsAPlan(self):
        space = self.makeSpace()
        response = self.client.post(f"/api/spaces/{space['id']}/chat",
                                    json={"text": "I want to learn linear regression from scratch"})
        events = sseEvents(response)
        kinds = []
        tokens = ""
        for event in events:
            kinds.append(event["type"])
            if event["type"] == "token":
                tokens += event["text"]
        self.assertIn("space", kinds)
        self.assertIn("plan_started", kinds)
        self.assertIn("done", kinds)
        self.assertEqual(kinds[-1], "end")
        self.assertTrue(tokens)
        waitJobs(self.client, space["id"])
        conceptMap = self.client.get(f"/api/spaces/{space['id']}/map").json()
        self.assertGreaterEqual(len(conceptMap["concepts"]), 3)
        self.assertTrue(conceptMap["edges"], "prerequisites should link concepts")
        self.assertEqual(conceptMap["next"]["kind"], "learn")
        loaded = self.client.get(f"/api/spaces/{space['id']}").json()
        self.assertNotEqual(loaded["title"], "New space")
        self.assertTrue(loaded["goal"])
        messages = self.client.get(f"/api/spaces/{space['id']}/messages").json()
        roles = []
        for item in messages:
            roles.append(item["role"])
        self.assertEqual(roles, ["user", "assistant"])

    def testUploadIndexSearchAndCite(self):
        space = self.makeSpace("Understand Bayesian classifiers")
        pdfText = ["Gaussian mixture models\nThe EM algorithm alternates expectation and maximisation steps.",
                   "K-means clustering\nassigns points to the nearest centroid."]
        files = [("files", ("bayes.md", notes.encode(), "text/markdown")),
                 ("files", ("lecture.pdf", makePdf(pdfText), "application/pdf"))]
        results = self.client.post(f"/api/spaces/{space['id']}/documents", files=files).json()
        for result in results:
            self.assertTrue(result["ok"], results)
        waitJobs(self.client, space["id"], timeout=60)
        docs = self.client.get(f"/api/spaces/{space['id']}/documents").json()
        for doc in docs:
            self.assertEqual(doc["status"], "ready", docs)
        pdf = None
        for doc in docs:
            if doc["filename"] == "lecture.pdf":
                pdf = doc
        self.assertEqual(pdf["pages"], 2)
        found = self.client.get(f"/api/spaces/{space['id']}/search", params={"q": "covariance matrix"}).json()
        self.assertTrue(found)
        self.assertIn("covariance", found[0]["excerpt"].lower())
        em = self.client.get(f"/api/spaces/{space['id']}/search", params={"q": "expectation maximisation"}).json()
        #small pages merge into one chunk
        self.assertIn(em[0]["label"], ("lecture.pdf, p. 1", "lecture.pdf, pp. 1–2"))
        conceptMap = self.client.get(f"/api/spaces/{space['id']}/map").json()
        self.assertTrue(conceptMap["concepts"])
        traced = False
        for concept in conceptMap["concepts"]:
            if concept["sources"]:
                traced = True
        self.assertTrue(traced, "concepts must trace back to sources")
        question = {"text": "What does the covariance describe?"}
        response = self.client.post(f"/api/spaces/{space['id']}/chat", json=question)
        sources = []
        for event in sseEvents(response):
            if event["type"] == "sources":
                sources = event["sources"]
        self.assertTrue(sources)
        self.assertTrue(sources[0]["label"].startswith("bayes.md"))
        chunk = self.client.get(f"/api/chunks/{sources[0]['chunk_id']}").json()
        self.assertEqual(chunk["filename"], "bayes.md")
        #a duplicate upload is detected and a deleted document leaves the search
        duplicate = self.client.post(f"/api/spaces/{space['id']}/documents", files=[files[0]]).json()
        self.assertTrue(duplicate[0]["duplicate"])
        self.assertTrue(self.client.delete(f"/api/documents/{pdf['id']}").json()["ok"])
        after = self.client.get(f"/api/spaces/{space['id']}/search", params={"q": "expectation maximisation"}).json()
        for hit in after:
            self.assertNotEqual(hit["document_id"], pdf["id"])

    def testScannedPageGoesToTheVisionModel(self):
        from PIL import Image
        space = self.makeSpace()
        buffer = io.BytesIO()
        Image.new("RGB", (800, 1000), "white").save(buffer, format="PDF")
        files = [("files", ("scan.pdf", buffer.getvalue(), "application/pdf"))]
        self.client.post(f"/api/spaces/{space['id']}/documents", files=files)
        waitJobs(self.client, space["id"], timeout=60)
        doc = self.client.get(f"/api/spaces/{space['id']}/documents").json()[0]
        self.assertEqual(doc["status"], "ready", doc)
        hits = self.client.get(f"/api/spaces/{space['id']}/search", params={"q": "energy"}).json()
        self.assertTrue(hits, "the vision transcription should be indexed")

    def testSearchNeedsAQuery(self):
        space = self.makeSpace()
        self.assertEqual(self.client.get(f"/api/spaces/{space['id']}/search").status_code, 422)
        self.assertEqual(self.client.get("/api/spaces/nope/search", params={"q": "x"}).status_code, 404)
        self.assertEqual(self.client.get("/api/chunks/abc").status_code, 422)

    def testLessonPracticeMasteryAndReviewLoop(self):
        space = self.plannedSpace("Learn probability distributions basics")
        sid = space["id"]
        conceptId = self.client.get(f"/api/spaces/{sid}/next").json()["concept"]["id"]
        events = sseEvents(self.client.post(f"/api/spaces/{sid}/concepts/{conceptId}/lesson", json={}))
        done = None
        for event in events:
            if event["type"] == "done":
                done = event
        self.assertIn(done["strategy"], lessonStrategies)
        questions = self.client.post(f"/api/spaces/{sid}/concepts/{conceptId}/questions", json={"n": 3}).json()
        self.assertTrue(questions)
        types = set()
        for question in questions:
            self.assertNotIn("answer", question)
            self.assertNotIn("correct_index", question)
            types.add(question["type"])
        self.assertTrue({"mcq", "numeric", "short"} <= types)
        byType = {}
        for question in questions:
            byType[question["type"]] = question
        mcq = byType["mcq"]
        #the fake writes the correct option as the longest, a student who knows would find it
        right = 0
        for i in range(len(mcq["options"])):
            if len(mcq["options"][i]) > len(mcq["options"][right]):
                right = i
        wrong = 0
        if right == 0:
            wrong = 1
        answer = {"response": str(wrong), "confidence": 3}
        wrongResult = self.client.post(f"/api/questions/{mcq['id']}/answer", json=answer).json()
        self.assertEqual(wrongResult["score"], 0)
        self.assertTrue(wrongResult["learning"]["hypercorrection"])
        self.assertTrue(wrongResult["misconception"], "a distractor maps to a named misconception")
        again = self.client.post(f"/api/questions/{mcq['id']}/answer", json={"response": "0"})
        self.assertEqual(again.status_code, 409)
        #an active misconception blocks progress until it is addressed
        self.assertEqual(self.client.get(f"/api/spaces/{sid}/next").json()["kind"], "remediate")
        numeric = byType["numeric"]
        scored = self.client.post(f"/api/questions/{numeric['id']}/answer", json={"response": "42"}).json()
        self.assertEqual(scored["score"], 1)
        short = byType["short"]
        word = short["prompt"].split("why does ")[1].split()[0].lower()
        reply = {"response": f"{word} matters because it explains the behaviour"}
        good = self.client.post(f"/api/questions/{short['id']}/answer", json=reply).json()
        self.assertEqual(good["level"], "correct", good)
        #correct answers go on until the concept is mastered, a review card is scheduled
        event = None
        for i in range(8):
            more = self.client.post(f"/api/spaces/{sid}/concepts/{conceptId}/questions", json={"n": 3}).json()
            numeric = None
            for question in more:
                if question["type"] == "numeric":
                    numeric = question
            reply = {"response": "42", "confidence": 3}
            result = self.client.post(f"/api/questions/{numeric['id']}/answer", json=reply).json()
            if result["learning"]["event"] == "mastered":
                event = "mastered"
                break
        self.assertEqual(event, "mastered")
        progress = self.client.get(f"/api/spaces/{sid}/progress").json()
        self.assertEqual(progress["counts"].get("mastered"), 1)
        self.assertEqual(progress["upcoming"][0]["id"], conceptId)
        self.assertGreaterEqual(progress["calibration"]["3"]["n"], 1)
        statuses = []
        for item in progress["misconceptions"]:
            statuses.append(item["status"])
        self.assertIn("resolved", statuses)
        self.assertTrue(progress["strategies"], "the strategy of the lesson received a reward")
        exported = self.client.get(f"/api/spaces/{sid}/export")
        self.assertEqual(exported.status_code, 200)
        self.assertTrue(json.loads(exported.text)["attempts"])

    def testHintAndExplainBack(self):
        space = self.plannedSpace("Learn about tides")
        sid = space["id"]
        conceptId = self.client.get(f"/api/spaces/{sid}/next").json()["concept"]["id"]
        questions = self.client.post(f"/api/spaces/{sid}/concepts/{conceptId}/questions", json={"n": 3}).json()
        first = questions[0]
        self.assertIn("hint", self.client.get(f"/api/questions/{first['id']}/hint").json())
        self.assertEqual(self.client.get("/api/questions/nope/hint").status_code, 404)
        explained = self.client.post(f"/api/questions/{first['id']}/explain", json={"explanation": "because"})
        self.assertEqual(explained.status_code, 200)
        self.assertIn("feedback", explained.json())
        self.assertEqual(self.client.post("/api/questions/nope/explain", json={"explanation": "x"}).status_code, 404)

    def testFeedbackRewardsLessonStrategy(self):
        space = self.plannedSpace("Understand photosynthesis")
        sid = space["id"]
        conceptId = self.client.get(f"/api/spaces/{sid}/next").json()["concept"]["id"]
        url = f"/api/spaces/{sid}/concepts/{conceptId}/lesson"
        events = sseEvents(self.client.post(url, json={"strategy": "analogy"}))
        messageId = None
        for event in events:
            if event["type"] == "done":
                messageId = event["message_id"]
        body = {"message_id": messageId, "value": 1}
        self.assertTrue(self.client.post(f"/api/spaces/{sid}/feedback", json=body).json()["ok"])
        strategies = self.client.get(f"/api/spaces/{sid}/progress").json()["strategies"]
        self.assertEqual(strategies["analogy"]["alpha"], 2.0)
        missing = self.client.post(f"/api/spaces/{sid}/feedback", json={"message_id": "nope", "value": 1})
        self.assertEqual(missing.status_code, 404)

    def testStudentCanEditTheMap(self):
        space = self.plannedSpace("Learn calculus derivatives and integrals")
        sid = space["id"]
        found = self.client.get(f"/api/spaces/{sid}/map").json()
        a, b, c = found["concepts"][:3]
        self.client.patch(f"/api/concepts/{a['id']}", json={"name": "Limits (renamed)"})
        self.client.post("/api/concepts/merge", json={"keep": a["id"], "drop": b["id"]})
        after = self.client.get(f"/api/spaces/{sid}/map").json()
        names = []
        ids = set()
        for item in after["concepts"]:
            names.append(item["name"])
            ids.add(item["id"])
        self.assertIn("Limits (renamed)", names)
        self.assertNotIn(b["name"], names)
        for edge in after["edges"]:
            self.assertIn(edge["src"], ids)
            self.assertIn(edge["dst"], ids)
        self.client.delete(f"/api/concepts/{c['id']}")
        remaining = []
        for item in self.client.get(f"/api/spaces/{sid}/map").json()["concepts"]:
            remaining.append(item["id"])
        self.assertNotIn(c["id"], remaining)

    def testEdgesCanBeAddedAndRemoved(self):
        space = self.plannedSpace("Learn calculus derivatives and integrals")
        concepts = self.client.get(f"/api/spaces/{space['id']}/map").json()["concepts"]
        a = concepts[0]["id"]
        b = concepts[-1]["id"]
        self.assertTrue(self.client.post("/api/edges", json={"src": a, "dst": b}).json()["ok"])
        self.assertTrue(self.client.post("/api/edges", json={"src": a, "dst": b, "present": False}).json()["ok"])
        self.assertEqual(self.client.post("/api/edges", json={"src": a, "dst": "nope"}).status_code, 404)

    def testDeleteSpaceRemovesEverything(self):
        space = self.makeSpace()
        files = [("files", ("n.md", notes.encode(), "text/markdown"))]
        self.client.post(f"/api/spaces/{space['id']}/documents", files=files)
        waitJobs(self.client, space["id"])
        self.assertTrue(list(self.settings.uploadsDir().iterdir()))
        self.assertTrue(self.client.delete(f"/api/spaces/{space['id']}").json()["ok"])
        self.assertEqual(self.client.get(f"/api/spaces/{space['id']}").status_code, 404)
        self.assertEqual(list(self.settings.uploadsDir().iterdir()), [])

    def testSystemInfoListsTheFileTypes(self):
        info = self.client.get("/api/system").json()
        self.assertIn(".pdf", info["accepts"])
        self.assertIn("roles", info)
        self.assertIn("voice", info)
        self.assertEqual(self.client.post("/api/system/refresh").status_code, 200)

    def testSpaceListAndPatch(self):
        space = self.makeSpace("goal one")
        listed = self.client.get("/api/spaces").json()
        self.assertEqual(listed[0]["id"], space["id"])
        patched = self.client.patch(f"/api/spaces/{space['id']}", json={"title": "Renamed", "level": "advanced"})
        self.assertEqual(patched.json()["title"], "Renamed")
        self.assertEqual(patched.json()["profile"]["level"], "advanced")
        self.assertEqual(self.client.patch(f"/api/spaces/{space['id']}", json={"level": "wizard"}).status_code, 422)
