#automatic adjustments of the tutor, counts and rules from the Study Hub core.js vectors
import unittest

from learnanything.tutor.adapt import adaptFor
from learnanything.tutor.adapt import feedbackPreferences
from learnanything.tutor.adapt import modelSettings
from learnanything.tutor.adapt import ruleTexts


#the rows the Study Hub vectors were made from
def adaptRows():
    rows = []
    for i in range(3):
        rows.append({"id": f"a{i}", "model": "m-a", "rating": -1, "reasons": ["long", "wrong"], "t": 100 + i})
    rows.append({"id": "a9", "model": "m-a", "rating": -1, "reasons": ["hard"], "t": 50})
    rows.append({"id": "a10", "model": "m-a", "rating": -1, "reasons": ["hard", "bogus"], "t": 200})
    rows.append({"id": "a11", "model": "m-b", "rating": -1, "reasons": ["hard"], "t": 200})
    rows.append({"id": "a12", "model": "m-a", "rating": 1, "reasons": ["hard"], "t": 200})
    return rows


class TestAdapt(unittest.TestCase):

    def testThreeSameReasonsChangeTheSettings(self):
        adapt = adaptFor(adaptRows(), "m-a", 0)
        self.assertEqual(adapt["counts"], {"long": 3, "wrong": 3, "hard": 2})
        self.assertEqual(adapt["maxNewFactor"], 0.6)
        self.assertEqual(adapt["tempDelta"], -0.15)
        self.assertEqual(adapt["extra"], [ruleTexts["long"][0], ruleTexts["wrong"][0]])
        reasons = []
        for rule in adapt["rules"]:
            reasons.append((rule["reason"], rule["n"]))
        self.assertEqual(reasons, [("long", 3), ("wrong", 3)])
        self.assertEqual(adapt["rules"][1]["action"], "lower temperature (-0.15), admit uncertainty")

    def testResetTimeDropsOlderRatings(self):
        adapt = adaptFor(adaptRows(), "m-a", 101)
        self.assertEqual(adapt["counts"], {"long": 2, "wrong": 2, "hard": 1})
        self.assertEqual(adapt["rules"], [])
        self.assertEqual(adapt["maxNewFactor"], 1)
        self.assertEqual(adapt["tempDelta"], 0)

    def testSettingsAreClamped(self):
        adapt = adaptFor(adaptRows(), "m-a", 0)
        settings = modelSettings(0.2, 350, adapt)
        self.assertAlmostEqual(settings["temperature"], 0.1)
        self.assertEqual(settings["maxTokens"], 210)
        self.assertEqual(len(settings["extra"]), 2)
        plain = modelSettings(0.5, 1500, None)
        self.assertEqual(plain, {"temperature": 0.5, "maxTokens": 1500, "extra": []})
        wild = modelSettings(0.5, 100, {"maxNewFactor": 0.01, "tempDelta": -5, "extra": ["x" * 500] * 9})
        self.assertEqual(wild["maxTokens"], 100)
        self.assertAlmostEqual(wild["temperature"], 0.1)
        self.assertEqual(len(wild["extra"]), 6)
        self.assertEqual(len(wild["extra"][0]), 200)

    def testCrossModelPreferences(self):
        prefs = feedbackPreferences(adaptRows())
        keys = []
        for pref in prefs:
            keys.append(pref["key"])
        self.assertEqual(keys, ["long", "hard"])


if __name__ == "__main__":
    unittest.main()
