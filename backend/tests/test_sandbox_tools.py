#the OS sandbox for tool processes, wrapCommand for bubblewrap and macOS, its self test and its status
import asyncio
import unittest
from unittest import mock

from testing import tempFolder

from learnanything.orchestrator.sandbox import Sandbox
from learnanything.orchestrator.toolwrap import ToolProbe
from learnanything.orchestrator.toolwrap import macosToolProfile
from learnanything.orchestrator.toolwrap import safeRoots


#a fake wrapped runner, the trivial program works and every escape fails, or everything works when leaky
class FakeRuns:

    def __init__(self, leaky=False):
        self.leaky = leaky
        self.codes = []

    async def __call__(self, code, timeout=20.0):
        self.codes.append(code)
        if code == "print('ok')":
            return 0, "ok\n"
        if self.leaky:
            return 0, ""
        return 1, ""


#the value after a flag in an argv, every occurrence
def valuesAfter(argv, flag, count=1):
    out = []
    for i in range(len(argv)):
        if argv[i] == flag:
            out.append(tuple(argv[i + 1:i + 1 + count]))
    return out


class TestToolSandbox(unittest.TestCase):

    def setUp(self):
        self.folder = tempFolder(self)
        self.sandbox = Sandbox(self.folder / "data", self.folder / "data" / "learn-anything.db")

    def probeWith(self, runs, mode):
        self.sandbox.mode = mode
        with mock.patch.object(ToolProbe, "runWrapped", runs):
            asyncio.run(self.sandbox.toolSelfTest())

    def testTestModeNeverWraps(self):
        self.assertTrue(asyncio.run(self.sandbox.ready()))
        self.assertIs(self.sandbox.toolOk, False)
        self.assertEqual(self.sandbox.toolStatus()["mode"], "none")
        self.assertIsNone(self.sandbox.wrapCommand(["octave", "x.m"], str(self.folder), [], {}))

    def testNoWrapBeforeOrAfterAFailedSelfTest(self):
        self.sandbox.mode = "bwrap"
        self.assertIsNone(self.sandbox.wrapCommand(["octave"], str(self.folder), [], {}))
        runs = FakeRuns(leaky=True)
        self.probeWith(runs, "bwrap")
        self.assertIs(self.sandbox.toolOk, False)
        detail = "the tool sandbox could write into the app's data folder"
        self.assertEqual(self.sandbox.toolStatus(), {"mode": "none", "detail": detail})
        self.assertIsNone(self.sandbox.wrapCommand(["octave"], str(self.folder), [], {}))
        #the self test tried the trivial program, a write, a read of the database and a socket
        self.assertEqual(len(runs.codes), 4)
        self.assertIn("socket", runs.codes[3])

    def testBubblewrapCommand(self):
        self.probeWith(FakeRuns(), "bwrap")
        self.assertTrue(self.sandbox.toolOk)
        self.assertEqual(self.sandbox.toolStatus()["mode"], "sandbox")
        work = self.folder / "work"
        work.mkdir()
        roots = ["/opt/octave", "/", str(self.folder), "/usr/share/octave"]
        env = {"PATH": "/usr/bin:/bin", "HOME": str(work / "home")}
        argv = self.sandbox.wrapCommand(["octave-cli", "--no-gui", "run.m"], str(work), roots, env)
        for flag in ("--unshare-all", "--die-with-parent", "--clearenv", "--new-session"):
            self.assertIn(flag, argv)
        #the environment is cleared and then set from the entries of the tool only
        self.assertLess(argv.index("--clearenv"), argv.index("--setenv"))
        self.assertEqual(valuesAfter(argv, "--setenv", 2), [("PATH", "/usr/bin:/bin"), ("HOME", str(work / "home"))])
        self.assertIn(("/usr", "/usr"), valuesAfter(argv, "--ro-bind", 2))
        tries = valuesAfter(argv, "--ro-bind-try", 2)
        self.assertIn(("/opt/octave", "/opt/octave"), tries)
        #never the whole disk, and never a folder that holds the app data
        writable = valuesAfter(argv, "--bind", 2)
        self.assertEqual(writable, [(str(work.resolve()), str(work.resolve()))])
        for source, dest in tries + valuesAfter(argv, "--ro-bind", 2):
            self.assertNotEqual(source, "/")
            self.assertNotEqual(source, str(self.folder.resolve()))
        self.assertEqual(valuesAfter(argv, "--chdir"), [(str(work.resolve()),)])
        self.assertEqual(argv[-3:], ["octave-cli", "--no-gui", "run.m"])
        self.assertIsNone(self.sandbox.wrapCommand([], str(work), roots, env))

    def testMacosCommandAllowsChildProcessesButNotTheNetwork(self):
        self.probeWith(FakeRuns(), "macos")
        work = str(self.folder / "w")
        argv = self.sandbox.wrapCommand(["/opt/homebrew/bin/octave-cli", "run.m"], work, ["/opt/homebrew"], {})
        self.assertEqual(argv[0], "/usr/bin/sandbox-exec")
        self.assertEqual(argv[-2:], ["/opt/homebrew/bin/octave-cli", "run.m"])
        profile = argv[2]
        for must in ("(deny default)", "(allow process-fork)", "(deny network*)", '(literal "/")',
                     '(allow process-exec (subpath "/opt/homebrew"))'):
            self.assertIn(must, profile)
        self.assertIn(f'(allow file-write* (subpath "{self.folder.resolve() / "w"}") (literal "/dev/null"))', profile)
        self.assertNotIn('(subpath "/")', profile)
        self.assertNotIn("/Users", profile)

    def testProfileWithoutRootsExecutesNothing(self):
        profile = macosToolProfile("/tmp/w", [])
        self.assertIn("(allow process-exec )", profile)

    def testSafeRootsDropTheDiskAndTheDataFolder(self):
        data = self.folder / "data"
        roots = ["/", str(self.folder), str(data / "inside"), "/opt/x", "/opt/x", "", None]
        self.assertEqual(safeRoots(roots, data), [str((data / "inside").resolve()), "/opt/x"])

    def testNoSandboxReportsTheReason(self):
        self.sandbox.mode = None
        self.sandbox.reason = "no OS sandbox: install bubblewrap (bwrap) to run Python exercises"
        asyncio.run(self.sandbox.selfTest())
        self.assertEqual(self.sandbox.toolStatus()["mode"], "none")
        self.assertIn("bubblewrap", self.sandbox.toolStatus()["detail"])


if __name__ == "__main__":
    unittest.main()
