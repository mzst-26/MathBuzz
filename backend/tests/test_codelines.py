#code shown on a page, escaped newlines and long lines of many statements (DEF-03)
import unittest

from learnanything.ai.module_rules import teachingRules
from learnanything.modules.codelines import remapLines
from learnanything.modules.codelines import tidyCode
from learnanything.modules.codelines import unescapeCode
from learnanything.modules.visuals import cleanVisual
from learnanything.ai.module_drafts import draftVisualSchema
from learnanything.core.schema import validate


#a draft visual with every field filled
def draftVisual(data):
    clean, errors = validate(draftVisualSchema, data)
    if errors:
        raise AssertionError(errors)
    return clean


class TestUnescape(unittest.TestCase):

    def testEscapedLineBreaksBecomeRealOnes(self):
        code = "total = 0;\\nfor r = rewards\\n    total = total + r;\\nend"
        self.assertEqual(unescapeCode(code, "matlab"), "total = 0;\nfor r = rewards\n    total = total + r;\nend")

    def testCodeWithRealLineBreaksIsLeftAlone(self):
        code = "x = 1\nprint('a\\nb')"
        self.assertEqual(unescapeCode(code, "python"), code)

    def testEscapesInsideStringsStay(self):
        self.assertEqual(unescapeCode('print("a\\nb")', "python"), 'print("a\\nb")')
        self.assertEqual(unescapeCode('print("a\\nb")\\nx = 1', "python"), 'print("a\\nb")\nx = 1')
        self.assertEqual(unescapeCode("print('it\\'s\\n')\\ny = 2", "python"), "print('it\\'s\\n')\ny = 2")

    def testPythonTripleQuotesStay(self):
        code = 's = """a\\nb"""\\nt = 1'
        self.assertEqual(unescapeCode(code, "python"), 's = """a\\nb"""\nt = 1')

    def testMatlabQuotesAndTranspose(self):
        code = "disp('a\\nb');\\nx = a';\\ny = 'it''s\\n';"
        self.assertEqual(unescapeCode(code, "matlab"), "disp('a\\nb');\nx = a';\ny = 'it''s\\n';")

    def testCommentsEndAtAnEscapedBreak(self):
        self.assertEqual(unescapeCode("x = 1  # note\\ny = 2", "python"), "x = 1  # note\ny = 2")

    def testTabsBecomeRealTabs(self):
        self.assertEqual(unescapeCode("if x:\\n\\ty = 1", "python"), "if x:\n\ty = 1")


class TestSplitLongLines(unittest.TestCase):

    def testLongMatlabLineSplitsAtTopLevelSemicolons(self):
        line = "a = 1; b = 2; c = [1;2;3]; d = \"x;y\"; e = a'; f = 3; g = 4; h = 5; i = 6; j = 7; k = 8; "
        line += "l = 9; m = 10; n = 11"
        code, lineMap = tidyCode(line, "matlab")
        lines = code.split("\n")
        self.assertEqual(lines[0], "a = 1;")
        self.assertIn("c = [1;2;3];", lines)
        self.assertIn('d = "x;y";', lines)
        self.assertIn("e = a';", lines)
        self.assertEqual(lineMap[1], list(range(1, len(lines) + 1)))

    def testShortLinesAreKept(self):
        code, lineMap = tidyCode("x = 1; y = 2;", "matlab")
        self.assertEqual(code, "x = 1; y = 2;")
        self.assertEqual(lineMap, {1: [1]})

    def testPythonDropsTheSemicolonAndKeepsCompoundLines(self):
        long = "x = 1; y = \"a;b\"; " + "z" * 90 + " = [1, 2]  # c;d"
        code, lineMap = tidyCode(long, "python")
        self.assertEqual(code.split("\n")[:2], ["x = 1", 'y = "a;b"'])
        self.assertTrue(code.endswith("# c;d"))
        compound = "if x: a = 1; b = 2; " + "c" * 100 + " = 3"
        self.assertEqual(tidyCode(compound, "python")[0], compound)

    def testStageLinesFollowTheSplit(self):
        lineMap = {1: [1], 2: [2, 3, 4], 3: [5]}
        self.assertEqual(remapLines([2, 3], lineMap), [2, 3, 4, 5])
        self.assertEqual(remapLines([4], lineMap), [6])

    def testCodeVisualIsTidiedAndStagesRemapped(self):
        parts = []
        for i in range(20):
            parts.append(f"v{i} = {i}")
        long = "; ".join(parts) + ";"
        stages = [{"lines": [2], "title": "a", "text": "a"}, {"lines": [3], "title": "b", "text": "b"}]
        code = "start = 0;\\n" + long + "\\nlast = 1;"
        v = draftVisual({"kind": "code", "title": "t", "lang": "matlab", "code": code, "stages": stages})
        out = cleanVisual(v, [])
        lines = out["code"].split("\n")
        self.assertEqual(len(lines), 22)
        self.assertEqual(out["stages"][0]["lines"], list(range(2, 22)))
        self.assertEqual(out["stages"][1]["lines"], [22])

    def testThePromptAsksForMultiLineCode(self):
        self.assertIn("one statement per line", teachingRules)


if __name__ == "__main__":
    unittest.main()
