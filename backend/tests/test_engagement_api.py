#the engagement api through http, feedback, profile, corrections, insights, export, delete and retention
import unittest

from learnanything import app as appModule
from testing import AppTestCase


class TestEngagementApi(AppTestCase, unittest.TestCase):

    def setUp(self):
        #the coordinator registers the area in app.py, the test adds it for itself
        shipped = appModule.apiAreas
        appModule.apiAreas = shipped + ("learnanything.api.engagement",)
        self.addCleanup(setattr, appModule, "apiAreas", shipped)
        self.startApp()
        space = self.client.post("/api/spaces", json={"title": "Stats", "goal": "Learn"}).json()
        self.spaceId = space["id"]
        self.base = f"/api/spaces/{self.spaceId}/engagement"
        db = self.client.app.state.ctx.db
        stamp = 1000.0
        db.execute("INSERT INTO concepts(id, space_id, name, key, created_at) VALUES ('c1',?,'Mean','mean',?)",
                   (self.spaceId, stamp))
        db.execute("INSERT INTO mastery(concept_id, space_id, attempts, correct) VALUES ('c1',?,4,0)", (self.spaceId,))

    def testFeedbackThenProfileThenInsights(self):
        body = {"target": {"kind": "section", "id": "sec1", "unitId": "u1", "conceptId": "c1"}, "verdict": "down",
                "note": "too fast"}
        response = self.client.post(f"{self.base}/feedback", json=body)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["feedback"]["verdict"], "down")
        profile = self.client.get(f"{self.base}/profile").json()
        self.assertEqual(profile["struggling"][0]["name"], "Mean")
        self.assertEqual(profile["struggling"][0]["evidence"], "demonstrated")
        result = self.client.get(f"{self.base}/insights").json()
        self.assertEqual(result["reviseNext"][0]["name"], "Mean")
        self.assertEqual(self.client.get(f"{self.base}/timeline").json()["items"][0]["kind"], "feedback")

    def testBadInputIs422Or404(self):
        bad = {"target": {"kind": "nope", "id": "x"}, "verdict": "up"}
        self.assertEqual(self.client.post(f"{self.base}/feedback", json=bad).status_code, 422)
        self.assertEqual(self.client.post(f"{self.base}/events", json={"kind": "spy"}).status_code, 422)
        self.assertEqual(self.client.get("/api/spaces/zzz/engagement/profile").status_code, 404)
        missing = {"conceptId": "zzz", "state": "gap"}
        self.assertEqual(self.client.post(f"{self.base}/correct", json=missing).status_code, 404)

    def testCorrectionChangesTheProfile(self):
        self.client.post(f"{self.base}/correct", json={"conceptId": "c1", "state": "understood"})
        profile = self.client.get(f"{self.base}/profile").json()
        self.assertEqual(profile["struggling"], [])
        self.assertTrue(profile["understood"][0]["corrected"])

    def testEventsExportAndConfirmedDelete(self):
        self.client.post(f"{self.base}/events", json={"kind": "question", "payload": {"text": "why"}})
        exported = self.client.get(f"{self.base}/export")
        self.assertIn("attachment", exported.headers["content-disposition"])
        self.assertEqual(exported.json()["events"][0]["kind"], "question")
        refused = self.client.post(f"{self.base}/delete", json={"kind": "events"})
        self.assertEqual(refused.status_code, 409)
        self.assertEqual(len(self.client.get(f"{self.base}/export").json()["events"]), 1)
        done = self.client.post(f"{self.base}/delete", json={"kind": "events", "confirm": True}).json()
        self.assertEqual(done["deleted"], 1)
        everything = self.client.post(f"{self.base}/delete", json={"confirm": True}).json()
        self.assertTrue(everything["ok"])
        self.assertEqual(self.client.get(f"{self.base}/export").json()["mastery"], [])

    def testRetentionSetting(self):
        self.assertEqual(self.client.get("/api/engagement/settings").json()["retentionDays"], 0)
        saved = self.client.put("/api/engagement/settings", json={"retentionDays": 90}).json()
        self.assertEqual(saved["retentionDays"], 90)
        self.assertEqual(self.client.put("/api/engagement/settings", json={"retentionDays": 7}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
