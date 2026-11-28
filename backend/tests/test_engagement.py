#feedback, events, the learner profile, insights and the privacy controls of the engagement area
import json
import unittest

from learnanything.core.ids import now
from learnanything.db import Database
from learnanything.engagement import correctProfile
from learnanything.engagement import deleteLearnerData
from learnanything.engagement import exportLearnerData
from learnanything.engagement import insights
from learnanything.engagement import learnerProfile
from learnanything.engagement import profileSummary
from learnanything.engagement import pruneExpired
from learnanything.engagement import record
from learnanything.engagement import saveFeedback
from learnanything.engagement import timeline
from learnanything.engagement.store import setRetentionDays
from testing import tempFolder

day = 86400


#a database with one space and the given concepts as (id, name)
def seedDb(test, names):
    db = Database(tempFolder(test) / "t.db")
    stamp = now()
    db.execute("INSERT INTO spaces(id, title, created_at, updated_at) VALUES ('s1','Course',?,?)", (stamp, stamp))
    for i in range(len(names)):
        sql = "INSERT INTO concepts(id, space_id, name, key, position, created_at) VALUES (?,?,?,?,?,?)"
        db.execute(sql, (names[i][0], "s1", names[i][1], names[i][1].lower(), i, stamp))
    return db


#set the mastery numbers of a concept
def setMastery(db, conceptId, attempts, correct, card=None, due=None, exposures=0):
    sql = ("INSERT INTO mastery(concept_id, space_id, attempts, correct, exposures, card_json, due_at) "
           "VALUES (?,?,?,?,?,?,?)")
    db.execute(sql, (conceptId, "s1", attempts, correct, exposures, card, due))


#the ids of a profile list
def ids(items):
    found = []
    for item in items:
        found.append(item["conceptId"])
    return found


class TestProfile(unittest.TestCase):

    def setUp(self):
        self.db = seedDb(self, [("a", "Mean"), ("b", "Variance"), ("c", "Gaussian"), ("d", "Bayes")])

    def testEmptyProfileMarksGapsAsAssumed(self):
        profile = learnerProfile(self.db, "s1")
        self.assertEqual(ids(profile["gaps"]), ["a", "b", "c", "d"])
        self.assertEqual(profile["gaps"][0]["evidence"], "assumed")
        self.assertFalse(profile["gaps"][0]["corrected"])
        self.assertEqual(profile["recommendation"]["pace"], "steady")
        self.assertEqual(profile["recommendation"]["evidence"], "assumed")

    def testAnswersDecideUnderstoodAndStruggling(self):
        setMastery(self.db, "a", 5, 5)
        setMastery(self.db, "b", 4, 1)
        setMastery(self.db, "c", 0, 0, exposures=2)
        profile = learnerProfile(self.db, "s1")
        self.assertEqual(ids(profile["understood"]), ["a", "c"])
        self.assertEqual(profile["understood"][0]["evidence"], "demonstrated")
        self.assertEqual(profile["understood"][1]["evidence"], "assumed")
        self.assertEqual(ids(profile["struggling"]), ["b"])
        self.assertEqual(profile["struggling"][0]["evidence"], "demonstrated")
        self.assertEqual(ids(profile["gaps"]), ["d"])

    def testCorrectionOverridesAndCanBeCleared(self):
        setMastery(self.db, "b", 4, 1)
        self.assertIsNotNone(correctProfile(self.db, "s1", "b", "understood"))
        profile = learnerProfile(self.db, "s1")
        self.assertEqual(ids(profile["struggling"]), [])
        self.assertIn("b", ids(profile["understood"]))
        item = profile["understood"][0]
        self.assertTrue(item["corrected"])
        self.assertEqual(item["evidence"], "assumed")
        correctProfile(self.db, "s1", "b", "clear")
        self.assertEqual(ids(learnerProfile(self.db, "s1")["struggling"]), ["b"])
        self.assertIsNone(correctProfile(self.db, "s1", "nope", "gap"))
        self.assertIsNone(correctProfile(self.db, "s1", "a", "wizard"))

    def testRevisionDueFromMasteryDates(self):
        setMastery(self.db, "a", 5, 5, card="{}", due=now() - 3 * day)
        setMastery(self.db, "b", 5, 5, card="{}", due=now() + 3 * day)
        profile = learnerProfile(self.db, "s1")
        self.assertEqual(ids(profile["revisionDue"]), ["a"])
        self.assertIn("3 days", profile["revisionDue"][0]["why"])

    def testMisconceptionsMakeAConceptStruggle(self):
        sql = ("INSERT INTO misconceptions(id, space_id, concept_id, description, count, created_at) "
               "VALUES (?,?,?,?,?,?)")
        self.db.execute(sql, ("m1", "s1", "c", "variance is the mean", 3, now()))
        profile = learnerProfile(self.db, "s1")
        self.assertEqual(profile["misconceptions"][0]["name"], "Gaussian")
        self.assertEqual(ids(profile["struggling"]), ["c"])
        correctProfile(self.db, "s1", "c", "understood")
        self.assertEqual(learnerProfile(self.db, "s1")["misconceptions"], [])

    def testTutorRatingsCountTowardsTheProfile(self):
        stamp = now()
        for i in range(2):
            sql = "INSERT INTO messages(id, space_id, role, content, concept_id, created_at) VALUES (?,?,?,?,?,?)"
            self.db.execute(sql, (f"msg{i}", "s1", "assistant", "text", "d", stamp))
            sql = ("INSERT INTO tutor_ratings(id, space_id, model, rating, created_at, updated_at) "
                   "VALUES (?,?,?,?,?,?)")
            self.db.execute(sql, (f"msg{i}", "s1", "m", -1, stamp, stamp))
        profile = learnerProfile(self.db, "s1")
        self.assertEqual(ids(profile["struggling"]), ["d"])
        self.assertEqual(profile["struggling"][0]["evidence"], "assumed")
        self.assertIn("thumbs down", profile["struggling"][0]["why"])

    def testFeedbackOnAConceptCounts(self):
        target = {"kind": "step", "id": "st1", "unitId": "u1", "conceptId": "a"}
        saveFeedback(self.db, "s1", target, "down")
        self.assertEqual(ids(learnerProfile(self.db, "s1")["struggling"]), [])
        target["id"] = "st2"
        saveFeedback(self.db, "s1", target, "down")
        self.assertEqual(ids(learnerProfile(self.db, "s1")["struggling"]), ["a"])

    def testCuriousFromRepeatedQuestionsAndSelections(self):
        record(self.db, "s1", "question", {"text": "why divide by n", "conceptId": "b"})
        record(self.db, "s1", "selection", {"text": "sample variance", "conceptId": "b"})
        record(self.db, "s1", "question", {"text": "what is a prior"})
        record(self.db, "s1", "question", {"text": "What is a prior"})
        record(self.db, "s1", "view", {"text": "once"})
        topics = {}
        for item in learnerProfile(self.db, "s1")["curious"]:
            topics[item["topic"]] = item["count"]
        self.assertEqual(topics, {"Variance": 2, "what is a prior": 2})

    def testRecommendationFollowsAnswers(self):
        setMastery(self.db, "a", 4, 1)
        setMastery(self.db, "b", 4, 1)
        hard = learnerProfile(self.db, "s1")["recommendation"]
        self.assertEqual((hard["pace"], hard["chunk"], hard["difficulty"]), ("thorough", "small", "easier"))
        self.assertEqual(hard["evidence"], "demonstrated")
        self.assertTrue(hard["basis"])
        db = seedDb(self, [("a", "Mean")])
        setMastery(db, "a", 8, 8, card="{}", due=now() + day)
        easy = learnerProfile(db, "s1")["recommendation"]
        self.assertEqual((easy["pace"], easy["chunk"], easy["difficulty"]), ("quick", "large", "harder"))

    def testSummaryIsShortAndMarksAssumptions(self):
        setMastery(self.db, "a", 5, 5)
        setMastery(self.db, "c", 0, 0, exposures=1)
        text = profileSummary(self.db, "s1")
        self.assertIn("Understands: Mean, Gaussian (assumed).", text)
        self.assertIn("Suggested pace", text)
        self.assertLessEqual(len(profileSummary(self.db, "s1", 60)), 63)


class TestInsights(unittest.TestCase):

    def setUp(self):
        self.db = seedDb(self, [("a", "Mean"), ("b", "Variance"), ("c", "Gaussian"), ("d", "Bayes")])
        self.db.execute("INSERT INTO concept_edges(space_id, src, dst) VALUES ('s1','a','c')")
        self.db.execute("INSERT INTO concept_edges(space_id, src, dst) VALUES ('s1','b','c')")

    def testTeachNextNeedsUnderstoodPrerequisites(self):
        setMastery(self.db, "a", 5, 5)
        result = insights(self.db, "s1")
        names = []
        for item in result["teachNext"]:
            names.append(item["name"])
        self.assertEqual(names, ["Variance", "Bayes"])
        self.assertEqual(result["teachNext"][0]["action"], "teach")
        self.assertTrue(result["teachNext"][0]["reason"])

    def testReviseNextHasDueAndBlockingPrerequisites(self):
        setMastery(self.db, "a", 5, 5, card="{}", due=now() - day)
        setMastery(self.db, "b", 4, 0)
        result = insights(self.db, "s1")
        names = []
        for item in result["reviseNext"]:
            names.append(item["name"])
        self.assertEqual(names, ["Mean", "Variance"])
        self.assertEqual(result["repeatedDifficulties"][0]["name"], "Variance")

    def testRepeatedFailuresAndThumbsDown(self):
        stamp = now()
        self.db.execute("INSERT INTO units(id, space_id, position, title, created_at, updated_at) "
                        "VALUES ('u1','s1',1,'Unit One',?,?)", (stamp, stamp))
        sql = ("INSERT INTO exercises(id, space_id, unit_id, lang, title, prompt, created_at) "
               "VALUES ('e1','s1','u1','python','Sort it','p',?)")
        self.db.execute(sql, (stamp,))
        for i in range(3):
            self.db.execute("INSERT INTO exercise_attempts(id, space_id, exercise_id, code, passed, created_at) "
                            "VALUES (?, 's1','e1','x',0,?)", (f"x{i}", stamp))
            saveFeedback(self.db, "s1", {"kind": "section", "id": f"sec{i}", "unitId": "u1"}, "down")
        reasons = {}
        for item in insights(self.db, "s1")["repeatedDifficulties"]:
            reasons[item["name"]] = item["reason"]
        self.assertIn("3 attempts", reasons["Sort it"])
        self.assertIn("3 thumbs down", reasons["Unit One"])

    def testTimelineMergesSources(self):
        record(self.db, "s1", "question", {"text": "why"})
        saveFeedback(self.db, "s1", {"kind": "tutor", "id": "m1"}, "up", "nice")
        kinds = []
        for item in timeline(self.db, "s1"):
            kinds.append(item["kind"])
        self.assertEqual(sorted(kinds), ["feedback", "feedback", "question"])


class TestRecordAndFeedback(unittest.TestCase):

    def setUp(self):
        self.db = seedDb(self, [("a", "Mean")])

    def testUnknownKindsAndBadTargetsAreRefused(self):
        self.assertFalse(record(self.db, "s1", "spy", {}))
        self.assertIsNone(saveFeedback(self.db, "s1", {"kind": "banana", "id": "x"}, "up"))
        self.assertIsNone(saveFeedback(self.db, "s1", {"kind": "step", "id": ""}, "up"))
        self.assertIsNone(saveFeedback(self.db, "s1", {"kind": "step", "id": "x"}, "maybe"))

    def testSecondVerdictReplacesTheFirstAndNoteIsClipped(self):
        target = {"kind": "step", "id": "st1", "unitId": "u1"}
        saveFeedback(self.db, "s1", target, "up")
        saveFeedback(self.db, "s1", target, "down", "x" * 900)
        rows = self.db.all("SELECT verdict, note FROM feedback")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["verdict"], "down")
        self.assertEqual(len(rows[0]["note"]), 300)

    def testPayloadKeepsOnlySmallPlainValues(self):
        record(self.db, "s1", "question", {"text": "q" * 1000, "blob": {"a": 1}, "n": 3})
        row = self.db.one("SELECT kind, payload_json FROM events")
        self.assertEqual(row["kind"], "engagement.question")
        payload = json.loads(row["payload_json"])
        self.assertEqual(sorted(payload.keys()), ["n", "text"])
        self.assertEqual(len(payload["text"]), 300)


class TestPrivacy(unittest.TestCase):

    def setUp(self):
        self.db = seedDb(self, [("a", "Mean")])
        record(self.db, "s1", "question", {"text": "why"})
        record(self.db, "s1", "view", {"text": "page"})
        saveFeedback(self.db, "s1", {"kind": "step", "id": "st"}, "up")
        correctProfile(self.db, "s1", "a", "gap")
        setMastery(self.db, "a", 2, 1)
        self.db.logEvent("s1", "step_rated", {"x": 1})

    def testExportHoldsEverythingAsJson(self):
        data = exportLearnerData(self.db, "s1")
        text = json.dumps(data)
        self.assertEqual(len(data["events"]), 3)
        self.assertEqual(len(data["feedback"]), 1)
        self.assertEqual(data["corrections"][0]["state"], "gap")
        self.assertEqual(data["mastery"][0]["attempts"], 2)
        self.assertIn("profile", data)
        self.assertNotIn("step_rated", text)

    def testDeleteOneKindThenAll(self):
        self.assertEqual(deleteLearnerData(self.db, "s1", "question"), 1)
        self.assertEqual(len(exportLearnerData(self.db, "s1")["events"]), 2)
        self.assertEqual(deleteLearnerData(self.db, "s1", "corrections"), 1)
        self.assertIsNone(deleteLearnerData(self.db, "s1", "everything else"))
        self.assertTrue(deleteLearnerData(self.db, "s1") >= 3)
        data = exportLearnerData(self.db, "s1")
        self.assertEqual((data["events"], data["feedback"], data["mastery"]), ([], [], []))
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM concepts")["n"], 1)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM events WHERE kind='step_rated'")["n"], 1)

    def testDeleteOnlyTouchesItsSpace(self):
        stamp = now()
        sql = "INSERT INTO spaces(id, title, created_at, updated_at) VALUES ('s2','Other',?,?)"
        self.db.execute(sql, (stamp, stamp))
        record(self.db, "s2", "question", {"text": "other"})
        deleteLearnerData(self.db, "s1")
        self.assertEqual(len(exportLearnerData(self.db, "s2")["events"]), 1)

    def testRetentionPrunesOldRecordsOnly(self):
        self.assertEqual(pruneExpired(self.db), 0)
        old = now() - 100 * day
        self.db.execute("UPDATE events SET created_at=? WHERE kind='engagement.view'", (old,))
        self.db.execute("UPDATE events SET created_at=? WHERE kind='step_rated'", (old,))
        self.assertEqual(pruneExpired(self.db), 0)
        self.assertEqual(setRetentionDays(self.db, 90), 90)
        self.assertIsNone(setRetentionDays(self.db, 7))
        self.assertEqual(pruneExpired(self.db), 1)
        self.assertEqual(len(exportLearnerData(self.db, "s1")["events"]), 2)
        self.assertEqual(self.db.one("SELECT COUNT(*) AS n FROM events WHERE kind='step_rated'")["n"], 1)


if __name__ == "__main__":
    unittest.main()
