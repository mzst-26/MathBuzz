#the verify step and the draft checks of module generation, no model and no app
import asyncio
import tempfile
import unittest

from moduletesting import anyHas

from learnanything.ai.module_checks import checkSection
from learnanything.ai.module_checks import copiesExample
from learnanything.ai.module_checks import fixOutline
from learnanything.ai.module_drafts import draftBlockSchema
from learnanything.ai.module_drafts import draftVisualSchema
from learnanything.ai.module_drafts import outlineSectionSchema
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.ai.module_drafts import unitOutlineSchema
from learnanything.ai.module_rules import teachingRules
from learnanything.core.schema import validate
from learnanything.modules.code import checkCode
from learnanything.modules.codelines import mapCodeLines
from learnanything.modules.common import docLabel
from learnanything.modules.common import keyIdeaOverlap
from learnanything.modules.expr import ExprError
from learnanything.modules.expr import plotExprOk
from learnanything.modules.expr import safeEval
from learnanything.modules.numbers import fixFinalNumber
from learnanything.modules.numbers import verifyMcqNumeric
from learnanything.modules.numbers import verifyNumericCheck
from learnanything.modules.numbers import verifyWorked
from learnanything.modules.visuals import cleanVisual
from learnanything.orchestrator.sandbox import Sandbox


#data checked against a draft schema with every default filled
def draft(schema, data):
    clean, errors = validate(schema, data)
    if errors:
        raise AssertionError(errors)
    return clean


def block(**fields):
    return draft(draftBlockSchema, fields)


def visual(**fields):
    return draft(draftVisualSchema, fields)


#a teaching section with two steps and one mcq check
def sectionDraft():
    check = {"type": "check", "check_type": "mcq", "prompt": "Which is right here?", "options": ["a", "b", "c"],
             "correct": 0, "option_feedback": ["", "why b is wrong", "why c is wrong"]}
    return draft(sectionDraftSchema, {"steps": [
        {"title": "Step 1: an idea", "level": "simple", "key_ideas": ["one", "two"],
         "blocks": [{"type": "md", "text": "hi"}, check]},
        {"title": "Step 2: more", "level": "building", "key_ideas": ["three", "four"],
         "blocks": [{"type": "md", "text": "more"}]}]})


#a section with one python exercise
def exerciseSection(tests, names, solution="def double(x):\n    return 2 * x\n",
                    starter="def double(x):\n    # TODO\n    pass\n"):
    ex = {"type": "exercise", "title": "x", "prompt": "Write double", "lang": "python", "starter": starter,
          "solution": solution, "tests": tests, "test_names": names}
    return draft(sectionDraftSchema, {"steps": [{"title": "Step 1: code", "level": "building", "key_ideas": ["a", "b"],
                                                 "blocks": [ex]}]})


#a sandbox in test mode, the test suite runs without bubblewrap
def sandboxForTests():
    return Sandbox(tempfile.mkdtemp())


class TestEvaluator(unittest.TestCase):

    def testSafeEvalComputesArithmeticOnly(self):
        self.assertAlmostEqual(safeEval("0.5 + 0.1 * (1 + 0.9 * 0.9 - 0.5)"), 0.631)
        self.assertEqual(safeEval("2^10"), 1024)
        self.assertEqual(safeEval("sqrt(16) + 1"), 5)
        for bad in ["__import__('os').system('ls')", "(1).real", "9**9**9", "x + 1", "[1, 2]", "open('f')",
                    "lambda: 1", "1/0", "a if b else c"]:
            with self.subTest(case=bad):
                with self.assertRaises(ExprError):
                    safeEval(bad)

    def testPlotExpressionsAreWhitelisted(self):
        self.assertTrue(plotExprOk("g^x", ["g"]))
        self.assertTrue(plotExprOk("exp(-x^2/2)", []))
        self.assertTrue(plotExprOk("w*x + b", ["w", "b"]))
        for bad in ["w*x + b", "x.real", "alert(1)", "window", "sin", "x(1+x)", "x[0]", "x; 1", "constructor",
                    "pow(x)", "x % 2", "sin(x, 1)", "x" * 401]:
            with self.subTest(case=bad):
                self.assertFalse(plotExprOk(bad, ["w"]))

    #web/src/lib/expr.ts, log is ln, the hat is right associative, implicit multiplication after a number
    def testExpressionSemanticsMatchTheBrowser(self):
        self.assertEqual(safeEval("log(e)"), 1)
        self.assertEqual(safeEval("ln(e)"), 1)
        self.assertEqual(safeEval("log10(1000)"), 3)
        self.assertEqual(safeEval("2^3^2"), 512)
        self.assertEqual(safeEval("2**3**2"), 512)
        self.assertEqual(safeEval("-2^2"), -4)
        self.assertEqual(safeEval("2(3+1)"), 8)
        self.assertAlmostEqual(safeEval("2pi"), 6.2831853, 6)
        self.assertEqual(safeEval("2e3"), 2000)
        self.assertEqual(safeEval("sigmoid(0)"), 0.5)
        self.assertEqual(safeEval("tanh(0)"), 0)
        for ok in ["2x + 1", "0.5(x+1)", "max(x, 1, 2)", "pow(x, 2)", "x**2", "sigmoid(w*x)", "log10(x) + log2(x)",
                   "π*x"]:
            with self.subTest(case=ok):
                self.assertTrue(plotExprOk(ok, ["w"]))


class TestNumbers(unittest.TestCase):

    def testWorkedResultIsRecomputedAndCorrected(self):
        b = block(type="worked", text="$0.5 + 0.1(1 + 0.81 - 0.5) = \\mathbf{0.536}$", say="which is 0.536",
                  expr="0.5 + 0.1 * (1 + 0.9 * 0.9 - 0.5)", result="0.536")
        log = []
        verifyWorked(b, log)
        self.assertEqual(b["result"], "0.631")
        self.assertIn("0.631", b["text"])
        self.assertNotIn("0.536", b["text"])
        self.assertIn("0.631", b["say"])
        self.assertTrue(log)

    #audit I2, operands are never rewritten
    def testWorkedCorrectionNeverTouchesOperands(self):
        b = block(type="worked", text="$2 \\times 0.9 + 2 = 2$", say="2 times 0.9 plus 2 is 2", expr="2 * 0.9 + 2",
                  result="2")
        verifyWorked(b, [])
        self.assertEqual(b["text"], "$2 \\times 0.9 + 2 = 3.8$")
        self.assertEqual(b["result"], "3.8")
        self.assertEqual(b["say"], "2 times 0.9 plus 2 is 3.8")
        b = block(type="worked", text="Add 2 and 2: you get 2", expr="2 + 2", result="2")
        verifyWorked(b, [])
        self.assertEqual(b["text"], "Add 2 and 2: you get 4")

    def testTrailingNumberIsFixedEvenWhenTheResultIsRight(self):
        b = block(type="worked", text="$1 + 0.9 \\times 0.9 - 0.5 = 0.31$", expr="1 + 0.9 * 0.9 - 0.5", result="1.31")
        verifyWorked(b, [])
        self.assertTrue(b["text"].endswith("= 1.31$"))

    def testCorrectRoundingIsAccepted(self):
        b = block(type="worked", text="G = 2.7", expr="1 + 0.9 + 0.81", result="2.7")
        log = []
        verifyWorked(b, log)
        self.assertEqual(b["result"], "2.7")
        self.assertEqual(log, [])

    #a real run of qwen2.5 14b, the worked result was wrong and so was the key of the mcq after it
    def testMcqWithNumericOptionsMovesTheAnswerKey(self):
        b = block(type="check", check_type="mcq", prompt="What is the new Q value?",
                  options=["0.5", "0.536", "1.0", "0.631"], correct=1, option_feedback=["a", "b", "c", "d"],
                  expr="0.5 + 0.1 * (1 + 0.9 * 0.9 - 0.5)", why_right="It is 0.536.")
        log = []
        verifyMcqNumeric(b, log)
        self.assertEqual(b["correct"], 3)
        self.assertEqual(b["option_feedback"][3], "")
        self.assertIn("arithmetic", b["option_feedback"][1])
        self.assertIn("0.631", b["why_right"])
        self.assertTrue(log)

    def testMcqWithNoMatchingOptionRewritesTheKeyedOption(self):
        b = block(type="check", check_type="mcq", prompt="What is the new Q value?",
                  options=["0.5", "0.536", "1.0", "0.9"], correct=1, option_feedback=["a", "", "c", "d"],
                  expr="0.5 + 0.1 * (1 + 0.9 * 0.9 - 0.5)")
        verifyMcqNumeric(b, [])
        self.assertEqual(b["correct"], 1)
        self.assertEqual(b["options"][1], "0.631")

    def testNumericCheckAnswerIsRecomputed(self):
        b = block(type="check", check_type="numeric", prompt="Compute G for 2, 0, 4", answer="4",
                  expr="2 + 0.5*0 + 0.25*4")
        verifyNumericCheck(b, [])
        self.assertEqual(b["answer"], "3")

    #a real run on 21 Nov, gamma=0.9 became 9.0 because the only equals sign was an assignment
    def testAssignmentIsNeverRewrittenAsAResult(self):
        log = []
        t = "If $\\gamma=0.9$, the agent values future rewards at 90% of their immediate value."
        self.assertEqual(fixFinalNumber(t, 9.0, log), t)
        self.assertEqual(fixFinalNumber("If γ=0.1, rewards count 10%.", 10.0, log), "If γ=0.1, rewards count 10%.")
        self.assertEqual(fixFinalNumber("2 x 0.9 + 2 = 2", 3.8, log), "2 x 0.9 + 2 = 3.8")
        self.assertTrue(fixFinalNumber("$G = 1 + 0.9 \\times 1 = \\mathbf{1.8}$", 1.9, log).endswith("\\mathbf{1.9}$"))


class TestCodeLinesAndVisuals(unittest.TestCase):

    #a real output, 4 lines of code with stages 1 2, 3, 4 and 5
    def testCodeLinesOffByOneAreShifted(self):
        got = mapCodeLines("a\nb\nc\nd", [([1, 2], ""), ([3], ""), ([4], ""), ([5], "")], [])
        self.assertEqual(got, [[1], [2], [3], [4]])

    def testCodeLinesFollowMatchText(self):
        code = ("import numpy as np\n\ndef q(s, a):\n    target = r + gamma * Q[s2].max()\n"
                "    Q[s, a] += alpha * (target - Q[s, a])")
        got = mapCodeLines(code, [([2], "target = r + gamma"), ([4, 5], "Q[s, a] += alpha"), ([99], "")], [])
        self.assertEqual(got, [[4], [5], []])

    def testCodeVisualStagesUseMatchAndDropImpossibleLines(self):
        v = visual(kind="code", title="t", lang="python", code="x = 1\ny = 2\nz = x + y",
                   stages=[{"lines": [7, 8], "match": "y = 2", "title": "a", "text": "a"},
                           {"lines": [42], "title": "b", "text": "b"}, {"lines": [3], "title": "c", "text": "c"}])
        log = []
        out = cleanVisual(v, log)
        lines = []
        for s in out["stages"]:
            lines.append(s["lines"])
        self.assertEqual(lines, [[2, 3], [3]])
        self.assertTrue(log)

    def testVisualValidationDropsWhatCannotBeDrawn(self):
        log = []
        flow = cleanVisual(visual(kind="flow", title="f", nodes=[{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                                  edges=[{"source": "a", "target": "b"}, {"source": "a", "target": "ghost"}]), log)
        self.assertEqual(flow["edges"], [{"from": "a", "to": "b", "label": ""}])
        self.assertTrue(anyHas(log, "ghost"))
        two = [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}]
        cycle = cleanVisual(visual(kind="cycle", title="c", nodes=two), [])
        self.assertEqual(len(cycle["edges"]), 2, "a cycle without edges is closed in node order")
        self.assertIsNone(cleanVisual(visual(kind="flow", title="f", nodes=[{"id": "a", "label": "A"}]), []))
        grid = cleanVisual(visual(kind="grid", title="g", cells=[[{"text": "1"}, {"text": "2"}], [{"text": "3"}]]), [])
        self.assertEqual([len(grid["cells"][0]), len(grid["cells"][1])], [2, 2])
        params = [{"name": "a", "label": "a", "min": 0, "max": 2, "step": 0.1, "value": 5},
                  {"name": "sin", "label": "no", "min": 0, "max": 1, "step": 0.1, "value": 0}]
        series = [{"label": "bad", "expr": "constructor(x)"}, {"label": "ok", "expr": "a*x"}]
        plot = cleanVisual(visual(kind="plot", title="p", series=series, params=params,
                                  readout="y = {a*2} and {evil()}"), [])
        self.assertEqual(len(plot["series"]), 1)
        self.assertEqual(plot["series"][0]["label"], "ok")
        self.assertEqual(len(plot["params"]), 1)
        self.assertEqual(plot["params"][0]["value"], 2)
        self.assertEqual(plot["readout"], "")
        self.assertIsNone(cleanVisual(visual(kind="plot", title="p", series=[{"label": "x", "expr": "eval(x)"}]), []))
        table = cleanVisual(visual(kind="table", title="t", columns=["a", "b"], rows=[["1"], ["1", "2", "3"]]), [])
        self.assertEqual(table["rows"], [["1", ""], ["1", "2"]])
        self.assertIsNone(cleanVisual(visual(kind="none"), []))


class TestDraftChecks(unittest.TestCase):

    def testPromptExamplesAreNotCopied(self):
        self.assertTrue(copiesExample("Step 1: Discounting keeps the total reward finite"))
        self.assertFalse(copiesExample("Step 1: Rewards arrive one step later"))
        d = sectionDraft()
        d["steps"][0]["title"] = "Discounting keeps the total reward finite"
        self.assertIn("copies an example", checkSection(d)[0])
        self.assertNotIn("Discounting keeps", teachingRules, "the instructions hold no copyable example titles")

    def testNumericChecksNeedExpr(self):
        d = sectionDraft()
        d["steps"][1]["blocks"].append(block(type="check", check_type="numeric", prompt="What is 2 + 2 here?",
                                             answer="4"))
        self.assertIn("expr", checkSection(d)[0])
        d2 = sectionDraft()
        d2["steps"][0]["blocks"][1] = block(type="check", check_type="mcq", prompt="What is the value?",
                                            options=["0.5", "0.6", "0.7"], correct=1, option_feedback=["x", "", "y"])
        self.assertIn("expr", checkSection(d2)[0])

    def testSectionNeedsACheckAndKeyIdeas(self):
        d = sectionDraft()
        d["steps"][0]["blocks"] = [block(type="md", text="no check")]
        self.assertIn("check", checkSection(d)[0])
        d = sectionDraft()
        d["steps"][0]["key_ideas"] = ["only one"]
        self.assertIn("key_ideas", checkSection(d)[0])
        self.assertEqual(checkSection(sectionDraft()), [])

    def testOutlineIsRepaired(self):
        sections = [{"id": "Quiz", "nav": "Quiz", "kind": "quiz", "heading": "Q"},
                    {"id": "A b", "nav": "A", "kind": "teach", "heading": "Rewards arrive late",
                     "concepts": ["X Y", "zzz"]},
                    {"id": "A b", "nav": "B", "kind": "teach", "heading": "Returns add up rewards"}]
        o = draft(unitOutlineSchema, {"title": "T", "lead": "L", "sections": sections})
        self.assertEqual(fixOutline(o, "python", ["x-y", "w"]), [])
        kinds = []
        ids = set()
        for s in o["sections"]:
            kinds.append(s["kind"])
            ids.add(s["id"])
        self.assertEqual(kinds, ["teach", "teach", "code", "cheatsheet", "quiz"])
        self.assertEqual(len(ids), 5)
        self.assertEqual(o["sections"][0]["concepts"], ["x-y"])
        few = []
        for sid, kind in (("a", "teach"), ("q", "quiz"), ("c", "cheatsheet")):
            few.append(draft(outlineSectionSchema, {"id": sid, "nav": sid, "kind": kind, "heading": sid}))
        self.assertTrue(fixOutline({"title": "T", "lead": "L", "tags": [], "sections": few}))

    def testKeyIdeaOverlap(self):
        found, missing = keyIdeaOverlap("Later rewards count less because gamma shrinks them",
                                        ["later rewards count less", "sum stays finite"])
        self.assertEqual(found, ["later rewards count less"])
        self.assertEqual(missing, ["sum stays finite"])

    def testDocumentLabels(self):
        self.assertEqual(docLabel("", "COMP3003_Lecture-8-1.pdf"), "COMP3003 Lecture-8-1")
        self.assertEqual(docLabel("COMP3003 Lecture 7: RL foundations", "x.pdf"), "COMP3003 Lecture 7: RL foundations")
        self.assertEqual(docLabel("lecture7.pdf", "lecture7.pdf"), "lecture7")


class TestCodeChecks(unittest.TestCase):

    #a real run of qwen2.5 14b, tests used undefined names and were random
    def testExerciseTestsMustPassOnTheSolutionAndFailOnTheStarter(self):
        tests = ["assert double(2) == 4", "assert double(q) == s", "assert double(3) == 7",
                 "assert double(0) is None or True"]
        d = exerciseSection(tests, ["doubles", "undefined names", "wrong expectation", "always passes"])
        self.assertEqual(asyncio.run(checkCode(d, False, sandboxForTests())), [])
        ex = d["steps"][0]["blocks"][0]
        self.assertEqual(ex["test_names"], ["doubles"])
        self.assertEqual(ex["tests"], ["assert double(2) == 4"])

    def testExerciseWithoutUsableTestsIsReportedThenBecomesReviewOnly(self):
        d = exerciseSection(["assert double(q) == s"], ["broken"])
        problems = asyncio.run(checkCode(d, False, sandboxForTests()))
        self.assertTrue(problems)
        self.assertIn("FAILS on your own solution", problems[0])
        self.assertEqual(asyncio.run(checkCode(d, True, sandboxForTests())), [])
        self.assertEqual(d["steps"][0]["blocks"][0]["tests"], [])

    def testPythonCodeMustCompile(self):
        d = draft(sectionDraftSchema, {
            "steps": [{"title": "Step 1: code", "level": "building", "key_ideas": ["a", "b"],
                       "blocks": [{"type": "code", "lang": "python", "code": "def f(:\n  pass"}]}],
            "panel": {"kind": "code", "title": "p", "lang": "python", "code": "x = = 1"}})
        problems = asyncio.run(checkCode(d, False, sandboxForTests()))
        self.assertEqual(len(problems), 2)
        for p in problems:
            self.assertIn("syntax error", p)


if __name__ == "__main__":
    unittest.main()
