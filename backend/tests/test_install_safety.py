#regression tests of the D2 audit, first run consent, Ctrl+C and cancel of a silent program
import argparse
import sys
import threading
import time
import unittest
from unittest import mock

from installtesting import makeManager
from testing import tempFolder

from learnanything.install import __main__ as cli
from learnanything.install.runner import Cancelled
from learnanything.install.runner import Runner
from learnanything.install.starter import setupDone


#a standard input that is or is not a terminal
class FakeStdin:

    def __init__(self, terminal):
        self.terminal = terminal

    def isatty(self):
        return self.terminal


#a line handler that drops the line
def ignore(line):
    pass


#the arguments of a starter run
def starterArgs(**kw):
    values = {"starter": True, "list": False, "yes": False, "no_preload": True, "force": False}
    values.update(kw)
    return argparse.Namespace(**values)


class TestFirstRunConsent(unittest.TestCase):

    def testNoTerminalInstallsNothingWithoutYes(self):
        folder = tempFolder(self)
        manager, runner, world = makeManager(folder, "macos", ["brew", "uv"], commands=["ollama"])
        stdin = FakeStdin(False)
        with mock.patch("builtins.print"), mock.patch.object(cli.sys, "stdin", stdin), \
                mock.patch("builtins.input") as asked:
            code = cli.runStarter(starterArgs(), manager)
        self.assertEqual(code, 0)
        asked.assert_not_called()
        self.assertEqual(runner.calls, [])
        #no marker, so the next start in a terminal asks
        self.assertFalse(setupDone(folder / "data"))

    def testYesStillInstallsWithoutATerminal(self):
        stdin = FakeStdin(False)
        with mock.patch.object(cli.sys, "stdin", stdin):
            self.assertTrue(cli.confirm(starterArgs(yes=True)))

    def testTerminalAsks(self):
        stdin = FakeStdin(True)
        with mock.patch.object(cli.sys, "stdin", stdin), mock.patch("builtins.input", side_effect=["n"]):
            self.assertFalse(cli.confirm(starterArgs()))

    def testCtrlCCancelsTheJob(self):
        folder = tempFolder(self)
        manager, runner, world = makeManager(folder, "macos", ["brew", "uv"], commands=["ollama"])
        with mock.patch("builtins.print"), mock.patch.object(cli, "confirm", return_value=True), \
                mock.patch.object(cli, "follow", side_effect=KeyboardInterrupt), \
                mock.patch.object(manager, "cancel", wraps=manager.cancel) as cancel:
            code = cli.runStarter(starterArgs(), manager)
        self.assertEqual(code, 130)
        cancel.assert_called_once()
        self.assertFalse(setupDone(folder / "data"))


class TestRunnerCancel(unittest.TestCase):

    def testCancelStopsAProgramThatPrintsNothing(self):
        cancel = threading.Event()
        argv = [sys.executable, "-c", "import time; time.sleep(30)"]
        threading.Timer(0.3, cancel.set).start()
        started = time.monotonic()
        with self.assertRaises(Cancelled):
            Runner().run(argv, ignore, cancel)
        self.assertLess(time.monotonic() - started, 10)

    def testNormalRunReturnsTheExitCode(self):
        lines = []
        argv = [sys.executable, "-c", "print('hi'); raise SystemExit(3)"]
        code = Runner().run(argv, lines.append, threading.Event())
        self.assertEqual(code, 3)
        self.assertEqual(lines, ["hi"])


if __name__ == "__main__":
    unittest.main()
