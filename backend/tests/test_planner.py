#the build planner, sizes from the learning preferences, the computer and the models behind them
import unittest
from unittest import mock

from learnanything.ai import planner
from learnanything.ai.planner import applyOutlineBudget
from learnanything.ai.planner import outlineBudgetText
from learnanything.ai.planner import planBuild
from learnanything.ai.planner import trimUnits
from learnanything.refine.resources import LocalModel
from learnanything.refine.resources import gb

roleNames = ("blueprint", "outline", "section", "checks", "tutor", "refineExplain", "refineDesign", "refineCode",
             "judge", "summary", "research", "embed")


#a computer with this much free memory and these installed models
def machine(freeGb, models):
    return {"freeBytes": int(freeGb * gb), "totalBytes": int(freeGb * gb) * 2, "models": models}


def laptop():
    return machine(24, [LocalModel("qwen3:4b", int(2.5 * gb), 4.0), LocalModel("gemma:9b", int(5.5 * gb), 9.0),
                        LocalModel("qwen-coder:7b", int(4.5 * gb), 7.0, kind="coder"),
                        LocalModel("bge-m3", int(0.5 * gb), 0.5, kind="embed")])


#an outline of n teaching sections, a cheat sheet and a quiz
def outlineOf(n, code=False):
    sections = []
    for i in range(n):
        kind = "teach"
        if code and i == n - 1:
            kind = "code"
        sections.append({"id": f"s{i}", "nav": f"S{i}", "kind": kind, "heading": f"Point {i}", "focus": "Teach it.",
                         "steps": ["a", "b", "c", "d"]})
    sections.append({"id": "cheat", "nav": "Cheat", "kind": "cheatsheet", "heading": "Cheat sheet"})
    sections.append({"id": "quiz", "nav": "Quiz", "kind": "quiz", "heading": "Check yourself"})
    return {"title": "T", "lead": "L", "sections": sections}


class TestPlanSize(unittest.TestCase):

    def testDefaultsMatchTheOldCourseShape(self):
        plan = planBuild({}, None)
        self.assertEqual(plan["units"], 6)
        self.assertEqual(plan["sectionsPerUnit"], 4)
        self.assertEqual(plan["stepsPerSection"], 3)
        self.assertEqual(plan["wordsPerStep"], 110)
        self.assertEqual(plan["quality"], "balanced")
        self.assertEqual(plan["firstReady"], "unit1-section1")
        self.assertTrue(plan["deeperLater"])

    def testLengthSetsTheNumberOfUnits(self):
        short = planBuild({"length": "short"}, None)["units"]
        standard = planBuild({"length": "standard"}, None)["units"]
        extensive = planBuild({"length": "extensive"}, None)["units"]
        self.assertTrue(short < standard < extensive)
        self.assertEqual(short, 3)
        self.assertTrue(extensive <= 10)

    def testNeverFewerThanThreeNorMoreThanTenUnits(self):
        self.assertEqual(planBuild({"length": "short", "depth": "overview"}, None)["units"], 3)
        self.assertEqual(planBuild({"length": "extensive", "depth": "expert"}, None)["units"], 10)

    def testQuickIsSmallerThanThoroughAndTheQualityFollows(self):
        quick = planBuild({"pace": "quick"}, None)
        thorough = planBuild({"pace": "thorough"}, None)
        self.assertTrue(quick["sectionsPerUnit"] < thorough["sectionsPerUnit"])
        self.assertEqual(quick["quality"], "fast")
        self.assertEqual(thorough["quality"], "best")
        self.assertFalse(quick["deeperLater"])

    def testShortCourseHasNoDeeperMaterial(self):
        plan = planBuild({"length": "short"}, None)
        self.assertFalse(plan["deeperLater"])
        self.assertEqual(plan["extraSections"], 0)

    def testChunkAndDetailSetTheWordsOfAStep(self):
        small = planBuild({"chunk": "small", "detail": "light"}, None)
        large = planBuild({"chunk": "large", "detail": "rich"}, None)
        self.assertTrue(small["wordsPerStep"] < planBuild({}, None)["wordsPerStep"] < large["wordsPerStep"])
        self.assertTrue(small["stepsPerSection"] < large["stepsPerSection"])

    def testSessionMinutesLimitTheSectionsOfAUnit(self):
        short = planBuild({"sessionMinutes": 10}, None)
        long = planBuild({"sessionMinutes": 90}, None)
        self.assertTrue(short["sectionsPerUnit"] < long["sectionsPerUnit"])
        self.assertTrue(short["sectionsPerUnit"] >= 1)
        self.assertTrue(planBuild({"sessionMinutes": 5}, None)["estimate"]["minutesPerUnit"] <= 10)

    def testTheProfileHintFillsOnlyWhatTheLearnerLeftOut(self):
        hint = {"pace": "quick", "chunk": "small", "difficulty": "easy"}
        plan = planBuild({}, None, hint)
        self.assertEqual(plan["quality"], "fast")
        self.assertEqual(plan["stepsPerSection"], 2)
        own = planBuild({"pace": "thorough", "chunk": "large"}, None, hint)
        self.assertEqual(own["quality"], "best")
        self.assertEqual(own["stepsPerSection"], 4)
        self.assertEqual(planBuild({}, None, {"pace": "bogus"})["quality"], "balanced")

    def testBadPreferencesFallBackToDefaults(self):
        self.assertEqual(planBuild({"pace": "warp", "sessionMinutes": 9999}, None)["units"], 6)

    def testTheEstimateGrowsWithTheCourse(self):
        small = planBuild({"length": "short", "pace": "quick"}, laptop())["estimate"]
        big = planBuild({"length": "extensive", "pace": "thorough"}, laptop())["estimate"]
        self.assertTrue(small["firstLessonMinutes"] <= big["firstLessonMinutes"])
        self.assertTrue(small["totalMinutes"] < big["totalMinutes"])
        self.assertTrue(small["firstLessonMinutes"] >= 1)


class TestPlanModels(unittest.TestCase):

    def testNoModelsGiveAnEmptyChoice(self):
        self.assertEqual(planBuild({}, machine(16, []))["models"], {})
        self.assertEqual(planBuild({}, None)["models"], {})

    def testBuiltInChoiceFillsEveryRoleAndPrefersAFittingModel(self):
        with mock.patch.object(planner, "pickModel", None):
            plan = planBuild({"pace": "steady"}, laptop())
        models = plan["models"]
        for role in roleNames:
            self.assertIn(role, models, role)
        self.assertEqual(models["embed"], "bge-m3")
        self.assertEqual(models["refineCode"], "qwen-coder:7b")
        self.assertEqual(models["section"], "gemma:9b")

    def testQuickUsesTheSmallModelsOnly(self):
        with mock.patch.object(planner, "pickModel", None):
            plan = planBuild({"pace": "quick"}, laptop())
        self.assertEqual(plan["models"]["section"], "qwen3:4b")
        self.assertEqual(plan["quality"], "fast")

    def testLittleMemoryChoosesTheSmallestThatFits(self):
        small = machine(6.5, [LocalModel("qwen3:4b", int(2.5 * gb), 4.0), LocalModel("big:30b", 18 * gb, 30.0)])
        with mock.patch.object(planner, "pickModel", None):
            plan = planBuild({"pace": "thorough"}, small)
        self.assertEqual(plan["quality"], "balanced")
        self.assertEqual(plan["models"]["section"], "qwen3:4b")
        tiny = machine(2, [LocalModel("qwen3:4b", int(2.5 * gb), 4.0)])
        self.assertEqual(planBuild({"pace": "thorough"}, tiny)["quality"], "fast")

    def testTheTierTableIsUsedWhenItIsThere(self):
        asked = []

        def fakePick(role, available, freeBytes, quality):
            asked.append((role, quality))
            if role == "section":
                return "qwen3:4b"
            return None

        with mock.patch.object(planner, "pickModel", fakePick):
            plan = planBuild({"pace": "quick"}, laptop())
        self.assertEqual(plan["models"]["section"], "qwen3:4b")
        self.assertIn(("section", "fast"), asked)
        #a role the table cannot fill still gets a model from the built in choice
        self.assertIn("blueprint", plan["models"])

    def testABrokenTierTableNeverStopsThePlan(self):
        def broken(role, available, freeBytes, quality):
            raise RuntimeError("bad table")

        with mock.patch.object(planner, "pickModel", broken):
            with self.assertLogs("learnanything.planner", level="WARNING"):
                plan = planBuild({}, laptop())
        self.assertIn("section", plan["models"])

    def testDemoModelIsFast(self):
        demo = machine(8, [LocalModel("fake-tutor:8b", 50 * 1024 ** 2, 8.0, virtual=True)])
        self.assertTrue(planBuild({}, demo)["estimate"]["firstLessonMinutes"] <= 1)


class TestOutlineBudget(unittest.TestCase):

    def testNoPlanChangesNothing(self):
        o = outlineOf(5)
        self.assertEqual(len(applyOutlineBudget(o, None)["sections"]), 7)
        self.assertEqual(outlineBudgetText(None), "")
        self.assertEqual(trimUnits({"units": [1, 2, 3, 4]}, None), {"units": [1, 2, 3, 4]})

    def testTeachingSectionsAreCutToTheBudgetAndStepsToo(self):
        plan = planBuild({"pace": "quick", "length": "short"}, None)
        o = applyOutlineBudget(outlineOf(6), plan)
        kinds = []
        for s in o["sections"]:
            kinds.append(s["kind"])
        self.assertEqual(kinds.count("teach"), plan["sectionsPerUnit"])
        self.assertEqual(kinds[-2:], ["cheatsheet", "quiz"])
        self.assertEqual(len(o["sections"][0]["steps"]), plan["stepsPerSection"])
        self.assertIn("steps of about", o["sections"][0]["focus"])
        self.assertNotIn("supplementary", o["sections"][0])

    def testDeeperSectionsAreMarkedAndComeLast(self):
        plan = planBuild({"depth": "expert", "length": "extensive"}, None)
        o = applyOutlineBudget(outlineOf(9), plan)
        marked = []
        for s in o["sections"]:
            if s.get("supplementary"):
                marked.append(s)
        self.assertEqual(len(marked), plan["extraSections"])
        self.assertTrue(o["sections"][-1].get("supplementary"))
        self.assertEqual(len(o["sections"]), plan["sectionsPerUnit"] + 2 + plan["extraSections"])

    def testACodeSectionIsKept(self):
        plan = planBuild({"depth": "working", "pace": "quick", "length": "short"}, None)
        o = applyOutlineBudget(outlineOf(5, code=True), plan)
        kinds = []
        for s in o["sections"]:
            kinds.append(s["kind"])
        self.assertIn("code", kinds)

    def testFewerSectionsThanTheBudgetAreKept(self):
        plan = planBuild({}, None)
        o = applyOutlineBudget(outlineOf(3), plan)
        self.assertEqual(len(o["sections"]), 5)

    def testUnitsAreTrimmedOnlyWhenOverTheBudget(self):
        plan = planBuild({"length": "short"}, None)
        self.assertEqual(len(trimUnits({"units": list(range(8))}, plan)["units"]), 3)
        self.assertEqual(len(trimUnits({"units": list(range(2))}, plan)["units"]), 2)


if __name__ == "__main__":
    unittest.main()
