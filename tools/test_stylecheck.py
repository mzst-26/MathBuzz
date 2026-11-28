#tests for the style checker
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stylecheck


#join lines of code into one source text
def snippet(*lines):
    return "\n".join(lines) + "\n"


#return the rule names found in a source text
def rulesIn(text):
    found = []
    for item in stylecheck.checkSource(text):
        found.append(item[1])
    return found


class TestCamelCase(unittest.TestCase):

    #a camelCase function and variable pass
    def testGoodNamesPass(self):
        text = snippet("def findCreds(folderPath):", "    fullPath = folderPath + 'x'", "    return fullPath")
        self.assertNotIn("camel-case", rulesIn(text))

    #a snake_case function name is found
    def testSnakeFunctionFails(self):
        text = snippet("def find_creds():", "    return 1")
        self.assertIn("camel-case", rulesIn(text))

    #a snake_case variable name is found
    def testSnakeVariableFails(self):
        text = snippet("backup_location = 1")
        self.assertIn("camel-case", rulesIn(text))

    #an UPPER_CASE constant is found
    def testUpperConstantFails(self):
        text = snippet("GUARD_FILE = '/etc/x'")
        self.assertIn("camel-case", rulesIn(text))

    #a loop variable and an argument are checked too
    def testLoopAndArgumentFail(self):
        text = snippet("def run(file_list):", "    for the_item in file_list:", "        print(the_item)")
        found = stylecheck.checkSource(text)
        self.assertEqual(len(found), 2)

    #dunder methods and self are not flagged
    def testDunderAndSelfPass(self):
        text = snippet("class Scanner:", "    def __init__(self, creds):", "        self.creds = creds")
        self.assertNotIn("camel-case", rulesIn(text))

    #single letters are allowed
    def testSingleLetterPasses(self):
        text = snippet("for i in range(3):", "    x = i")
        self.assertNotIn("camel-case", rulesIn(text))

    #a PascalCase class passes and a snake_case class fails
    def testClassNames(self):
        self.assertNotIn("camel-case", rulesIn(snippet("class Scanner:", "    pass")))
        self.assertIn("camel-case", rulesIn(snippet("class my_scanner:", "    pass")))

    #attributes stored on self are checked
    def testAttributeStoreFails(self):
        text = snippet("class Box:", "    def fill(self):", "        self.last_value = 1")
        self.assertIn("camel-case", rulesIn(text))

    #the exception name of an except clause is checked
    def testExceptNameFails(self):
        text = snippet("try:", "    pass", "except ValueError as bad_error:", "    pass")
        self.assertIn("camel-case", rulesIn(text))


class TestTypeHints(unittest.TestCase):

    #plain arguments and returns pass
    def testPlainPasses(self):
        self.assertNotIn("type-hint", rulesIn(snippet("def add(a, b):", "    return a + b")))

    #an argument hint is found
    def testArgumentHintFails(self):
        self.assertIn("type-hint", rulesIn(snippet("def add(a: int, b):", "    return a")))

    #a return hint is found
    def testReturnHintFails(self):
        self.assertIn("type-hint", rulesIn(snippet("def add(a, b) -> int:", "    return a")))

    #an annotated variable is found
    def testVariableHintFails(self):
        self.assertIn("type-hint", rulesIn(snippet("count: int = 0")))


class TestComprehensions(unittest.TestCase):

    #a for loop passes
    def testLoopPasses(self):
        text = snippet("items = []", "for x in range(3):", "    items.append(x)")
        self.assertNotIn("comprehension", rulesIn(text))

    #a list comprehension is found
    def testListComprehensionFails(self):
        self.assertIn("comprehension", rulesIn(snippet("doubles = [x * 2 for x in range(3)]")))

    #a dict comprehension is found
    def testDictComprehensionFails(self):
        self.assertIn("comprehension", rulesIn(snippet("pairs = {x: x for x in range(3)}")))

    #a set comprehension is found
    def testSetComprehensionFails(self):
        self.assertIn("comprehension", rulesIn(snippet("seen = {x for x in range(3)}")))

    #a generator expression is found
    def testGeneratorFails(self):
        self.assertIn("comprehension", rulesIn(snippet("total = sum(x for x in range(3))")))


class TestLambdas(unittest.TestCase):

    #a def passes
    def testDefPasses(self):
        self.assertNotIn("lambda", rulesIn(snippet("def double(x):", "    return x * 2")))

    #a lambda is found
    def testLambdaFails(self):
        self.assertIn("lambda", rulesIn(snippet("double = lambda x: x * 2")))


class TestDataclasses(unittest.TestCase):

    #a plain class passes
    def testPlainClassPasses(self):
        self.assertNotIn("dataclass", rulesIn(snippet("class Point:", "    pass")))

    #the dataclass decorator is found
    def testDecoratorFails(self):
        text = snippet("@dataclass", "class Point:", "    x: int = 0")
        self.assertIn("dataclass", rulesIn(text))

    #the dataclasses import is found
    def testImportFails(self):
        self.assertIn("dataclass", rulesIn(snippet("from dataclasses import dataclass")))
        self.assertIn("dataclass", rulesIn(snippet("import dataclasses")))


class TestDocstrings(unittest.TestCase):

    #a comment above a def passes
    def testCommentPasses(self):
        text = snippet("#adds two numbers", "def add(a, b):", "    return a + b")
        self.assertNotIn("docstring", rulesIn(text))

    #a docstring in a function is found
    def testFunctionDocstringFails(self):
        text = snippet("def add(a, b):", '    "adds two numbers"', "    return a + b")
        self.assertIn("docstring", rulesIn(text))

    #a docstring in a class and in a module is found
    def testClassAndModuleDocstringFail(self):
        self.assertIn("docstring", rulesIn(snippet("class Box:", '    "a box"', "    pass")))
        self.assertIn("docstring", rulesIn(snippet('"a module"', "x = 1")))


class TestEolComments(unittest.TestCase):

    #a comment on its own line passes
    def testOwnLinePasses(self):
        self.assertNotIn("eol-comment", rulesIn(snippet("#set the count", "count = 1")))

    #a comment after code is found
    def testEndOfLineFails(self):
        self.assertIn("eol-comment", rulesIn(snippet("count = 1  #set the count")))

    #a hash inside a string is not a comment
    def testHashInStringPasses(self):
        self.assertNotIn("eol-comment", rulesIn(snippet('label = "item #2"')))


class TestCommentSpace(unittest.TestCase):

    #no space after the hash passes
    def testNoSpacePasses(self):
        self.assertNotIn("comment-space", rulesIn(snippet("#set the count", "count = 1")))

    #a space after the hash is found
    def testSpaceFails(self):
        self.assertIn("comment-space", rulesIn(snippet("# set the count", "count = 1")))

    #a shebang on the first line is allowed
    def testShebangPasses(self):
        self.assertNotIn("comment-space", rulesIn(snippet("#!/usr/bin/env python3", "x = 1")))


class TestCommentPlain(unittest.TestCase):

    #plain text passes, including a hyphen inside a word
    def testPlainPasses(self):
        self.assertNotIn("comment-plain", rulesIn(snippet("#re-run the check after the save", "x = 1")))

    #a bullet is found
    def testBulletFails(self):
        self.assertIn("comment-plain", rulesIn(snippet("#- first step", "x = 1")))

    #an arrow is found
    def testArrowFails(self):
        self.assertIn("comment-plain", rulesIn(snippet("#read then write -> save", "x = 1")))

    #a banner is found
    def testBannerFails(self):
        self.assertIn("comment-plain", rulesIn(snippet("#=== setup ===", "x = 1")))
        self.assertIn("comment-plain", rulesIn(snippet("#-----", "x = 1")))

    #an apostrophe is found
    def testApostropheFails(self):
        self.assertIn("comment-plain", rulesIn(snippet("#it's the count", "x = 1")))

    #a rule 0 note may contain anything
    def testRuleZeroNotePasses(self):
        text = snippet("#rule 0: the library's name is fixed", "myName = 1")
        self.assertNotIn("comment-plain", rulesIn(text))


class TestOneStatement(unittest.TestCase):

    #one statement per line passes
    def testSeparateLinesPass(self):
        self.assertNotIn("one-statement", rulesIn(snippet("a = 1", "b = 2")))

    #a semicolon joins two statements and is found
    def testSemicolonFails(self):
        found = stylecheck.checkSource(snippet("a = 1; b = 2"))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][1], "one-statement")

    #a one-line if block is found
    def testOneLineIfFails(self):
        self.assertIn("one-statement", rulesIn(snippet("if True: x = 1")))

    #a one-line def is found
    def testOneLineDefFails(self):
        self.assertIn("one-statement", rulesIn(snippet("def f(): return 1")))


class TestLineLength(unittest.TestCase):

    #a line of 120 characters passes
    def testLimitPasses(self):
        self.assertNotIn("long-line", rulesIn("x = '" + "a" * 114 + "'\n"))

    #a line of 121 characters is found
    def testOverLimitFails(self):
        self.assertIn("long-line", rulesIn("x = '" + "a" * 115 + "'\n"))


class TestFileLength(unittest.TestCase):

    #500 lines pass
    def testLimitPasses(self):
        self.assertNotIn("file-length", rulesIn("x = 1\n" * 500))

    #501 lines are found
    def testOverLimitFails(self):
        self.assertIn("file-length", rulesIn("x = 1\n" * 501))


class TestExceptions(unittest.TestCase):

    #a rule 0 comment above the line exempts that line
    def testRuleZeroExemptsNextLine(self):
        text = snippet("#rule 0: the library needs this name", "my_name = 1", "other_name = 2")
        found = stylecheck.checkSource(text)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][0], 3)

    #a rule 0 comment exempts a decorated def under its decorator
    def testRuleZeroCoversDecorator(self):
        text = snippet("#rule 0: Hypothesis needs this form", "@given(x)", "def check_x(x):", "    pass")
        self.assertNotIn("camel-case", rulesIn(text))

    #a compat block keeps old names until the next blank line
    def testCompatBlockAllowsOldNames(self):
        text = snippet("#compat until the cleanup pass", "old_name = newName", "OLD_VALUE = newValue", "",
                       "other_name = 2")
        found = stylecheck.checkSource(text)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][0], 5)

    #a compat block only skips the name rule
    def testCompatBlockKeepsOtherRules(self):
        text = snippet("#compat until the cleanup pass", "old_name = [x for x in range(3)]")
        self.assertEqual(rulesIn(text), ["comprehension"])

    #a syntax error is reported as a parse error
    def testSyntaxErrorIsReported(self):
        self.assertIn("parse-error", rulesIn(snippet("def broken(:")))


class TestCollectAndSummary(unittest.TestCase):

    #a folder walk finds python files and skips the caches
    def testCollectFiles(self):
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "__pycache__"))
            os.makedirs(os.path.join(folder, "sub"))
            keepPath = os.path.join(folder, "sub", "keep.py")
            with open(keepPath, "w", encoding="utf-8") as handle:
                handle.write("x = 1\n")
            with open(os.path.join(folder, "__pycache__", "skip.py"), "w", encoding="utf-8") as handle:
                handle.write("x = 1\n")
            files = stylecheck.collectFiles([folder])
            self.assertEqual(files, [os.path.normpath(keepPath)])

    #an unreadable file gives a read error
    def testMissingFileIsReported(self):
        found = stylecheck.checkFile("/no/such/folder/file.py")
        self.assertEqual(found[0][1], "read-error")

    #the summary lists the per rule and per file counts
    def testSummaryCounts(self):
        results = {"a.py": [(1, "camel-case", "x"), (2, "lambda", "y")], "b.py": []}
        text = stylecheck.summaryText(results)
        self.assertIn("violations: 2", text)
        self.assertIn("  camel-case: 1", text)
        self.assertIn("  lambda: 1", text)
        self.assertIn("2  a.py  [camel-case=1, lambda=1]", text)

    #the checker passes its own source
    def testCheckerPassesItself(self):
        here = os.path.dirname(os.path.abspath(__file__))
        self.assertEqual(stylecheck.checkFile(os.path.join(here, "stylecheck.py")), [])

    #the command line exits 1 on a bad file and 0 on a good one
    def testExitCodes(self):
        with tempfile.TemporaryDirectory() as folder:
            badPath = os.path.join(folder, "bad.py")
            goodPath = os.path.join(folder, "good.py")
            with open(badPath, "w", encoding="utf-8") as handle:
                handle.write("def bad_name():\n    return 1\n")
            with open(goodPath, "w", encoding="utf-8") as handle:
                handle.write("#returns one\ndef goodName():\n    return 1\n")
            #the printed report is not what this test checks
            with contextlib.redirect_stdout(io.StringIO()):
                badCode = stylecheck.main([badPath])
                goodCode = stylecheck.main([goodPath])
            self.assertEqual(badCode, 1)
            self.assertEqual(goodCode, 0)


if __name__ == "__main__":
    unittest.main()
