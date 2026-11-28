#the tutor memory, commands, answer keys, adding, eviction and retrieval, vectors from the Study Hub core.js
import json
import unittest

from learnanything.core.ids import newId
from learnanything.core.ids import now
from learnanything.db import Database
from learnanything.tutor.memory import detectMemoryCommand
from learnanything.tutor.memory import memAdd
from learnanything.tutor.memory import memBlock
from learnanything.tutor.memory import memEvict
from learnanything.tutor.memory import memRetrieve
from learnanything.tutor.memory import memSanitize
from learnanything.tutor.memstore import MemoryStore
from testing import tempFolder

#message and the core.js result
commandVectors = [
    ("remember I find graphs easier", {"kind": "preference", "text": "I find graphs easier.", "only": True}),
    ("please remember that I am a CS student", {"kind": "fact-about-me", "text": "I am a CS student.", "only": True}),
    ("note that I use MATLAB. What is a GMM?", {"kind": "preference", "text": "I use MATLAB.", "only": False}),
    ("I prefer short answers", {"kind": "preference", "text": "I prefer short answers.", "only": True}),
    ("never use calculus", {"kind": "preference", "text": "never use calculus.", "only": True}),
    ("I'm a third year student", None),
    ("What is k-means?", None),
    ("remember: my exam is in May!", {"kind": "fact-about-me", "text": "my exam is in May.", "only": True}),
    ("can you remember this, my name is Sam?", {"kind": "fact-about-me", "text": "my name is Sam?.", "only": False}),
    ("Do not give me answers", {"kind": "preference", "text": "Do not give me answers.", "only": True}),
    ("remember x", None),
]


#the memory list the core.js vector built step by step
def builtItems():
    items = []
    steps = [
        ({"kind": "preference", "text": "I prefer short answers"}, 1000),
        ({"kind": "good-answer", "text": "Q: k means A: assign then update", "page": "u1", "step": "Clustering",
          "source": "feedback"}, 1001),
        ({"kind": "good-answer", "text": "Q: centroid A: mean of points", "page": "u1", "step": "Clustering",
          "source": "feedback"}, 1002),
        ({"kind": "good-answer", "text": "Q: elbow A: plot inertia", "page": "u1", "step": "Clustering",
          "source": "feedback"}, 1003),
        ({"kind": "preference", "text": "i prefer SHORT answers"}, 1004),
        ({"kind": "misconception", "text": "Thinks k-means finds the number of clusters itself", "page": "u1",
          "step": "Clustering"}, 1005),
        ({"kind": "note", "text": "Gaussian mixture uses soft assignment probabilities", "page": "u2"}, 1006),
        ({"kind": "fact-about-me", "text": "I am a CS student"}, 1007),
        ({"kind": "bogus", "text": "x"}, 1008),
    ]
    added = []
    for data, stamp in steps:
        items, item, isNew = memAdd(items, data, stamp)
        added.append(isNew)
    return items, added


class TestMemoryRules(unittest.TestCase):

    def testCommands(self):
        for message, want in commandVectors:
            with self.subTest(message=message):
                self.assertEqual(detectMemoryCommand(message), want)

    def testAnswerKeysAreNeverStored(self):
        text = memSanitize("The answer is forty two. Gradient descent moves downhill! Also abc here.",
                           ["forty two", "abc"])
        self.assertEqual(text, "Gradient descent moves downhill! Also abc here.")
        text = memSanitize("Q: what? A: The centroid is the mean of the cluster points. Fine.",
                           ["the centroid is the mean of the cluster points"])
        self.assertEqual(text, "Q: what? Fine.")

    def testAddKeepsTwoHelpfulAnswersPerStep(self):
        items, added = builtItems()
        texts = []
        for item in items:
            texts.append(item["text"])
        self.assertEqual(texts, ["I prefer short answers", "Q: centroid A: mean of points",
                                 "Q: elbow A: plot inertia", "Thinks k-means finds the number of clusters itself",
                                 "Gaussian mixture uses soft assignment probabilities", "I am a CS student"])
        self.assertFalse(added[4])
        self.assertFalse(added[8])
        self.assertEqual(items[0]["last"], 1004)

    def testRetrieveTiers(self):
        items, added = builtItems()
        found = []
        for item in memRetrieve(items, "gaussian mixture soft", "u1", "Clustering", 800):
            found.append(item["text"])
        want = ["I am a CS student", "I prefer short answers", "Thinks k-means finds the number of clusters itself",
                "Q: elbow A: plot inertia", "Q: centroid A: mean of points",
                "Gaussian mixture uses soft assignment probabilities"]
        self.assertEqual(found, want)
        small = []
        for item in memRetrieve(items, "", "u9", "", 100):
            small.append(item["text"])
        self.assertEqual(small, ["I am a CS student"])

    def testEvictLeastUsedUnpinned(self):
        items = []
        for i in range(6):
            last = None
            if i == 4:
                last = 50
            items.append({"id": f"e{i}", "kind": "note", "text": f"n{i}", "used": i % 3, "created": 10 - i,
                          "last": last, "pinned": i == 0})
        kept = []
        for item in memEvict(items, 3):
            kept.append(item["id"])
        self.assertEqual(kept, ["e0", "e2", "e5"])

    def testBlockIsFenced(self):
        items, added = builtItems()
        block = memBlock(items[:2], ["confuses k with the number of points"])
        self.assertIn("- Preference: I prefer short answers", block)
        self.assertIn('- An answer that helped before: "Q: centroid A: mean of points"', block)
        self.assertIn("- From the learning record: confuses k with the number of points", block)
        self.assertIn("MEMORY", block)
        self.assertEqual(memBlock([]), "")


class TestMemoryStore(unittest.TestCase):

    def setUp(self):
        self.db = Database(tempFolder(self) / "la.db")
        self.spaceId = self.makeSpace()
        self.store = MemoryStore(self.db)

    def makeSpace(self):
        spaceId = newId()
        self.db.execute("INSERT INTO spaces(id, title, goal, created_at, updated_at) VALUES (?,?,?,?,?)",
                        (spaceId, "Module", "Learn clustering", now(), now()))
        return spaceId

    def testPreferencesAreSharedAndNotesStayInTheirModule(self):
        other = self.makeSpace()
        self.store.add(self.spaceId, {"kind": "preference", "text": "I prefer short answers"})
        self.store.add(self.spaceId, {"kind": "note", "text": "Use the lecture 4 notation", "page": "u1"})
        mine = self.store.items(self.spaceId)
        theirs = self.store.items(other)
        self.assertEqual(len(mine), 2)
        self.assertEqual(len(theirs), 1)
        self.assertEqual(theirs[0]["kind"], "preference")

    def testQuestionAnswerKeysAreDropped(self):
        data = {"options": [{"text": "The mean of the assigned points", "correct": True},
                            {"text": "The median", "correct": False}], "answer": "mean of the assigned points"}
        self.db.execute("INSERT INTO concepts(id, space_id, name, key, created_at) VALUES (?,?,?,?,?)",
                        ("c1", self.spaceId, "Centroid", "centroid", now()))
        self.db.execute("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, created_at) "
                        "VALUES (?,?,?,?,?,?,?)", ("q1", self.spaceId, "c1", "mcq", "What is a centroid?",
                                                   json.dumps(data), now()))
        item, added = self.store.add(self.spaceId, {"kind": "note", "text": "It is the mean of the assigned points. "
                                                    "Clusters are groups."})
        self.assertEqual(item["text"], "Clusters are groups.")
        item, added = self.store.add(self.spaceId, {"kind": "note", "text": "The mean of the assigned points."})
        self.assertIsNone(item)
        edited = self.store.update(self.spaceId, self.store.items(self.spaceId)[0]["id"],
                                   text="Centroid: the mean of the assigned points. Easy.")
        self.assertEqual(edited["text"], "Easy.")

    def testCapEvictsLeastUsedUnpinned(self):
        first, added = self.store.add(self.spaceId, {"kind": "note", "text": "note number zero"}, now=1)
        self.store.update(self.spaceId, first["id"], pinned=True)
        rows = []
        for i in range(1, 501):
            rows.append((f"n{i}", self.spaceId, "note", f"note {i}", "user", "", "", 0, None, 0, i + 1))
        for row in rows:
            self.db.execute("INSERT INTO tutor_memory(id, space_id, kind, text, source, page, step, used, last, "
                            "pinned, created) VALUES (?,?,?,?,?,?,?,?,?,?,?)", row)
        self.store.touch(["n1"])
        self.store.add(self.spaceId, {"kind": "note", "text": "the newest note"}, now=10000)
        ids = set()
        for item in self.store.items(self.spaceId):
            ids.add(item["id"])
        self.assertEqual(len(ids), 500)
        self.assertIn(first["id"], ids)
        self.assertIn("n1", ids)
        self.assertNotIn("n2", ids)
        self.assertNotIn("n3", ids)

    def testPinDeleteForget(self):
        item, added = self.store.add(self.spaceId, {"kind": "note", "text": "keep this"})
        self.assertTrue(self.store.update(self.spaceId, item["id"], pinned=True)["pinned"])
        self.assertTrue(self.store.delete(self.spaceId, item["id"]))
        self.assertFalse(self.store.delete(self.spaceId, item["id"]))
        self.store.add(self.spaceId, {"kind": "preference", "text": "short answers please"})
        self.assertEqual(self.store.forget(self.spaceId), 1)
        self.assertEqual(self.store.items(self.spaceId), [])


if __name__ == "__main__":
    unittest.main()
