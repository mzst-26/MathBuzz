#tests for the sympy integration, the safe parser and every template run in the worker process
import importlib.util
import sys
import unittest

from testing import tempFolder
from toolfixtures import FakeSandbox
from toolfixtures import Holder

from learnanything.core.coord import Activity
from learnanything.tools.artifacts import ArtifactStore
from learnanything.tools.detect import Detector
from learnanything.tools.registry import ToolRegistry
from learnanything.tools.registry import defaultToolsDir
from learnanything.tools.runner import ToolRunner

hasSympy = importlib.util.find_spec("sympy") is not None


#the mathparse helper of the sympy templates
def mathparse():
    sys.path.insert(0, str(defaultToolsDir / "sympy" / "templates"))
    import mathparse as module
    return module


@unittest.skipUnless(hasSympy, "sympy is not installed")
class TestSafeParser(unittest.TestCase):

    def testPlainAndLatexInput(self):
        parser = mathparse()
        for text in ("2x + 3", "x^2 sin(x)", r"\frac{1}{x+1}", r"\sqrt{x} + \pi", "3x - 4 = 11", "e^(2x)"):
            with self.subTest(text=text):
                value, problem = parser.readMaths(text)
                self.assertEqual(problem, "")
                self.assertIsNotNone(value)

    def testCodeIsRefused(self):
        parser = mathparse()
        cases = ["__import__('os').system('ls')", "x.__class__", "exec(1)", "open('f')", "lambda: 1", "x; y",
                 "[x for x in y]", "x if y else z", "'text'", "eval(x)", "a = b = c", "x" * 301]
        for text in cases:
            with self.subTest(text=text):
                value, problem = parser.readMaths(text)
                self.assertIsNone(value)
                self.assertNotEqual(problem, "")

    def testDeclaredLongNames(self):
        parser = mathparse()
        value, problem = parser.readMaths("mass * g", ["mass"])
        self.assertEqual(problem, "")
        value, problem = parser.readMaths("mass * g")
        self.assertIn("unknown name", problem)


@unittest.skipUnless(hasSympy, "sympy is not installed")
class TestSympyRuns(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        folder = tempFolder(self)
        self.registry = ToolRegistry(defaultToolsDir, Detector(searchPath=""))
        self.registry.load()
        await self.registry.detect()
        self.sandbox = FakeSandbox()
        self.runner = ToolRunner(self.registry, ArtifactStore(folder / "artifacts"), Holder(self.sandbox),
                                 activity=Activity())
        self.runner.timeouts["fast"] = 30
        self.runner.timeouts["medium"] = 30

    async def asyncTearDown(self):
        await self.runner.stop()

    async def call(self, actionId, templateId, params):
        return await self.runner.submit("sympy", actionId, templateId, params, wait=True)

    async def testEveryExampleRuns(self):
        manifest = self.registry.tool("sympy")
        for action in manifest["actions"]:
            for card in self.registry.templatesFor("sympy", action["id"]):
                with self.subTest(template=card["id"]):
                    job = await self.call(action["id"], card["id"], card["example"])
                    self.assertEqual(job["status"], "done", job.get("error"))
                    self.assertIsInstance(job["artifact"]["result"], dict)
        self.assertTrue(len(self.sandbox.calls) >= 14)
        roots = " ".join(self.sandbox.calls[0]["readRoots"])
        self.assertIn("site-packages", roots)

    async def testEquivalenceVerdicts(self):
        job = await self.call("check", "checkEquivalent", {"before": "(x+1)^2", "after": "x^2 + 2x + 1"})
        self.assertTrue(job["artifact"]["result"]["equal"])
        job = await self.call("check", "checkEquivalent", {"before": "(x+1)^2", "after": "x^2 + 1"})
        result = job["artifact"]["result"]
        self.assertFalse(result["equal"])
        self.assertIn("x", result["counterexample"])
        job = await self.call("check", "checkEquivalent", {"before": "2x + 3 = 11", "after": "x = 4"})
        self.assertTrue(job["artifact"]["result"]["equal"])
        job = await self.call("check", "checkEquivalent", {"before": "2x + 3 = 11", "after": "x = 7"})
        self.assertFalse(job["artifact"]["result"]["equal"])

    async def testSolveAndCheckAnswers(self):
        job = await self.call("solve", "solveEquation", {"equation": "2x^2 - 8 = 0"})
        self.assertEqual(job["artifact"]["result"]["solutions"], ["-2", "2"])
        job = await self.call("check", "checkSolution", {"equation": "x^2 - 5x + 6 = 0", "values": ["2"]})
        result = job["artifact"]["result"]
        self.assertTrue(result["allCorrect"])
        self.assertEqual(result["missing"], ["3"])

    async def testDerivativeStepsNameRules(self):
        job = await self.call("differentiate", "differentiate", {"expression": "x^2 sin(x)"})
        rules = []
        for step in job["artifact"]["result"]["steps"]:
            rules.append(step["rule"])
        self.assertIn("product rule", rules[0])

    async def testBadMathsFailsWithAClearMessage(self):
        job = await self.call("differentiate", "differentiate", {"expression": "__import__('os')"})
        self.assertEqual(job["status"], "failed")
        self.assertIn("not allowed", job["error"])

    async def testPlotHasSvg(self):
        job = await self.call("plot", "plotFunction", {"expression": "sin(x)"})
        names = []
        for item in job["artifact"]["files"]:
            names.append(item["name"])
        self.assertIn("plot.svg", names)


if __name__ == "__main__":
    unittest.main()
