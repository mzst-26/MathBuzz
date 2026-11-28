#Draw it, the safe formula parser and the chart validator, numbers from the Study Hub core.js
import math
import unittest

from learnanything.tutor.drawit import parseSpec
from learnanything.tutor.drawit import validateSpec
from learnanything.tutor.formula import evaluate
from learnanything.tutor.formula import parseExpr

#formula, value at 2 and at -0.5 or the error, from core.js parseExpr
formulaVectors = [
    ("2x+1", [5, 0]), ("-x^2", [-4, -0.25]), ("2^-1", [0.5, 0.5]), ("3(x+1)", [9, 1.5]),
    ("sin(x)/x", [0.45464871341284085, 0.958851077208406]), ("max(x,1,2)", [2, 2]), ("x**2", [4, 0.25]),
    ("2 pi x", [12.566370614359172, -3.141592653589793]), ("exp(-x)", [0.1353352832366127, 1.6487212707001282]),
    ("import os", 'unknown name "import"'), ("x+", "formula ends too early"), ("min(x)", "min needs 2 to 8 values"),
    ("1e3*x", [2000, -500]), ("sqrt(x)", [1.4142135623730951, None]), ("2 3", 'unexpected "3"'),
    ("((((x))))", [2, -0.5]), ("abs(-3)", [3, 3]),
]


class TestFormula(unittest.TestCase):

    def testStudyHubVectors(self):
        for source, want in formulaVectors:
            with self.subTest(formula=source):
                tree, problem = parseExpr(source)
                if isinstance(want, str):
                    self.assertIsNone(tree)
                    self.assertEqual(problem, want)
                    continue
                self.assertEqual(problem, "")
                self.assertAlmostEqual(evaluate(tree, 2), want[0], places=12)
                low = evaluate(tree, -0.5)
                if want[1] is None:
                    self.assertTrue(math.isnan(low))
                else:
                    self.assertAlmostEqual(low, want[1], places=12)

    def testNothingIsExecuted(self):
        for source in ("__import__('os')", "x.real", "[x]", "x; 1", "lambda", "e" * 300, "(" * 50 + "x" + ")" * 50):
            with self.subTest(formula=source[:20]):
                tree, problem = parseExpr(source)
                self.assertIsNone(tree)
                self.assertTrue(problem)

    def testUnicodeSymbols(self):
        tree, problem = parseExpr("2×x−1÷2 + π")
        self.assertEqual(problem, "")
        self.assertAlmostEqual(evaluate(tree, 1), 1.5 + math.pi)


class TestSpec(unittest.TestCase):

    def testFunctionIsSampledOnTheServer(self):
        spec, problem = validateSpec({"type": "function", "title": "Sig", "expr": "1/(1+exp(-x))", "x": [6, -6]})
        self.assertEqual(problem, "")
        self.assertEqual(spec["x"], [-6, 6])
        self.assertEqual(len(spec["points"]), 200)
        self.assertAlmostEqual(spec["points"][0][1], 0.0024726231566347743)
        self.assertAlmostEqual(spec["points"][-1][1], 0.9975273768433653)
        self.assertEqual(spec["xlabel"], "x")
        self.assertEqual(spec["ylabel"], "y")

    def testEmptyRangeIsWidened(self):
        spec, problem = validateSpec({"type": "function", "title": "Log", "expr": "log(x)", "x": [1, 1]})
        self.assertEqual(spec["x"], [-4, 6])
        self.assertEqual(len(spec["points"]), 120)
        self.assertAlmostEqual(spec["points"][0][0], 0.020100502512562457)

    def testBarsFlowAndErrors(self):
        bars, problem = validateSpec({"type": "bars", "title": "", "labels": ["a", ""], "values": [1, 2, 3]})
        self.assertEqual(bars, {"type": "bars", "title": "Chart", "labels": ["a", "(2)"], "values": [1, 2]})
        flow, problem = validateSpec({"type": "flow", "title": "Loop", "nodes": ["A", "B"],
                                      "edges": [[0, 1, "go"], [1, 1, "self"], [0, 5], [1, 0]]})
        self.assertEqual(flow["edges"], [[0, 1, "go"], [1, 0, ""]])
        spec, problem = validateSpec({"type": "points", "title": "P", "points": [[1, 2], [3, "x"]]})
        self.assertIsNone(spec)
        self.assertEqual(problem, "each point must be [x, y]")
        spec, problem = validateSpec({"type": "pie"})
        self.assertEqual(problem, "unknown chart type")
        spec, problem = validateSpec({"type": "flow", "title": "T", "nodes": ["A", "B"], "edges": [[True, 1]]})
        self.assertEqual(problem, "edge box numbers must be whole numbers")

    def testTextIsCleaned(self):
        spec, problem = validateSpec({"type": "bars", "title": "a\x00b " + "t" * 200, "labels": ["<b>x</b>"],
                                      "values": [1]})
        self.assertEqual(len(spec["title"]), 80)
        self.assertTrue(spec["title"].startswith("a b"))
        self.assertEqual(spec["labels"], ["<b>x</b>"])

    def testParseSpecFindsTheObject(self):
        spec, problem = parseSpec('Here: {"type":"bars","title":"T","labels":["a"],"values":[2]} done')
        self.assertEqual(spec["values"], [2])
        spec, problem = parseSpec("no json")
        self.assertEqual(problem, "no JSON object")


if __name__ == "__main__":
    unittest.main()
