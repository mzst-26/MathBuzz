#tests for the assistant profile files, the schema, the merge of extends and the semantic checks
import copy
import json
import os
import unittest

from testing import tempFolder

from learnanything.assistants import load
from learnanything.assistants import quality
from learnanything.assistants.spec import roleNames
from learnanything.assistants.spec import sectionKinds
from learnanything.assistants.toolref import knownTools

expectedIds = ["general", "maths", "programming", "sciences", "physics", "chemistry", "biology", "languages",
               "humanities", "writing", "music", "art", "business", "exam"]


class TestProfileFiles(unittest.TestCase):

    #every shipped profile loads with no problems
    def testEveryProfileLoads(self):
        profiles = load.loadProfiles(refresh=True)
        for profileId in expectedIds:
            with self.subTest(profile=profileId):
                self.assertIn(profileId, profiles)
        self.assertEqual(load.allProblems(), {})

    #the science children carry the base rules once and their own on top
    def testExtendsMergesSciences(self):
        profiles = load.loadProfiles()
        physics = profiles["physics"]
        ids = []
        for rule in physics["teaching"]:
            ids.append(rule["id"])
        self.assertIn("sci.poe", ids)
        self.assertIn("phys.method", ids)
        self.assertNotIn("sci.levels", ids)
        self.assertEqual(ids.count("sci.units"), 1)
        chemistry = profiles["chemistry"]
        for rule in chemistry["teaching"]:
            if rule["id"] == "sci.levels":
                self.assertIn("macroscopic", rule["text"])
        kinds = []
        for check in physics["checks"]:
            kinds.append(check["kind"])
        self.assertIn("predict", kinds)
        self.assertIn("label", kinds)

    #rules are short and few for every role and section kind
    def testRuleLimits(self):
        for profile in load.loadProfiles().values():
            for rule in profile["teaching"]:
                with self.subTest(rule=rule["id"]):
                    self.assertLessEqual(len(rule["text"].split()), 25)
            for role in roleNames:
                for kind in sectionKinds:
                    self.assertLessEqual(len(load.rulesFor(profile, role, kind)), 6)

    #four to six quick actions and only known tools, actions and templates
    def testQuickActionsAndTools(self):
        for profile in load.loadProfiles().values():
            with self.subTest(profile=profile["id"]):
                count = len(profile["tutorQuickActions"])
                self.assertGreaterEqual(count, 4)
                self.assertLessEqual(count, 6)
                for ref in profile["tools"]:
                    entry = knownTools[ref["tool"]]
                    for action in ref["actions"]:
                        self.assertIn(action, entry["actions"])
                    for template in ref["templates"]:
                        self.assertIn(template, entry["templates"])
                for chip in profile["tutorQuickActions"]:
                    if chip["tool"]:
                        self.assertIn(chip["tool"], knownTools)

    #every lint a rule names exists
    def testLintNamesExist(self):
        for profile in load.loadProfiles().values():
            for rule in profile["teaching"]:
                if rule["lint"]:
                    self.assertIn(rule["lint"], quality.lintRegistry)

    #every profile has a workflow, misconceptions or general, avoid list and differences
    def testDescriptiveFields(self):
        for profile in load.loadProfiles().values():
            with self.subTest(profile=profile["id"]):
                self.assertGreater(len(profile["workflow"]), 2)
                self.assertGreater(len(profile["avoid"]), 0)
                self.assertGreaterEqual(len(profile["differences"]), 3)
                self.assertGreater(len(profile["creatorHints"]), 2)


class TestBadProfiles(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)
        source = os.path.join(load.profileFolder, "general.json")
        with open(source, encoding="utf-8") as f:
            self.general = json.load(f)
        self.write("general", self.general)

    def write(self, name, data):
        with open(self.folder / f"{name}.json", "w", encoding="utf-8") as f:
            json.dump(data, f)

    #a broken file is skipped and the rest still load
    def testBrokenFileSkipped(self):
        with open(self.folder / "broken.json", "w", encoding="utf-8") as f:
            f.write("{not json")
        with self.assertLogs("learnanything.assistants", level="WARNING"):
            profiles = load.loadProfiles(str(self.folder), refresh=True)
        self.assertEqual(list(profiles.keys()), ["general"])

    #an unknown tool template or too long a rule is reported and skipped
    def testSemanticProblemsSkipped(self):
        bad = copy.deepcopy(self.general)
        bad["id"] = "bad"
        bad["tools"] = [{"tool": "manim", "templates": ["notATemplate"]}]
        bad["teaching"][0]["text"] = "word " * 30
        self.write("bad", bad)
        problems = load.allProblems(str(self.folder))
        self.assertIn("bad", problems)
        text = " ".join(problems["bad"])
        self.assertIn("notATemplate", text)
        self.assertIn("more than 25 words", text)
        with self.assertLogs("learnanything.assistants", level="WARNING"):
            profiles = load.loadProfiles(str(self.folder), refresh=True)
        self.assertNotIn("bad", profiles)

    #a profile that extends a missing parent is skipped
    def testMissingParent(self):
        child = copy.deepcopy(self.general)
        child["id"] = "child"
        child["extends"] = "nothere"
        self.write("child", child)
        with self.assertLogs("learnanything.assistants", level="WARNING"):
            profiles = load.loadProfiles(str(self.folder), refresh=True)
        self.assertNotIn("child", profiles)

    #an unknown id falls back to general
    def testProfileByIdFallback(self):
        found = load.profileById("nothing")
        self.assertEqual(found["id"], "general")


if __name__ == "__main__":
    unittest.main()
