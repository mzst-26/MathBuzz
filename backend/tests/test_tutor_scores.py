#the tutor scoreboard, numbers from the Study Hub core.js run on the same rows
import unittest

from learnanything.tutor.models import autoLine
from learnanything.tutor.models import displayName
from learnanything.tutor.models import pickAuto
from learnanything.tutor.scores import bradleyTerry
from learnanything.tutor.scores import helpfulRate
from learnanything.tutor.scores import latestRatings
from learnanything.tutor.scores import median
from learnanything.tutor.scores import scoreboard

#the same rows the Study Hub vectors were made from
feedbackRows = [
    {"id": "r1", "model": "m-a", "rating": 1, "tok_per_s": 40},
    {"id": "r2", "model": "m-a", "rating": -1, "reasons": ["long"], "tok_per_s": 50},
    {"id": "r2", "model": "m-a", "rating": -1, "reasons": ["long", "hard"], "tok_per_s": 50},
    {"id": "r3", "model": "m-a", "rating": 1, "tok_per_s": 30},
    {"id": "r4", "model": "m-b", "rating": -1, "reasons": ["wrong"]},
    {"id": "r5", "model": "m-b", "rating": 1, "tok_per_s": 20},
    {"id": "r6", "model": "m-c", "rating": 0},
]
arenaRows = [
    {"a_model": "m-a", "b_model": "m-b", "vote": "A", "a_tok_per_s": 45, "b_tok_per_s": 22},
    {"a_model": "m-b", "b_model": "m-a", "vote": "B"},
    {"a_model": "m-a", "b_model": "m-c", "vote": "both"},
    {"a_model": "m-c", "b_model": "m-b", "vote": "neither"},
    {"a_model": "m-a", "b_model": "m-b", "vote": "A"},
    {"a_model": "m-a", "b_model": "m-b", "vote": "B", "a_tok_per_s": 35},
    {"a_model": "m-a", "b_model": "m-a", "vote": "A"},
    {"a_model": "m-a", "b_model": "m-b", "vote": "maybe"},
]
#core.js scoreboard(feedbackRows, arenaRows, ["m-a", "m-b", "m-c", "m-d"])
expected = {
    "m-a": {"up": 2, "down": 1, "n": 3, "rate": 0.5714285714285714, "games": 5, "wins": 3, "ties": 1,
            "winRate": 0.7, "strength": 1.4581133661773316, "elo": 1066, "speed": 40,
            "reasons": {"long": 1, "hard": 1}, "ratings": 8, "score": 0.5823062546284121},
    "m-b": {"up": 1, "down": 1, "n": 2, "rate": 0.5, "games": 5, "wins": 1, "ties": 1, "winRate": 0.3,
            "strength": 0.6858177307719582, "elo": 934, "speed": 21, "reasons": {"wrong": 1}, "ratings": 7,
            "score": 0.45340803108587346},
    "m-c": {"up": 0, "down": 0, "n": 0, "rate": 0.5, "games": 2, "wins": 0, "ties": 2, "winRate": 0.5,
            "strength": 0.9999999999999996, "elo": 1000, "speed": None, "reasons": {}, "ratings": 2, "score": 0.5},
    "m-d": {"up": 0, "down": 0, "n": 0, "rate": 0.5, "games": 0, "wins": 0, "ties": 0, "winRate": None,
            "strength": 1, "elo": 1000, "speed": None, "reasons": {}, "ratings": 0, "score": 0.5},
}


class TestScoreboard(unittest.TestCase):

    def testMatchesStudyHubVectors(self):
        board = scoreboard(feedbackRows, arenaRows, ["m-a", "m-b", "m-c", "m-d"])
        self.assertEqual(board["order"], ["m-a", "m-c", "m-d", "m-b"])
        for modelId in expected:
            for key in expected[modelId]:
                with self.subTest(model=modelId, key=key):
                    want = expected[modelId][key]
                    got = board["models"][modelId][key]
                    if isinstance(want, float):
                        self.assertAlmostEqual(got, want, places=12)
                    else:
                        self.assertEqual(got, want)

    def testEmptyBoardKeepsGivenOrder(self):
        board = scoreboard([], [], ["x", "y"])
        self.assertEqual(board["order"], ["x", "y"])
        self.assertEqual(board["models"]["x"]["score"], 0.5)
        self.assertEqual(board["models"]["x"]["elo"], 1000)
        self.assertIsNone(board["models"]["x"]["winRate"])

    def testModelsFromRowsAreAdded(self):
        board = scoreboard([{"id": "q", "model": "qwen3.5:9b", "rating": 1}], [], [])
        self.assertEqual(board["order"], ["qwen3.5:9b"])
        self.assertAlmostEqual(board["models"]["qwen3.5:9b"]["rate"], 3 / 5)

    def testHelpfulPrior(self):
        self.assertEqual(helpfulRate(0, 0), 0.5)
        self.assertAlmostEqual(helpfulRate(3, 4), 5 / 8)
        self.assertAlmostEqual(helpfulRate(10, 10), 12 / 14)

    def testBradleyTerryVector(self):
        games = [{"a": "p", "b": "q", "vote": "A"}, {"a": "p", "b": "q", "vote": "A"},
                 {"a": "q", "b": "r", "vote": "A"}, {"a": "r", "b": "p", "vote": "both"}]
        strength = bradleyTerry(["p", "q", "r"], games)
        self.assertAlmostEqual(strength["p"], 1.9612836807706329, places=12)
        self.assertAlmostEqual(strength["q"], 0.7882760742648515, places=12)
        self.assertAlmostEqual(strength["r"], 0.6580700245671788, places=12)

    def testMedian(self):
        self.assertEqual(median([3, 1, 2]), 2)
        self.assertEqual(median([4, 1, 3, 2]), 2.5)
        self.assertIsNone(median([]))
        self.assertEqual(median([1, None, float("nan"), 5]), 3)
        self.assertEqual(median([True, 4]), 4)

    def testLatestRatingWins(self):
        rows = latestRatings(feedbackRows)
        self.assertEqual(len(rows), 5)
        byId = {}
        for row in rows:
            byId[row["id"]] = row
        self.assertEqual(byId["r2"]["reasons"], ["long", "hard"])
        self.assertNotIn("r6", byId)


class TestAutoPick(unittest.TestCase):

    def testStudyHubVectors(self):
        many = []
        for i in range(12):
            rating = 1
            if i >= 9:
                rating = -1
            many.append({"id": f"k{i}", "model": "m-b", "rating": rating})
        rated = scoreboard(many, [], ["m-a", "m-b"])
        board = scoreboard(feedbackRows, arenaRows, ["m-a", "m-b", "m-c", "m-d"])
        self.assertEqual(pickAuto(rated, ["m-a", "m-b"], "m-a"), "m-b")
        self.assertEqual(pickAuto(board, ["m-a", "m-b"], "m-b"), "m-b")
        self.assertEqual(pickAuto(board, ["m-c"], "m-z"), "m-c")
        self.assertIsNone(pickAuto(board, [], "m-a"))

    def testAutoLine(self):
        board = scoreboard([], [], ["qwen3.5:9b"])
        line = autoLine(board, "qwen3.5:9b")
        self.assertEqual(line, "Auto uses Qwen3.5 9B: the default until a model has 10 ratings.")
        pinned = autoLine(board, "qwen3.5:9b", "gemma3:4b")
        self.assertEqual(pinned, 'You chose Gemma3 4B in the menu. Choose "Auto" to let the scores decide.')

    def testDisplayNames(self):
        self.assertEqual(displayName("qwen3.5:0.8b"), "Qwen3.5 0.8B")
        self.assertEqual(displayName("llama3.2:latest"), "Llama3.2")
        self.assertEqual(displayName("library/phi4:14b-q4_K_M"), "Phi4 14b-q4_K_M")


if __name__ == "__main__":
    unittest.main()
