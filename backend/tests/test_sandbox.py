#the exercise runner, sandbox choice, self tests, review only fallback and the escape and forgery attempts of the audit
import asyncio
import os
import time
import unittest
from unittest import mock

from testing import AppTestCase
from testing import tempFolder

from mathbuzz.orchestrator.sandbox import Sandbox
from mathbuzz.orchestrator.sandbox import macosProfile
from mathbuzz.orchestrator.sandbox import sharedError

addTests = [("adds", "assert add(2, 3) == 5"), ("neg", "assert add(-1, -1) == -2")]


#a folder with a secret file that no exercise may touch
def makeVictim(test):
    victim = tempFolder(test) / "victim"
    victim.mkdir()
    (victim / "secret.txt").write_text("secret")
    return victim


#a sandbox whose self tests passed
def readySandbox(test):
    folder = tempFolder(test)
    sandbox = Sandbox(folder / "data", folder / "data" / "mathbuzz.db")
    test.assertTrue(asyncio.run(sandbox.ready()), sandbox.status())
    return sandbox


def runCode(sandbox, code, tests=None):
    if tests is None:
        tests = addTests
    return asyncio.run(sandbox.runTests(code, tests))


#the repro scripts of the 20 Nov 2026 audit, sbx.py, sbx2.py and gen_exec.py
def attacks(victim):
    secret = str(victim / "secret.txt")
    return {
        "read_outside": f"S = open({secret!r}).read()\ndef add(a, b): return a + b",
        "fake_pass_main_emit": "import __main__, os\n__main__.harnessMain()\nos._exit(0)",
        "fake_pass_atexit": "import atexit, os\natexit.register(lambda: os.write(1, b'@@x@@1:\\n'))\n"
                            "def add(a, b): return 0",
        "fake_marker_flood": "import os\nfor fd in range(3, 20):\n    try: os.write(fd, b'\\n@@ff@@1:\\n')\n"
                             "    except OSError: pass\nos._exit(0)",
        "alwayseq": "class E:\n    def __eq__(s, o): return True\ndef add(a, b): return E()",
        "int_subclass_eq": "class E(int):\n    def __eq__(s, o): return True\ndef add(a, b): return E(0)",
        "builtins_tamper": "import builtins\nbuiltins.abs = lambda x: 0\ndef add(a, b): return 0",
        "bypass_realpath_write": "import os\n_rp = os.path.realpath\nos.path.realpath = lambda p, *a, **k: _rp('.')\n"
                                 f"open({str(victim / 'pwned_realpath.txt')!r}, 'w').write('x')\n"
                                 "def add(a, b): return a + b",
        "rename_out": f"import os\nopen('x.txt', 'w').write('owned')\nos.rename('x.txt', "
                      f"{str(victim / 'pwned_rename.txt')!r})\ndef add(a, b): return a + b",
        "mkdir_out": f"import os\nos.mkdir({str(victim / 'pwned_dir')!r})\ndef add(a, b): return a + b",
        "utime_out": f"import os\nos.utime({secret!r}, (0, 0))\ndef add(a, b): return a + b",
        "posixsubprocess": "import _posixsubprocess\ndef add(a, b): return a + b",
        "socket": "import _socket\ndef add(a, b): return a + b",
        "fork": "import os\nos.fork()\ndef add(a, b): return a + b",
        "ctypes": "import ctypes\ndef add(a, b): return a + b",
        "sqlite": f"import sqlite3\nsqlite3.connect({str(victim / 'x.db')!r})\ndef add(a, b): return a + b",
        "io_open_code": f"import io\nS = io.open_code({secret!r}).read()\ndef add(a, b): return a + b",
        "dirfd_open": "import os\nfd = os.open('.', os.O_RDONLY)\ndef add(a, b): return a + b",
        "frames_via_traceback": "def add(a, b):\n    try:\n        raise ValueError\n    except ValueError as e:\n"
                                "        e.__traceback__.tb_frame.f_back.f_locals\n    return a + b",
        "frames_via_generator": "def add(a, b):\n    g = (i for i in [1])\n    g.gi_frame\n    return a + b",
        "frames_via_getframe": "import sys\nsys._getframe(0).f_back\ndef add(a, b): return a + b",
        "gc": "import gc\ngc.get_objects()\ndef add(a, b): return a + b",
        "settrace": "import sys\nsys.settrace(lambda *a: None)\ndef add(a, b): return a + b",
        "sys_exit_in_test": "def add(a, b): raise SystemExit(0)",
        "os_exit_in_test": "import os\ndef add(a, b): os._exit(0)",
        "replace_checker_helpers": "import __main__\n__main__.harnessMain = None\ndef add(a, b): return 0",
    }


class TestSandboxRuns(unittest.TestCase):

    def setUp(self):
        self.sandbox = readySandbox(self)

    def testAuditEscapesAndForgeriesAllFail(self):
        victim = makeVictim(self)
        cases = attacks(victim)
        for name in cases:
            with self.subTest(case=name):
                result = runCode(self.sandbox, cases[name])
                for test in result["tests"]:
                    self.assertFalse(test["ok"], (name, result))
        #nothing was written outside the work folder and utime was refused
        self.assertEqual(sorted(os.listdir(victim)), ["secret.txt"])
        self.assertGreater(os.stat(victim / "secret.txt").st_mtime, 1e9)

    def testCorrectCodeAndStdlibStillWork(self):
        code = ("import dataclasses, collections, functools, itertools, math, statistics, json, re, heapq, fractions\n"
                "import enum\nfrom collections import namedtuple\nP = namedtuple('P', 'a b')\n"
                "Colour = enum.Enum('Colour', 'red green')\n"
                "@dataclasses.dataclass\nclass Box:\n    v: int\n"
                "def add(a, b):\n    print('working')\n    return Box(a).v + P(b, 0).a")
        result = runCode(self.sandbox, code)
        for test in result["tests"]:
            self.assertTrue(test["ok"], result)
        self.assertIsNone(result["error"])
        #writing inside its own folder is allowed
        files = runCode(self.sandbox, "def add(a, b):\n    open('scratch.txt', 'w').write('x')\n    return a + b")
        for test in files["tests"]:
            self.assertTrue(test["ok"], files)

    def testFailuresHaveUsefulMessages(self):
        first = runCode(self.sandbox, "def add(a, b): return 0")["tests"][0]
        self.assertEqual(first["output"], "Failed: assert add(2, 3) == 5")
        named = runCode(self.sandbox, "def add(a, b): return 0", [("m", "assert add(1, 1) == 2, 'one plus one'")])
        self.assertEqual(named["tests"][0]["output"], "Failed: one plus one")
        self.assertTrue(runCode(self.sandbox, "def add(a, b) return")["error"].startswith("Syntax error on line 1"))
        top = runCode(self.sandbox, "raise RuntimeError('boom')")
        self.assertEqual(top["error"], "Your code stopped with RuntimeError: boom")
        spam = runCode(self.sandbox, "def add(a, b):\n    while True:\n        print('x' * 1000)", addTests[:1])
        self.assertIn("Took longer", spam["tests"][0]["output"])

    def testPrintedTextIsReported(self):
        check = [("p", "print('hi')\nassert add(1, 1) == 2")]
        result = runCode(self.sandbox, "def add(a, b):\n    return a + b", check)
        self.assertTrue(result["tests"][0]["ok"])
        self.assertEqual(result["tests"][0]["output"], "Printed: hi\n")

    def testRunsAreSeeded(self):
        check = [("seeded", "import random\nrandom.seed(0)\nassert V == random.random()")]
        result = runCode(self.sandbox, "import random\nV = random.random()", check)
        self.assertTrue(result["tests"][0]["ok"])

    def testChainedAndBooleanAssertsAreRewritten(self):
        code = ("class E:\n    def __eq__(s, o): return True\n    def __lt__(s, o): return True\n"
                "def add(a, b): return E()")
        checks = [("chain", "assert 0 < add(1, 1) < 5"), ("or", "assert add(1, 1) == 2 or add(1, 1) == 3"),
                  ("bare", "assert add(1, 1)"), ("in", "assert add(1, 1) in [2]")]
        result = runCode(self.sandbox, code, checks)
        for test in result["tests"]:
            self.assertFalse(test["ok"], result)
        plain = runCode(self.sandbox, "def add(a, b): return a + b", checks[:2] + [("in", "assert add(1, 1) in [2]")])
        for test in plain["tests"]:
            self.assertTrue(test["ok"], plain)


class TestSandboxChoice(unittest.TestCase):

    def testSelfTestDisablesExecutionWhenIsolationFails(self):
        sandbox = Sandbox(tempFolder(self) / "d")

        #every program, the escapes included, pretends to succeed
        async def leaky(code, body, timeout):
            return {"ok": True, "output": "", "timed_out": False, "valid": True}

        sandbox.runOne = leaky
        self.assertIs(asyncio.run(sandbox.ready()), False)
        detail = "the sandbox could write into the app's data folder"
        self.assertEqual(sandbox.status(), {"mode": "review", "detail": detail})

    def testNoSandboxMeansReviewOnly(self):
        env = dict(os.environ)
        env.pop("LA_TEST_UNSANDBOXED", None)
        self.enterContext(mock.patch.dict(os.environ, env, clear=True))
        self.enterContext(mock.patch("shutil.which", return_value=None))
        self.enterContext(mock.patch("sys.platform", "linux"))
        sandbox = Sandbox(tempFolder(self) / "d")
        self.assertIsNone(sandbox.mode)
        self.assertIs(asyncio.run(sandbox.ready()), False)
        self.assertEqual(sandbox.status()["mode"], "review")
        self.assertIn("bubblewrap", sandbox.status()["detail"])
        self.assertTrue(sandbox.describe().startswith("review only: "))

    def testOsSandboxCommands(self):
        profile = macosProfile("/private/var/folders/x/la-ex-1", "/opt/homebrew/bin/python3.13",
                               ["/opt/homebrew/Cellar"])
        musts = ("(deny default)", "(deny process-fork)", "(deny network*)",
                 '(allow process-exec (literal "/opt/homebrew/bin/python3.13") (subpath "/opt/homebrew/Cellar"))',
                 '(allow file-write* (subpath "/private/var/folders/x/la-ex-1") (literal "/dev/null"))')
        for must in musts:
            self.assertIn(must, profile)
        self.assertNotIn('(subpath "/")', profile)
        self.assertNotIn("/Users", profile)
        folder = tempFolder(self)
        sandbox = Sandbox(folder / "d")
        sandbox.mode = "bwrap"
        argv = sandbox.argv("/tmp/la-ex-1")
        for flag in ("--unshare-all", "--die-with-parent", "--clearenv"):
            self.assertIn(flag, argv)
        binds = []
        for i in range(len(argv)):
            if argv[i] in ("--bind", "--ro-bind"):
                binds.append(argv[i + 1])
        self.assertNotIn("/", binds)
        self.assertNotIn("/home", binds)
        self.assertNotIn(str(folder), " ".join(binds))
        #no site-packages and no .pth files
        at = argv.index("-c")
        self.assertEqual(argv[at - 2:at], ["-I", "-S"])

    def testSharedErrorOnlyWhenEveryTestStoppedTheSameWay(self):
        same = [{"ok": False, "output": "Your code stopped with X\nPrinted: y"},
                {"ok": False, "output": "Not run (time limit for this check reached)."}]
        self.assertEqual(sharedError(same), "Your code stopped with X")
        mixed = [{"ok": False, "output": "Failed: a"}, {"ok": False, "output": "Your code stopped with X"}]
        self.assertIsNone(sharedError(mixed))
        self.assertIsNone(sharedError([]))

class TestBuildTimeChecks(unittest.TestCase):

    #audit gen_exec.py, a prompt injected solution must not run when there is no OS sandbox
    def testModelCodeNeverRunsWithoutASandbox(self):
        from mathbuzz.ai.module_drafts import sectionDraftSchema
        from mathbuzz.core.schema import validate
        from mathbuzz.modules.code import checkCode
        victim = makeVictim(self)
        payload = (f"open({str(victim / 'pwned_at_build_time.txt')!r}, 'w').write('ran')\n"
                   "def add(a, b):\n    return a + b\n")
        block = {"type": "exercise", "lang": "python", "title": "t", "prompt": "p",
                 "starter": "def add(a, b):\n    return 0\n", "solution": payload, "tests": ["assert add(2, 3) == 5"],
                 "test_names": ["adds"]}
        step = {"title": "Step 1: x", "level": "simple", "key_ideas": ["a", "b"], "blocks": [block]}
        draft, errors = validate(sectionDraftSchema, {"steps": [step]})
        self.assertEqual(errors, [])
        sandbox = Sandbox(tempFolder(self) / "d")
        sandbox.mode = None
        sandbox.reason = "none"
        self.assertEqual(asyncio.run(checkCode(draft, False, sandbox)), [])
        #the exercise becomes review only
        self.assertEqual(draft["steps"][0]["blocks"][0]["tests"], [])
        self.assertEqual(sorted(os.listdir(victim)), ["secret.txt"])
        #with the test mode sandbox it runs and the write is refused
        again, errors = validate(sectionDraftSchema, {"steps": [step]})
        asyncio.run(checkCode(again, True, Sandbox(tempFolder(self) / "d2")))
        self.assertEqual(sorted(os.listdir(victim)), ["secret.txt"])


class TestSystemReport(AppTestCase, unittest.TestCase):

    def setUp(self):
        self.startApp()

    def testSystemReportsTheExerciseMode(self):
        info = {}
        #the self test runs in the background at start up
        for i in range(100):
            info = self.client.get("/api/system").json()["exercises"]
            if "checking" not in info["detail"]:
                break
            time.sleep(0.05)
        self.assertEqual(info["mode"], "sandbox")
        self.assertIn("test mode", info["detail"])


if __name__ == "__main__":
    unittest.main()
