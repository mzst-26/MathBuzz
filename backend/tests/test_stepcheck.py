import unittest

from learnanything.mathbuzz.stepcheck import stepProblems


class StepCheckTests(unittest.TestCase):

    def testCorrectSolvePasses(self):
        self.assertEqual(stepProblems(["2x + 3 = 11", "2x = 8", "x = 4"]), [])

    def testWrongStepIsNamed(self):
        problems = stepProblems(["2x + 3 = 11", "2x = 9", "x = 4.5"])
        self.assertEqual(len(problems), 1)
        self.assertIn("step 2", problems[0])

    def testExpressionRewritesPass(self):
        self.assertEqual(stepProblems(["(x+2)^2", "x^2 + 4x + 4"]), [])

    def testWrongExpansionFails(self):
        self.assertEqual(len(stepProblems(["(x+2)^2", "x^2 + 4"])), 1)

    def testQuadraticRootsKept(self):
        self.assertEqual(stepProblems(["x^2 - 5x + 6 = 0", "(x-2)(x-3) = 0"]), [])

    def testUnparseableStepsAreSkipped(self):
        self.assertEqual(stepProblems(["area of a circle", "pi r^2"]), [])

    def testMixedKindsSkipped(self):
        self.assertEqual(stepProblems(["2x = 8", "x"]), [])


if __name__ == "__main__":
    unittest.main()
