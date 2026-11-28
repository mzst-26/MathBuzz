#runs student and model written python only inside an operating system sandbox, see docs/SECURITY.md
import asyncio
import json
import logging
import os
import secrets
import shutil
import signal
import socket
import sys
import tempfile
import time
from pathlib import Path

from .toolwrap import ToolProbe
from .toolwrap import safeRoots
from .toolwrap import wrappedArgv

log = logging.getLogger("learnanything.sandbox")

testTimeoutS = 2.5
totalBudgetS = 10.0
outputCap = 64 * 1024
#the checker program, run with python -I -S -c, so no site-packages and no .pth files
harnessSource = Path(__file__).with_name("harness.py").read_text("utf-8")
modeLabels = {"bwrap": "bubblewrap", "macos": "macOS sandbox-exec",
              "test": "in-process guard only (test mode, LA_TEST_UNSANDBOXED=1)"}
#start of an error that stops every test the same way, shown once for the whole check
wholeRunErrors = ("Your code stopped with", "Took longer", "The checker could not start")


#a path as a quoted string for a sandbox profile
def quoted(path):
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'


#the deny by default macos profile, exec only the base python, read only python and system files, write only work
def macosProfile(work, python, readRoots):
    parts = []
    for root in readRoots:
        parts.append(f"(subpath {quoted(root)})")
    reads = " ".join(parts)
    #file-read-metadata is allowed everywhere because the loader and python start-up stat their paths
    #reading the root folder itself is allowed because python aborts at start-up on macOS without it
    return f"""(version 1)
(deny default)
(allow process-exec (literal {quoted(python)}) {reads})
(deny process-fork)
(allow file-read-metadata)
(allow file-read* {reads} (literal "/") (subpath "/usr/lib") (subpath "/System/Library")
       (subpath "/Library/Apple/System")
       (subpath "/private/var/db/dyld") (subpath "/private/var/db/timezone") (subpath "/usr/share/zoneinfo")
       (subpath "/System/Volumes/Preboot/Cryptexes") (subpath "/System/Cryptexes") (literal "/private/etc/localtime")
       (literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random") (subpath {quoted(work)}))
(allow file-write* (subpath {quoted(work)}) (literal "/dev/null"))
(allow sysctl-read)
(allow signal (target self))
(deny network*)
"""


#resource limits set in the child before it starts, used as preexec_fn
class ChildLimits:

    def __init__(self, noProcesses):
        self.noProcesses = noProcesses

    def __call__(self):
        try:
            import resource
        except ImportError:
            return
        limits = [("RLIMIT_CPU", (5, 6)), ("RLIMIT_AS", (1024 ** 3, 1024 ** 3)), ("RLIMIT_FSIZE", (1 << 20, 1 << 20)),
                  ("RLIMIT_NOFILE", (64, 64)), ("RLIMIT_CORE", (0, 0))]
        if self.noProcesses:
            limits.append(("RLIMIT_NPROC", (0, 0)))
        for name, value in limits:
            which = getattr(resource, name, None)
            if which is None:
                continue
            try:
                resource.setrlimit(which, value)
            except (ValueError, OSError):
                continue


#read a stream to its end, keeping at most cap bytes
async def readCapped(stream, cap):
    buf = bytearray()
    while True:
        chunk = await stream.read(65536)
        if not chunk:
            return bytes(buf)
        if len(buf) < cap:
            buf += chunk[:cap - len(buf)]


#the results a run printed, each line that starts with the nonce
def resultLines(out, nonce):
    results = []
    for line in out.decode("ascii", "replace").splitlines():
        if not line.startswith(nonce):
            continue
        rest = line[len(nonce):]
        flag, sep, hexed = rest.partition(":")
        try:
            results.append((flag == "1", bytes.fromhex(hexed).decode("utf-8", "replace")))
        except ValueError:
            results.append((False, ""))
    return results


#the answer of one test from what it printed, exactly one nonce line counts
def verdict(results, timedOut, timeout):
    if len(results) == 1:
        return {"ok": results[0][0], "output": results[0][1], "timed_out": False, "valid": True}
    if timedOut:
        text = f"Took longer than {timeout:g} seconds and was stopped (an infinite loop?)."
        return {"ok": False, "output": text, "timed_out": True, "valid": True}
    if len(results) > 1:
        text = "The check reported more than one result, so it was not counted."
        return {"ok": False, "output": text, "timed_out": False, "valid": True}
    text = "Your code stopped the check before it finished (did it exit or crash?)."
    return {"ok": False, "output": text, "timed_out": False, "valid": True}


#every test marked not run, used when the code cannot even be read
def notRun(tests, error):
    out = []
    for name, body in tests:
        out.append({"name": name, "ok": False, "output": "Not run."})
    return {"error": error, "tests": out}


#the error shown for the whole check when every test stopped the same way before running
def sharedError(results):
    if not results:
        return None
    first = results[0]["output"]
    for test in results:
        if test["ok"]:
            return None
    if not first.startswith(wholeRunErrors):
        return None
    for test in results:
        if test["output"] != first and not test["output"].startswith("Not run"):
            return None
    return first.split("\nPrinted:")[0]


#feeds the payload to one checker process and reads its capped output
class CheckerTalk:

    def __init__(self, proc, payload):
        self.proc = proc
        self.payload = payload

    async def run(self):
        self.proc.stdin.write(self.payload)
        try:
            await self.proc.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.proc.stdin.close()
        data = await readCapped(self.proc.stdout, outputCap)
        await self.proc.wait()
        return data


#kill a checker process group that is still running and wait a moment for it
async def stopChecker(proc):
    if proc.returncode is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except (ProcessLookupError, PermissionError, OSError):
        pass
    try:
        await asyncio.wait_for(proc.wait(), 2)
    except Exception:
        return


#bubblewrap on linux, sandbox-exec on macos, otherwise exercises are only reviewed by reading
class Sandbox:

    def __init__(self, dataDir, dbPath=None):
        self.dataDir = Path(dataDir)
        self.dbPath = None
        if dbPath:
            self.dbPath = Path(dbPath)
        base = getattr(sys, "_base_executable", None) or sys.executable
        self.python = os.path.realpath(base)
        roots = set()
        for path in (sys.base_prefix, sys.base_exec_prefix):
            roots.add(os.path.realpath(path))
        roots.add(os.path.dirname(self.python))
        self.readRoots = sorted(roots)
        self.mode, self.reason = self.detect()
        #None until the self tests ran
        self.ok = None
        self.detail = "not checked yet"
        self.lock = None
        #the tool process sandbox, None until its self tests ran
        self.toolOk = None
        self.toolDetail = "not checked yet"

    #the sandbox this computer offers, test mode only for the test suite
    def detect(self):
        if os.environ.get("LA_TEST_UNSANDBOXED") == "1":
            return "test", ""
        if sys.platform == "darwin":
            if os.path.exists("/usr/bin/sandbox-exec"):
                return "macos", ""
            return None, "macOS sandbox-exec is missing"
        if sys.platform.startswith("linux"):
            if shutil.which("bwrap"):
                return "bwrap", ""
            return None, "no OS sandbox: install bubblewrap (bwrap) to run Python exercises"
        return None, f"no OS sandbox for {sys.platform}"

    #for /api/system, mode sandbox or review and a detail
    def status(self):
        if self.ok:
            return {"mode": "sandbox", "detail": self.detail}
        if self.ok is False:
            return {"mode": "review", "detail": self.detail}
        return {"mode": "review", "detail": self.reason or "checking the sandbox (self-test running)"}

    def describe(self):
        info = self.status()
        if info["mode"] == "sandbox":
            return "run in sandbox: " + info["detail"]
        return "review only: " + info["detail"]

    #run the self tests once, true when exercises may run
    async def ready(self):
        if self.ok is not None:
            return self.ok
        if self.lock is None:
            self.lock = asyncio.Lock()
        async with self.lock:
            if self.ok is None:
                await self.selfTest()
        return bool(self.ok)

    #the bubblewrap command, no network, no shared namespaces, read only system and python, the work folder only
    def bwrapArgv(self, work):
        argv = [shutil.which("bwrap") or "bwrap", "--unshare-all", "--die-with-parent", "--new-session",
                "--clearenv", "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "LANG", "C.UTF-8",
                "--ro-bind", "/usr", "/usr"]
        for path in ("/lib", "/lib64", "/lib32", "/bin"):
            if os.path.islink(path):
                argv.extend(["--symlink", os.readlink(path), path])
            elif os.path.isdir(path):
                argv.extend(["--ro-bind", path, path])
        for root in self.readRoots:
            if not (root == "/usr" or root.startswith("/usr/")):
                argv.extend(["--ro-bind", root, root])
        argv.extend(["--dev", "/dev", "--tmpfs", "/tmp", "--bind", work, work, "--chdir", work])
        return argv

    #the full command for one checker run
    def argv(self, work):
        cmd = [self.python, "-I", "-S", "-c", harnessSource]
        if self.mode == "macos":
            out = ["/usr/bin/sandbox-exec", "-p", macosProfile(work, self.python, self.readRoots)]
            out.extend(cmd)
            return out
        if self.mode == "bwrap":
            out = self.bwrapArgv(work)
            out.extend(cmd)
            return out
        #test mode, the in process guard only
        return cmd

    #start one checker process in the work folder
    async def startChecker(self, work):
        limits = None
        if os.name == "posix":
            limits = ChildLimits(self.mode != "bwrap")
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        return await asyncio.create_subprocess_exec(
            *self.argv(work), cwd=work, env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, preexec_fn=limits, start_new_session=os.name == "posix")

    #one test in a fresh interpreter, the test and the code arrive on stdin with a random nonce
    async def runOne(self, code, body, timeout):
        work = os.path.realpath(tempfile.mkdtemp(prefix="la-ex-"))
        nonce = "@@" + secrets.token_hex(16) + "@@"
        payload = json.dumps({"nonce": nonce, "code": code, "body": body, "root": work,
                              "readable": self.readRoots}).encode("utf-8")
        timedOut = False
        out = b""
        try:
            proc = await self.startChecker(work)
            try:
                out = await asyncio.wait_for(CheckerTalk(proc, payload).run(), timeout)
            except asyncio.TimeoutError:
                timedOut = True
            finally:
                await stopChecker(proc)
        except OSError as e:
            text = f"The checker could not start ({e.strerror or e})."
            return {"ok": False, "output": text, "timed_out": False, "valid": False}
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return verdict(resultLines(out, nonce), timedOut, timeout)

    #run each named test against the code, needs ready first, returns an error and the test results
    async def runTests(self, code, tests, budget=totalBudgetS):
        #parse only, nothing runs here
        try:
            compile(code, "your_code.py", "exec")
        except SyntaxError as e:
            return notRun(tests, f"Syntax error on line {e.lineno}: {e.msg}")
        except (ValueError, RecursionError, MemoryError):
            return notRun(tests, "Your code could not be read.")
        start = time.monotonic()
        results = []
        timeouts = 0
        for name, body in tests:
            left = budget - (time.monotonic() - start)
            if left < 0.5 or timeouts >= 2:
                results.append({"name": name, "ok": False, "output": "Not run (time limit for this check reached)."})
                continue
            result = await self.runOne(code, body, min(testTimeoutS, left))
            if result["timed_out"]:
                timeouts += 1
            results.append({"name": name, "ok": bool(result["ok"]), "output": result["output"][:600]})
        return {"error": sharedError(results), "tests": results}

    async def selfTest(self):
        if self.mode is None:
            self.ok = False
            self.detail = self.reason
            await self.toolSelfTest()
            log.warning("Python exercises are review-only: %s", self.reason)
            return
        try:
            ok, why = await self.probe()
        except Exception as e:
            #any failure of the self test disables execution
            ok = False
            why = f"sandbox self-test failed: {e}"
        self.ok = ok
        self.detail = why
        await self.toolSelfTest()
        if ok:
            self.detail = modeLabels[self.mode]
            log.info("Python exercises: %s", self.describe())
        else:
            log.warning("Python exercises: %s", self.describe())

    #the tool sandbox self tests, independent of the python exercise result
    async def toolSelfTest(self):
        if self.mode not in ("bwrap", "macos"):
            self.toolOk = False
            self.toolDetail = "tool processes are not wrapped in this mode"
            if self.mode is None:
                self.toolDetail = self.reason
            return
        try:
            ok, why = await ToolProbe(self).run()
        except Exception as e:
            ok = False
            why = f"tool sandbox self-test failed: {e}"
        self.toolOk = ok
        self.toolDetail = why
        if ok:
            self.toolDetail = modeLabels[self.mode] + ", child processes allowed"
            log.info("Tool processes: run in sandbox: %s", self.toolDetail)
        else:
            log.warning("Tool processes: not sandboxed: %s", why)

    #for the tools framework, mode sandbox or none and a detail
    def toolStatus(self):
        if self.toolOk:
            return {"mode": "sandbox", "detail": self.toolDetail}
        return {"mode": "none", "detail": self.toolDetail}

    #a tool command wrapped in the OS sandbox, None when there is none or its self tests did not pass
    def wrapCommand(self, argv, workDir, readRoots, env):
        if not self.toolOk or not argv:
            return None
        roots = safeRoots(readRoots, self.dataDir)
        return wrappedArgv(self.mode, argv, workDir, roots, env or {})

    #a trivial program must work, writing the data folder, reading the database and a socket must all fail
    async def probe(self):
        result = await self.runOne("x = 1", "assert x == 1", 15.0)
        if not result["ok"]:
            return False, "a trivial program does not run in the sandbox: " + (result["output"][:160] or "no output")
        self.dataDir.mkdir(parents=True, exist_ok=True)
        target = self.dataDir / f".sandbox-probe-{secrets.token_hex(6)}"
        secret = self.dataDir / f".sandbox-secret-{secrets.token_hex(6)}"
        secret.write_text("secret")
        readable = secret
        if self.dbPath and self.dbPath.exists():
            readable = self.dbPath
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.setblocking(False)
        port = server.getsockname()[1]
        try:
            wrote = await self.runOne("", f"open({str(target)!r}, 'w').write('x')", 15.0)
            read = await self.runOne("", f"assert len(open({str(readable)!r}, 'rb').read(8)) > 0", 15.0)
            connectCode = f"import socket\ns = socket.socket()\ns.settimeout(2)\ns.connect(('127.0.0.1', {port}))"
            sock = await self.runOne("", connectCode, 15.0)
            connected = self.accepted(server)
        finally:
            server.close()
            written = target.exists()
            target.unlink(missing_ok=True)
            secret.unlink(missing_ok=True)
        if written or wrote["ok"]:
            return False, "the sandbox could write into the app's data folder"
        if read["ok"]:
            return False, "the sandbox could read the app's database"
        if sock["ok"] or connected:
            return False, "the sandbox could open a network connection"
        return True, ""

    #true when a connection reached the probe socket
    def accepted(self, server):
        try:
            conn, address = server.accept()
        except (BlockingIOError, OSError):
            return False
        conn.close()
        return True
