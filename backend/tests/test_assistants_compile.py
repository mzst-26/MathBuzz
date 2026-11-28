#tests for the prompt blocks, the budgets, the quick actions, tool preferences and check kinds
import unittest

from learnanything.assistants import compile as compiler
from learnanything.assistants.load import loadProfiles
from learnanything.assistants.spec import sectionKinds

#the budgets the plan sets for each role
hardBudgets = {"section": 300, "tutor": 180, "improver": 200, "video": 80, "outline": 120, "creator": 100,
               "blueprint": 60}
#many concepts so every misconception could match
manyConcepts = ["algebra", "probability", "forces", "circuits", "evolution", "demand", "loops", "variables",
                "equilibrium", "vocabulary", "causes", "rhythm", "composition", "thesis", "sources", "genetics"]


#every combination of primary, secondary and overlay worth checking
def combinations(profiles):
    found = []
    for profileId in profiles:
        if profiles[profileId]["kind"] == "overlay":
            continue
        found.append(compiler.combine(profileId, None, None, profiles))
        found.append(compiler.combine(profileId, None, "exam", profiles))
        found.append(compiler.combine(profileId, "programming", "exam", profiles))
    return found


class TestBudgets(unittest.TestCase):

    #no compiled block is ever over budget for any profile, role and section kind
    def testEveryBlockWithinBudget(self):
        profiles = loadProfiles()
        marks = {}
        for profile in profiles.values():
            for rule in profile["teaching"]:
                marks[rule["id"]] = False
        for profile in combinations(profiles):
            for role in hardBudgets:
                for kind in sectionKinds + [None]:
                    block = compiler.rulesBlock(profile, role, sectionKind=kind, concepts=manyConcepts,
                                                lintResults=marks)
                    with self.subTest(profile=profile["id"], parts=str(profile["parts"]), role=role, kind=kind):
                        self.assertLessEqual(compiler.estimateTokens(block), hardBudgets[role])
                        self.assertTrue(block.startswith("Assistant: "))

    #a smaller budget passed in is respected
    def testSmallerBudget(self):
        maths = compiler.combine("maths")
        block = compiler.rulesBlock(maths, "section", budgetTokens=90, sectionKind="teach")
        self.assertLessEqual(compiler.estimateTokens(block), 90)
        self.assertIn("1. ", block)

    #a budget too small for the header gives an empty block
    def testTinyBudget(self):
        maths = compiler.combine("maths")
        self.assertEqual(compiler.rulesBlock(maths, "section", budgetTokens=2), "")

    #an unknown role gives an empty block
    def testUnknownRole(self):
        maths = compiler.combine("maths")
        self.assertEqual(compiler.rulesBlock(maths, "nobody"), "")

    #the estimate is never below a quarter token per character
    def testEstimate(self):
        self.assertEqual(compiler.estimateTokens(""), 0)
        text = "Order every new idea: plain words, one small numeric example."
        self.assertGreaterEqual(compiler.estimateTokens(text), len(text) / 4)


class TestRuleOrder(unittest.TestCase):

    #the most important rule comes first and at most six rules are listed
    def testPriorityFirst(self):
        maths = compiler.combine("maths")
        block = compiler.rulesBlock(maths, "section", sectionKind="teach")
        self.assertIn("1. Order every new idea", block)
        count = 0
        for line in block.split("\n"):
            if line[:1].isdigit():
                count += 1
        self.assertLessEqual(count, 6)

    #the tutor sees at most four rules, the video planner two
    def testRoleLimits(self):
        physics = compiler.combine("physics", None, "exam")
        tutor = compiler.rankedRules(physics, "tutor", None)
        video = compiler.rankedRules(physics, "video", None)
        self.assertLessEqual(len(tutor), 4)
        self.assertLessEqual(len(video), 2)

    #the exam overlay adds its rules to quiz sections, the secondary adds no rules
    def testOverlayAndSecondary(self):
        plain = compiler.combine("chemistry")
        exam = compiler.combine("chemistry", "programming", "exam")
        quiz = compiler.rulesBlock(exam, "section", sectionKind="quiz")
        self.assertIn("mostly questions", quiz)
        self.assertIn("exam coach", quiz)
        ids = []
        for rule in exam["teaching"]:
            ids.append(rule["id"])
        for rule in loadProfiles()["programming"]["teaching"]:
            self.assertNotIn(rule["id"], ids)
        kinds = []
        for check in exam["checks"]:
            kinds.append(check["kind"])
        self.assertIn("exercise", kinds)
        self.assertNotIn("exercise", str(compiler.checkKinds(plain)))

    #the improver checklist carries the lint results
    def testImproverMarks(self):
        maths = compiler.combine("maths")
        block = compiler.rulesBlock(maths, "improver", sectionKind="teach",
                                    lintResults={"maths.order": False, "maths.say": True})
        self.assertIn("[lint: FAIL, fix this]", block)
        self.assertIn("[lint: pass]", block)

    #misconceptions follow the concepts of the section
    def testMisconceptionsFiltered(self):
        physics = compiler.combine("physics")
        block = compiler.rulesBlock(physics, "section", sectionKind="toolkit", concepts=["circuits"])
        self.assertIn("Current is used up", block)
        self.assertNotIn("Heavier objects", block)

    #the tutor block names the answer gate and the refutation pattern
    def testTutorBlock(self):
        programming = compiler.combine("programming")
        block = compiler.rulesBlock(programming, "tutor")
        self.assertIn("Never give the final answer", block)
        self.assertIn("1. Give hints and questions", block)

    #a blend with programming asks the blueprint for lab units
    def testBlueprintLab(self):
        blend = compiler.combine("maths", "programming")
        self.assertIn("kind lab", compiler.rulesBlock(blend, "blueprint"))
        self.assertNotIn("kind lab", compiler.rulesBlock(compiler.combine("music"), "blueprint"))


class TestQuickActions(unittest.TestCase):

    #four to six chips for every profile and combination, with unique labels
    def testChipCounts(self):
        for profile in combinations(loadProfiles()):
            chips = compiler.quickActions(profile)
            with self.subTest(profile=profile["id"], parts=str(profile["parts"])):
                self.assertGreaterEqual(len(chips), 4)
                self.assertLessEqual(len(chips), 6)
                labels = []
                for chip in chips:
                    labels.append(chip["label"])
                self.assertEqual(len(labels), len(set(labels)))

    #the overlay brings two exam chips
    def testOverlayChips(self):
        chips = compiler.quickActions(compiler.combine("maths", None, "exam"))
        profiles = []
        for chip in chips:
            profiles.append(chip["profile"])
        self.assertEqual(profiles.count("exam"), 2)
        self.assertEqual(chips[0]["id"], "maths.smaller-example")

    #a chip prompt is found by full or short id and fits its budget
    def testChipPrompt(self):
        maths = compiler.combine("maths")
        full = compiler.quickActionPrompt(maths, "maths.check-working")
        short = compiler.quickActionPrompt(maths, "check-working")
        self.assertEqual(full, short)
        self.assertIn("first wrong line", full)
        cut = compiler.quickActionPrompt(maths, "check-working", budgetTokens=10)
        self.assertLessEqual(compiler.estimateTokens(cut), 10)
        self.assertIsNone(compiler.quickActionPrompt(maths, "nothing"))
        for profile in combinations(loadProfiles()):
            for chip in compiler.quickActions(profile):
                prompt = compiler.quickActionPrompt(profile, chip["id"])
                self.assertLessEqual(compiler.estimateTokens(prompt), 120)


class TestTools(unittest.TestCase):

    #tools follow the role and the installed list
    def testToolPreferences(self):
        maths = compiler.combine("maths")
        tutor = compiler.toolPreferences(maths, "tutor")
        ids = []
        for ref in tutor:
            ids.append(ref["tool"])
        self.assertIn("sympy", ids)
        self.assertNotIn("typst", ids)
        installed = compiler.toolPreferences(maths, "section", installed=["sympy"])
        self.assertEqual(len(installed), 1)
        self.assertEqual(installed[0]["tool"], "sympy")
        self.assertLessEqual(len(compiler.toolPreferences(compiler.combine("maths", "programming", "exam"),
                                                          "creator")), 8)

    #the creator block lists tools one line each within budget
    def testCreatorBlock(self):
        block = compiler.rulesBlock(compiler.combine("chemistry"), "creator")
        self.assertIn("Tool ", block)
        self.assertLessEqual(compiler.estimateTokens(block), 100)

    #check kinds keep how each is verified
    def testCheckKinds(self):
        kinds = compiler.checkKinds(compiler.combine("writing"))
        self.assertEqual(kinds[0], {"kind": "rubric", "verify": "rubric"})

    #an unknown primary falls back to general
    def testUnknownPrimary(self):
        profile = compiler.combine("astrology")
        self.assertEqual(profile["id"], "general")


if __name__ == "__main__":
    unittest.main()
