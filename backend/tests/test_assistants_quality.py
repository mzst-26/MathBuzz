#tests for the lint checks that judge sections against the profile rules
import unittest

from learnanything.assistants import quality
from learnanything.assistants.load import loadProfiles


#a section draft dict with one step per list of blocks
def section(*stepBlocks, panel=None):
    steps = []
    for blocks in stepBlocks:
        steps.append({"title": "Step", "level": "simple", "blocks": list(blocks)})
    draft = {"summary": "", "steps": steps}
    if panel is not None:
        draft["panel"] = panel
    return draft


def md(text):
    return {"type": "md", "text": text}


def worked(text, result="", say=""):
    return {"type": "worked", "text": text, "result": result, "say": say}


def equation(tex, say=""):
    return {"type": "equation", "tex": tex, "say": say}


def mcq(options=None, feedback=None, correct=0):
    if options is None:
        options = ["a", "b"]
    if feedback is None:
        feedback = ["", "b is the wrong idea"]
    return {"type": "check", "check_type": "mcq", "prompt": "Which?", "options": options,
            "option_feedback": feedback, "correct": correct}


def code(text, lang="python"):
    return {"type": "code", "lang": lang, "code": text}


def exercise(tests):
    return {"type": "exercise", "title": "Write it", "tests": tests}


def lint(name, draft, context=None):
    return quality.runLint(name, draft, context)


class TestMathsLints(unittest.TestCase):

    #a worked example before the first equation passes, the reverse fails
    def testWorkedBeforeNotation(self):
        good = section([md("Plain words"), worked("2 + 3 = 5", "5")], [equation("a + b = c", "a plus b")])
        bad = section([equation("a + b = c", "a plus b")], [worked("2 + 3 = 5", "5")])
        none = section([md("no maths here")])
        self.assertTrue(lint("workedBeforeNotation", good)["passed"])
        self.assertFalse(lint("workedBeforeNotation", bad)["passed"])
        self.assertFalse(lint("workedBeforeNotation", none)["applies"])

    #a check before any worked example fails
    def testWorkedBeforeCheck(self):
        good = section([worked("2 * 3 = 6", "6"), mcq()])
        bad = section([equation("y = mx", "y equals m x"), mcq()], [worked("2 * 3 = 6", "6")])
        self.assertTrue(lint("workedBeforeCheck", good)["passed"])
        self.assertFalse(lint("workedBeforeCheck", bad)["passed"])
        self.assertFalse(lint("workedBeforeCheck", section([md("words"), mcq()]))["applies"])

    #every equation needs a spoken reading
    def testEquationsSpoken(self):
        self.assertTrue(lint("equationsSpoken", section([equation("x^2", "x squared")]))["passed"])
        self.assertFalse(lint("equationsSpoken", section([equation("x^2", " ")]))["passed"])


class TestGeneralLints(unittest.TestCase):

    #two steps in a row without a check fail
    def testCheckEveryTwoSteps(self):
        good = section([md("a")], [mcq()], [md("b")], [mcq()])
        bad = section([mcq()], [md("a")], [md("b")])
        self.assertTrue(lint("checkEveryTwoSteps", good)["passed"])
        self.assertFalse(lint("checkEveryTwoSteps", bad)["passed"])

    #every wrong option needs feedback
    def testMcqFeedback(self):
        self.assertTrue(lint("mcqFeedback", section([mcq()]))["passed"])
        bad = section([mcq(options=["a", "b", "c"], feedback=["", "why b"])])
        self.assertFalse(lint("mcqFeedback", bad)["passed"])
        empty = section([mcq(feedback=["", ""])])
        self.assertFalse(lint("mcqFeedback", empty)["passed"])


class TestCodeLints(unittest.TestCase):

    #long lines or long blocks fail
    def testCodeLinesShort(self):
        self.assertTrue(lint("codeLinesShort", section([code("total = 0\nprint(total)")]))["passed"])
        longLine = "x = " + "1 + " * 30 + "1"
        self.assertFalse(lint("codeLinesShort", section([code(longLine)]))["passed"])
        manyLines = "\n".join(["x = 1"] * 30)
        self.assertFalse(lint("codeLinesShort", section([code(manyLines)]))["passed"])

    #exercises need tests
    def testCodeHasTests(self):
        self.assertTrue(lint("codeHasTests", section([exercise(["assert f(1) == 2"])]))["passed"])
        self.assertFalse(lint("codeHasTests", section([exercise([])]))["passed"])
        self.assertFalse(lint("codeHasTests", section([md("no code")]))["applies"])

    #a staged code panel needs two to six stages
    def testCodeStaged(self):
        stage = {"lines": [1], "title": "t", "text": "x"}
        good = section([md("a")], panel={"kind": "code", "code": "x = 1", "stages": [stage, stage]})
        bad = section([md("a")], panel={"kind": "code", "code": "x = 1", "stages": [stage]})
        self.assertTrue(lint("codeStaged", good)["passed"])
        self.assertFalse(lint("codeStaged", bad)["passed"])

    #a predict question comes before the first exercise
    def testPredictBeforeWrite(self):
        good = section([code("print(2)"), mcq()], [exercise(["assert True"])])
        bad = section([code("print(2)"), exercise(["assert True"])], [mcq()])
        self.assertTrue(lint("predictBeforeWrite", good)["passed"])
        self.assertFalse(lint("predictBeforeWrite", bad)["passed"])


class TestScienceLints(unittest.TestCase):

    #worked lines need a unit after a number
    def testUnitsPresent(self):
        good = section([worked("F = 2 kg * 3 m/s^2 = 6 N", "6 N")])
        bad = section([worked("F = 2 * 3 = 6", "6")])
        self.assertTrue(lint("unitsPresent", good)["passed"])
        self.assertFalse(lint("unitsPresent", bad)["passed"])
        self.assertTrue(lint("unitsPresent", section([worked("T = 25 °C", "25")]))["passed"])

    #the section opens with a prediction
    def testPredictFirst(self):
        self.assertTrue(lint("predictFirst", section([md("Think"), mcq()], [worked("1 m", "1")]))["passed"])
        self.assertFalse(lint("predictFirst", section([worked("1 m", "1"), mcq()]))["passed"])

    #process visuals have at most seven stages
    def testStagesMax7(self):
        steps = []
        for i in range(8):
            steps.append({"title": f"s{i}"})
        bad = section([{"type": "visual", "visual": {"kind": "process", "steps": steps}}])
        good = section([{"type": "visual", "visual": {"kind": "process", "steps": steps[:5]}}])
        self.assertFalse(lint("stagesMax7", bad)["passed"])
        self.assertTrue(lint("stagesMax7", good)["passed"])

    #at most six new terms
    def testNewTermsMax6(self):
        terms = []
        for i in range(7):
            terms.append({"term": f"t{i}", "meaning": "m"})
        self.assertFalse(lint("newTermsMax6", section([{"type": "equation", "terms": terms}]))["passed"])
        self.assertTrue(lint("newTermsMax6", section([{"type": "equation", "terms": terms[:6]}]))["passed"])


class TestLanguageLints(unittest.TestCase):

    #every new word needs audio
    def testNewWordsHaveAudio(self):
        good = section([{"type": "vocab", "words": [{"word": "hola", "meaning": "hello", "audio": "hola"}]}])
        bad = section([{"type": "vocab", "words": [{"word": "hola", "meaning": "hello"}]}])
        self.assertTrue(lint("newWordsHaveAudio", good)["passed"])
        self.assertFalse(lint("newWordsHaveAudio", bad)["passed"])
        self.assertFalse(lint("newWordsHaveAudio", section([md("text")]))["applies"])

    #at most eight new words
    def testNewWordsMax8(self):
        words = []
        for i in range(9):
            words.append({"word": f"w{i}", "audio": "x"})
        self.assertFalse(lint("newWordsMax8", section([{"type": "vocab", "words": words}]))["passed"])


class TestHumanitiesLints(unittest.TestCase):

    #quotations must occur in the sources
    def testQuotesInSources(self):
        draft = section([md("The king wrote \"we shall never surrender our rights\" in 1642.")])
        found = lint("quotesInSources", draft, {"sources": ["...he wrote: We shall never  surrender our rights."]})
        missing = lint("quotesInSources", draft, {"sources": ["nothing like it"]})
        self.assertTrue(found["passed"])
        self.assertFalse(missing["passed"])
        self.assertFalse(lint("quotesInSources", section([md("no quotes")]))["applies"])

    #headings are questions
    def testQuestionHeading(self):
        draft = section([md("x")])
        self.assertTrue(lint("questionHeading", draft, {"heading": "Why did the war start?"})["passed"])
        self.assertFalse(lint("questionHeading", draft, {"heading": "Causes of the war"})["passed"])
        self.assertFalse(lint("questionHeading", draft)["applies"])

    #timelines have at most ten events
    def testTimelineMax10(self):
        items = []
        for i in range(11):
            items.append({"label": str(1900 + i)})
        bad = section([md("x")], panel={"kind": "sequence", "items": items})
        self.assertFalse(lint("timelineMax10", bad)["passed"])


class TestOtherLints(unittest.TestCase):

    #abc blocks need X and K headers
    def testAbcParses(self):
        good = section([code("X:1\nT:Scale\nK:C\nCDEF GABc|", "abc")])
        bad = section([code("CDEF GABc|", "abc")])
        self.assertTrue(lint("abcParses", good)["passed"])
        self.assertFalse(lint("abcParses", bad)["passed"])

    #writing tasks state goals, economics shows graph and numbers, business opens with a case
    def testWritingAndBusiness(self):
        self.assertTrue(lint("hasGoalBlock", section([{"type": "goal", "title": "Goals", "text": "x"}]))["passed"])
        self.assertFalse(lint("hasGoalBlock", section([md("x")]))["passed"])
        graph = section([worked("P = 10 - 2 = 8", "8")], panel={"kind": "plot", "series": []})
        self.assertTrue(lint("wordsGraphNumbers", graph)["passed"])
        self.assertFalse(lint("wordsGraphNumbers", section([md("x")]))["passed"])
        case = ("Maria runs a small bakery in Leeds. Flour prices rose by 20 percent this year and her rent went up "
                "too. She sells 300 loaves a week at 2 pounds each. Should she raise her price or cut costs?")
        self.assertTrue(lint("caseOpener", section([md(case)]))["passed"])
        self.assertFalse(lint("caseOpener", section([md("Supply and demand.")]))["passed"])

    #an unknown lint is reported and skipped
    def testUnknownLint(self):
        self.assertIsNone(lint("nothing", section([md("x")])))


class TestProfileLints(unittest.TestCase):

    #lintSection runs the rules of a profile and gives a rate and marks
    def testLintSection(self):
        maths = loadProfiles()["maths"]
        draft = section([equation("a^2", "")], [mcq()])
        results = quality.lintSection(maths, draft, "teach")
        names = []
        for item in results:
            names.append(item["lint"])
        self.assertIn("workedBeforeNotation", names)
        self.assertIn("equationsSpoken", names)
        rate = quality.lintRate(results)
        self.assertLess(rate, 1.0)
        marks = quality.lintMarks(results)
        self.assertFalse(marks["maths.order"])
        self.assertIsNone(quality.lintRate([]))


class TestProseGuard(unittest.TestCase):

    #long continuous prose for an assessed task is flagged, lists and code are not prose
    def testGuard(self):
        prose = " ".join(["word"] * 50)
        self.assertFalse(quality.assessedProseGuard(prose)["passed"])
        listed = "\n".join(["- point one two three four five six seven eight nine ten"] * 10)
        self.assertTrue(quality.assessedProseGuard(listed)["passed"])
        coded = "```\n" + prose + "\n```"
        self.assertTrue(quality.assessedProseGuard(coded)["passed"])
        split = " ".join(["word"] * 30) + "\n\n" + " ".join(["word"] * 30)
        self.assertTrue(quality.assessedProseGuard(split)["passed"])


if __name__ == "__main__":
    unittest.main()
