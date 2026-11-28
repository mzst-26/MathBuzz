#tests for picking the assistant profile of a module from its request, subject, units and headings
import time
import unittest

from learnanything.ai.errors import AIUnavailable
from learnanything.assistants import select

day = 86400.0
mlUnits = ["Bayes classifiers", "K-means clustering", "Gaussian mixture models", "MATLAB lab"]

#request, units, expected primary, expected secondary or a pair set or None for any, expected overlay
realCases = [
    ("COMP3003 machine learning coursework in MATLAB", mlUnits, "maths", "programming", None),
    ("COMP3003 machine learning coursework in MATLAB", [], "pair", {"maths", "programming"}, None),
    ("learn Spanish for travel", [], "languages", None, None),
    ("A-level chemistry organic mechanisms", [], "chemistry", None, "exam"),
    ("piano sight reading", [], "piano", None, None),
    ("Blender modelling basics", [], "art", None, None),
    ("Year 9 history WW1 causes", [], "humanities", None, None),
    ("IELTS writing task 2", [], "writing", None, "exam"),
    ("Learn Python from scratch", [], "programming", None, None),
    ("calculus: derivatives and integrals", [], "calculus", None, None),
    ("GCSE physics forces and motion", [], "physics", None, "exam"),
    ("photosynthesis and respiration in plants", [], "biology", None, None),
    ("Japanese for beginners, JLPT N5", [], "languages", None, "exam"),
    ("intro to microeconomics: supply and demand", [], "business", None, None),
    ("how to structure an academic essay", [], "writing", None, None),
    ("guitar chords and strumming", [], "guitar", None, None),
    ("colour theory for digital painting", [], "painting", None, None),
    ("causes of the French Revolution", [], "humanities", None, None),
    ("SQL joins and queries", [], "databases", None, None),
    ("organic chemistry reaction mechanisms", [], "chemistry", None, None),
    ("Newton's laws and momentum", [], "physics", None, None),
    ("linear algebra and eigenvalues", [], "linear-algebra", None, None),
    ("Data structures and algorithms in Java", [], "algorithms", None, None),
    ("French conversation practice, I am B1", [], "languages", None, None),
    ("Cell biology: mitosis and meiosis", [], "biology", None, None),
    ("Revision for my economics finals", [], "business", None, "exam"),
    ("help me write a cover letter", [], "writing", None, None),
    ("Ohm's law and circuits", [], "electronics", None, None),
    ("balance chemical equations and moles", [], "chemistry", None, None),
    ("ear training for intervals", [], "music", None, None),
    ("philosophy of mind and ethics", [], "philosophy", None, None),
    ("3D modelling a character in Blender", [], "art", None, None),
    ("statistics: hypothesis testing and the t-test", [], "statistics", None, None),
    ("learn to cook Italian food", [], "cooking", None, None),
    ("World War 2 history GCSE revision", [], "humanities", None, "exam"),
    ("game theory for economics", [], "economics", None, None),
    ("machine learning with python and numpy", [], "pair", {"data-ai", "programming"}, None),
    ("proofreading my dissertation", [], "writing", None, None),
    ("German grammar: the four cases", [], "languages", None, None),
    ("UI design and typography", [], "ux-design", None, None),
    ("accounting basics for a small business", [], "business", None, None),
    ("introduction to astronomy", [], "astronomy", None, None),
    ("TOEFL speaking practice", [], "languages", None, "exam"),
    ("how do things work", [], "general", None, None),
    ("computer science degree: recursion and git", [], "programming", None, None),
    ("A level maths mechanics", [], "pair", {"maths", "physics"}, "exam"),
]


#a stand in router that answers the pick call
class FakeRouter:

    def __init__(self, answer=None, fail=False):
        self.answer = answer
        self.fail = fail
        self.calls = []

    async def askJson(self, task, schema, messages, check=None, temperature=0.2, maxTokens=2048, think=None,
                      models=None):
        self.calls.append({"task": task, "schema": schema, "messages": messages})
        if self.fail:
            raise AIUnavailable("no model")
        return {"profile": self.answer}


class TestPickRealRequests(unittest.TestCase):

    #many real requests across subjects pick the expected profile
    def testRealRequests(self):
        for case in realCases:
            request = case[0]
            with self.subTest(request=request):
                pick = select.pickProfile(request, "", case[1], [])
                if case[2] == "pair":
                    both = {pick["primary"], pick["secondary"]}
                    self.assertEqual(both, case[3], pick)
                else:
                    self.assertEqual(pick["primary"], case[2], pick)
                    if case[3] is not None:
                        self.assertEqual(pick["secondary"], case[3], pick)
                self.assertEqual(pick["overlay"], case[4], pick)

    #at least forty real cases are covered
    def testEnoughCases(self):
        self.assertGreaterEqual(len(realCases), 40)

    #the same input always gives the same pick
    def testDeterministic(self):
        first = select.pickProfile("machine learning with python", "Machine learning", mlUnits, ["Bayes rule"])
        second = select.pickProfile("machine learning with python", "Machine learning", mlUnits, ["Bayes rule"])
        self.assertEqual(first, second)

    #the pick says why with the matched keywords
    def testWhy(self):
        pick = select.pickProfile("ear training for intervals", "", [], [])
        self.assertIn("ear training", pick["why"])
        self.assertEqual(pick["method"], "clear")


class TestPickSources(unittest.TestCase):

    #the blueprint subject is weighted strongly
    def testBlueprintSubject(self):
        pick = select.pickProfile("learn something new", "Organic chemistry", [], [])
        self.assertEqual(pick["primary"], "chemistry")

    #unit titles and document headings count when the request is vague
    def testUnitsAndHeadings(self):
        units = ["Cell structure", "Enzymes", "DNA and genes", "Photosynthesis"]
        heads = ["Mitosis", "Meiosis", "Homeostasis"]
        pick = select.pickProfile("my course", "", units, heads)
        self.assertEqual(pick["primary"], "biology")

    #a code language preference counts for programming
    def testCodeLanguage(self):
        plain = select.pickProfile("algorithms", "", [], [])
        withCode = select.pickProfile("algorithms", "", [], [], codeLanguage="python")
        self.assertGreater(withCode["scores"]["programming"], plain["scores"]["programming"])
        none = select.pickProfile("algorithms", "", [], [], codeLanguage="none")
        self.assertEqual(none["scores"]["programming"], plain["scores"]["programming"])

    #a negative phrase hides the keyword inside it
    def testNegativeMasks(self):
        pick = select.pickProfile("computer science", "", [], [])
        self.assertEqual(pick["scores"].get("sciences", 0), 0)

    #weak evidence is ambiguous with candidates and general as the safe primary
    def testAmbiguous(self):
        pick = select.pickProfile("I want to understand functions", "", [], [])
        self.assertEqual(pick["method"], "ambiguous")
        self.assertEqual(pick["primary"], "general")
        self.assertIn("maths", pick["candidates"])
        self.assertIn("programming", pick["candidates"])

    #nothing at all gives general
    def testNothing(self):
        pick = select.pickProfile("", "", [], [])
        self.assertEqual(pick["primary"], "general")
        self.assertEqual(pick["method"], "general")
        self.assertEqual(pick["candidates"], [])


class TestExamOverlay(unittest.TestCase):

    #an open exam goal due soon adds the overlay, a far one does not
    def testExamGoal(self):
        now = time.time()
        soon = [{"kind": "exam", "due_at": now + 10 * day, "status": "open"}]
        far = [{"kind": "exam", "due_at": now + 100 * day, "status": "open"}]
        undated = [{"kind": "exam", "due_at": None, "status": "open"}]
        done = [{"kind": "exam", "due_at": now + 5 * day, "status": "done"}]
        self.assertEqual(select.pickProfile("calculus", "", [], [], goals=soon, now=now)["overlay"], "exam")
        self.assertIsNone(select.pickProfile("calculus", "", [], [], goals=far, now=now)["overlay"])
        self.assertEqual(select.pickProfile("calculus", "", [], [], goals=undated, now=now)["overlay"], "exam")
        self.assertIsNone(select.pickProfile("calculus", "", [], [], goals=done, now=now)["overlay"])

    #exam words in unit titles alone are not enough, they must be in the request or subject
    def testExamWordsInRequest(self):
        pick = select.pickProfile("calculus", "", ["Exam technique"], [])
        self.assertIsNone(pick["overlay"])


class TestSpecialistChildren(unittest.TestCase):

    #an eigen question goes to the linear algebra specialist, a test question to statistics
    def testEigenAndHypothesis(self):
        eigen = select.pickProfile("Eigenvalues and eigenvectors", "", [], [])
        self.assertEqual(eigen["primary"], "linear-algebra")
        hypothesis = select.pickProfile("Hypothesis testing", "", [], [])
        self.assertEqual(hypothesis["primary"], "statistics")


class TestOverride(unittest.TestCase):

    #the students choice wins and keeps the scores for the why line
    def testOverrideProfile(self):
        pick = select.pickProfile("calculus", "", [], [], override={"profile": "physics"})
        self.assertEqual(pick["primary"], "physics")
        self.assertEqual(pick["method"], "student")
        self.assertGreater(pick["scores"]["maths"], 0)

    #auto keeps the automatic pick, an unknown id is ignored
    def testOverrideAuto(self):
        auto = select.pickProfile("calculus", "", [], [], override={"profile": "auto"})
        self.assertEqual(auto["primary"], "calculus")
        unknown = select.pickProfile("calculus", "", [], [], override={"profile": "astrology"})
        self.assertEqual(unknown["primary"], "calculus")

    #the student can switch the exam coach on or off and drop or set the secondary
    def testOverrideExamAndSecondary(self):
        off = select.pickProfile("GCSE physics", "", [], [], override={"exam": False})
        self.assertIsNone(off["overlay"])
        on = select.pickProfile("calculus", "", [], [], override={"exam": True})
        self.assertEqual(on["overlay"], "exam")
        dropped = select.pickProfile("machine learning with python", "", [], [], override={"secondary": "none"})
        self.assertIsNone(dropped["secondary"])
        chosen = select.pickProfile("calculus", "", [], [], override={"secondary": "programming"})
        self.assertEqual(chosen["secondary"], "programming")
        same = select.pickProfile("calculus", "", [], [], override={"secondary": "maths"})
        self.assertIsNone(same["secondary"])


class TestUnitChoice(unittest.TestCase):

    #a lab unit gets programming as its secondary in a maths module
    def testLabUnit(self):
        pick = select.pickProfile("calculus", "", [], [])
        lab = select.unitChoice(pick, "lab", False)
        self.assertEqual(lab["secondary"], "programming")
        lesson = select.unitChoice(pick, "lesson", False)
        self.assertEqual(lesson["secondary"], pick["secondary"])
        coded = select.unitChoice(pick, "lesson", True)
        self.assertEqual(coded["secondary"], "programming")
        prog = select.pickProfile("python", "", [], [])
        self.assertIsNone(select.unitChoice(prog, "lab", True)["secondary"])


class TestPickWithModel(unittest.IsolatedAsyncioTestCase):

    #an ambiguous pick asks the small model once with the candidates as an enum
    async def testModelPick(self):
        router = FakeRouter(answer="maths")
        pick = await select.pickWithModel(router, "I want to understand functions", "", [], [])
        self.assertEqual(pick["primary"], "maths")
        self.assertEqual(pick["method"], "model")
        self.assertEqual(len(router.calls), 1)
        enum = router.calls[0]["schema"]["properties"]["profile"]["enum"]
        self.assertIn("maths", enum)
        self.assertIn("general", enum)
        self.assertEqual(router.calls[0]["schema"]["title"], "AssistantPick")

    #a clear pick makes no model call
    async def testClearNoCall(self):
        router = FakeRouter(answer="art")
        pick = await select.pickWithModel(router, "ear training for intervals", "", [], [])
        self.assertEqual(pick["primary"], "music")
        self.assertEqual(router.calls, [])

    #a failed model call falls back to general
    async def testModelFails(self):
        router = FakeRouter(fail=True)
        with self.assertLogs("learnanything.assistants", level="WARNING"):
            pick = await select.pickWithModel(router, "I want to understand functions", "", [], [])
        self.assertEqual(pick["primary"], "general")
        self.assertEqual(pick["method"], "general")

    #no router at all also falls back to general
    async def testNoRouter(self):
        pick = await select.pickWithModel(None, "I want to understand functions", "", [], [])
        self.assertEqual(pick["primary"], "general")


if __name__ == "__main__":
    unittest.main()
