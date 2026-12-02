#runs one tool process with a timeout, capped output, a clean environment and resource limits
import asyncio
import os
import signal
import time

#the PATH tools get, nothing from the user shell
safePath = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"


#the environment of a tool process, no proxies, tokens or user settings leak in
def cleanEnv(workDir, extra=None, path=None):
    home = os.path.join(workDir, "home")
    tmp = os.path.join(workDir, "tmp")
    os.makedirs(home, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    env = {
        "PATH": path or safePath,
        "HOME": home,
        "TMPDIR": tmp,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "MPLBACKEND": "Agg",
        "MPLCONFIGDIR": tmp,
        "NO_PROXY": "*",
    }
    if extra:
        for key in extra:
            env[key] = str(extra[key])
    return env


#resource limits set in the child before it starts, used as preexec_fn
class Limits:

    def __init__(self, cpuSeconds=None, memoryBytes=None, fileBytes=None):
        self.cpuSeconds = cpuSeconds
        self.memoryBytes = memoryBytes
        self.fileBytes = fileBytes

    #runs in the child process
    def __call__(self):
        try:
            import resource
        except ImportError:
            return
        pairs = [("RLIMIT_CORE", 0)]
        if self.cpuSeconds:
            pairs.append(("RLIMIT_CPU", int(self.cpuSeconds)))
        if self.memoryBytes:
            pairs.append(("RLIMIT_AS", int(self.memoryBytes)))
        if self.fileBytes:
            pairs.append(("RLIMIT_FSIZE", int(self.fileBytes)))
        for name, value in pairs:
            limit = getattr(resource, name, None)
            if limit is None:
                continue
            try:
                resource.setrlimit(limit, (value, value))
            except (ValueError, OSError):
                pass


#read a stream to the end but keep only the first bytes
async def readCapped(stream, cap):
    kept = bytearray()
    total = 0
    while True:
        chunk = await stream.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if len(kept) < cap:
            kept += chunk[:cap - len(kept)]
    text = kept.decode("utf-8", "replace")
    if total > cap:
        text += "\n[output cut]"
    return text


#stop the whole process group of a child, children it left behind included
def killGroup(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
        return
    except (ProcessLookupError, PermissionError, OSError):
        pass
    if proc.returncode is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass


#run argv and return code, output, whether it timed out and how long it took
async def runProcess(argv, cwd, env, timeout, outputCap=1024 * 1024, limits=None):
    started = time.monotonic()
    result = {"code": None, "stdout": "", "stderr": "", "timedOut": False, "ms": 0, "error": ""}
    try:
        proc = await asyncio.create_subprocess_exec(*argv, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                    preexec_fn=limits, start_new_session=True)
    except OSError as error:
        result["error"] = f"could not start {os.path.basename(str(argv[0]))}: {error.strerror or error}"
        return result
    outTask = asyncio.ensure_future(readCapped(proc.stdout, outputCap))
    errTask = asyncio.ensure_future(readCapped(proc.stderr, outputCap))
    try:
        await asyncio.wait_for(proc.wait(), timeout)
    except asyncio.TimeoutError:
        result["timedOut"] = True
        killGroup(proc)
        await proc.wait()
    except asyncio.CancelledError:
        killGroup(proc)
        raise
    #a grandchild may hold the pipes open, so the group is stopped before reading the rest
    killGroup(proc)
    try:
        result["stdout"] = await asyncio.wait_for(outTask, 5)
        result["stderr"] = await asyncio.wait_for(errTask, 5)
    except asyncio.TimeoutError:
        outTask.cancel()
        errTask.cancel()
    result["code"] = proc.returncode
    result["ms"] = int((time.monotonic() - started) * 1000)
    return result


#the last useful line of an error output, shown to the student
def lastErrorLine(text, limit=300):
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if line and line != "[output cut]":
            lines.append(line)
    if not lines:
        return ""
    for line in reversed(lines):
        lower = line.lower()
        if "error" in lower or lower.startswith("!"):
            return line[:limit]
    return lines[-1][:limit]
