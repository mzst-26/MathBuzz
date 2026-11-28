#the learning preferences, their defaults and how a raw choice is cleaned
import unittest

from learnanything.core.schema import validate
from learnanything.learning.preferences import cleanPreferences
from learnanything.learning.preferences import defaultPreferences
from learnanything.learning.preferences import preferenceSchema
from learnanything.learning.preferences import withDefaults
from learnanything.modules.blueprint import cleanPrefs
from learnanything.modules.common import ModuleError


class TestPreferences(unittest.TestCase):

    def testDefaultsFitTheSchema(self):
        clean, errors = validate(preferenceSchema, dict(defaultPreferences))
        self.assertEqual(errors, [])
        self.assertEqual(defaultPreferences["pace"], "steady")
        self.assertEqual(defaultPreferences["sessionMinutes"], 30)

    def testEmptyChoicesGiveNothingAndNoErrors(self):
        prefs, errors = cleanPreferences({})
        self.assertEqual(prefs, {})
        self.assertEqual(errors, [])

    def testValidChoicesAreKeptAndMadeLowerCase(self):
        raw = {"pace": "Quick", "length": "short", "depth": "expert", "chunk": " small ", "detail": "RICH",
               "sessionMinutes": "45"}
        prefs, errors = cleanPreferences(raw)
        self.assertEqual(errors, [])
        self.assertEqual(prefs, {"pace": "quick", "length": "short", "depth": "expert", "chunk": "small",
                                 "detail": "rich", "sessionMinutes": 45})

    def testBadChoicesGiveOneErrorEach(self):
        prefs, errors = cleanPreferences({"pace": "fast", "sessionMinutes": 3, "chunk": "tiny"})
        self.assertEqual(prefs, {})
        self.assertEqual(len(errors), 3)
        self.assertIn("pace must be", errors[0])

    def testSessionMinutesNeedsAWholeNumberInRange(self):
        for bad in (4, 121, "abc", True, 12.5):
            prefs, errors = cleanPreferences({"sessionMinutes": bad})
            self.assertEqual(len(errors), 1, bad)
        prefs, errors = cleanPreferences({"sessionMinutes": 120})
        self.assertEqual(prefs["sessionMinutes"], 120)

    def testOldKeysKeepWorking(self):
        raw = {"code_language": "C++", "level": "beginner", "deadline": "2026-12-01"}
        prefs, errors = cleanPreferences(raw)
        self.assertEqual(errors, [])
        self.assertEqual(prefs, {"codeLanguage": "cpp", "level": "beginner", "deadline": "2026-12-01"})
        prefs, errors = cleanPreferences({"code_language": "auto"})
        self.assertEqual(prefs, {})

    def testOldKeysStillFailTheOldWay(self):
        self.assertEqual(cleanPreferences({"code_language": "cobol"})[1], ["Unsupported code language: cobol"])
        self.assertEqual(cleanPreferences({"level": "god"})[1], ["level must be beginner, intermediate or advanced"])
        self.assertEqual(cleanPreferences({"deadline": "soon"})[1], ["deadline must be a date written YYYY-MM-DD"])

    def testNotAnObjectIsAnError(self):
        self.assertEqual(len(cleanPreferences("pace")[1]), 1)

    def testWithDefaultsFillsEveryLearningField(self):
        full = withDefaults({"pace": "quick", "length": "nonsense"})
        self.assertEqual(full["pace"], "quick")
        self.assertEqual(full["length"], "standard")
        self.assertEqual(full["sessionMinutes"], 30)

    def testBlueprintStoresOldKeysAndTheNewChoicesOnlyWhenGiven(self):
        self.assertEqual(cleanPrefs({"level": "beginner"}), {"level": "beginner"})
        stored = cleanPrefs({"code_language": "python", "pace": "quick", "sessionMinutes": 20})
        self.assertEqual(stored, {"code_language": "python", "pace": "quick", "sessionMinutes": 20})
        with self.assertRaises(ModuleError):
            cleanPrefs({"code_language": "cobol"})
        with self.assertRaises(ModuleError):
            cleanPrefs({"pace": "warp"})


if __name__ == "__main__":
    unittest.main()
