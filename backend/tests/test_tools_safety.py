#tests for the shared safety checks of template params
import unittest

from learnanything.tools.safety import dotQuote
from learnanything.tools.safety import latexProblems
from learnanything.tools.safety import uniqueIds


class TestLatex(unittest.TestCase):

    def testAllowedMathPasses(self):
        for text in ("x^2 + 2x + 1", r"\frac{a}{b} = \sqrt{c}", r"\int_0^1 x\,dx", r"\left( x \right)", r"\text{area}"):
            with self.subTest(text=text):
                self.assertEqual(latexProblems(text), [])

    def testDangerousMacrosFail(self):
        cases = [r"\input{/etc/passwd}", r"\write18{ls}", r"\def\x{1}", r"\catcode`\^=7", r"^^5cinput",
                 r"\csname input\endcsname", r"\usepackage{x}", r"\openin", r"\immediate", "a % comment", "$x$",
                 "#1", r"\newcommand{\a}{b}", r"\unknownmacro"]
        for text in cases:
            with self.subTest(text=text):
                self.assertNotEqual(latexProblems(text), [])

    def testLengthCap(self):
        self.assertNotEqual(latexProblems("x" * 301), [])


class TestDot(unittest.TestCase):

    def testQuotesAndBackslashesAreEscaped(self):
        self.assertEqual(dotQuote('a "b" \\N'), '"a \\"b\\" \\\\N"')
        self.assertEqual(dotQuote("two\nlines"), '"two\\nlines"')


class TestIds(unittest.TestCase):

    def testDuplicateIds(self):
        self.assertEqual(uniqueIds([{"id": "a"}, {"id": "b"}], "nodes"), [])
        self.assertEqual(uniqueIds([{"id": "a"}, {"id": "a"}], "nodes"), ["nodes has the id a twice"])


if __name__ == "__main__":
    unittest.main()
