#the OS sandbox for tool processes (Octave, Manim, SymPy workers), the commands and their self test
import asyncio
import os
import secrets
import shutil
import signal
import socket
import tempfile

#system files a tool may read besides its read roots, missing ones are skipped
systemReads = ("/etc/alternatives", "/etc/fonts", "/etc/ld.so.cache", "/etc/localtime", "/etc/mime.types")
#seconds one self test command may take
probeTimeoutS = 20.0


#true when a path is the folder itself or inside it
def within(path, folder):
    path = os.path.realpath(path)
    folder = os.path.realpath(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


#the read roots that are safe to show a tool, never the whole disk and never a folder holding the app data
def safeRoots(readRoots, dataDir):
    out = []
    for root in readRoots:
        if not root:
            continue
        real = os.path.realpath(str(root))
        if real == os.sep or within(dataDir, real) or real in out:
            continue
        out.append(real)
    return out


#a path as a quoted string for a sandbox profile
def quoted(path):
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'


#bubblewrap for a tool, no network or other namespaces, a clean environment, read only system and roots
def bwrapToolArgv(bwrap, argv, workDir, roots, env):
    out = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv"]
    for key in env:
        out.extend(["--setenv", str(key), str(env[key])])
    out.extend(["--ro-bind", "/usr", "/usr"])
    for path in ("/lib", "/lib64", "/lib32", "/bin", "/sbin"):
        if os.path.islink(path):
            out.extend(["--symlink", os.readlink(path), path])
        elif os.path.isdir(path):
            out.extend(["--ro-bind", path, path])
    for path in systemReads:
        out.extend(["--ro-bind-try", path, path])
    for root in roots:
        if not (root == "/usr" or root.startswith("/usr/")):
            out.extend(["--ro-bind-try", root, root])
    out.extend(["--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--bind", workDir, workDir, "--chdir", workDir])
    out.extend(argv)
    return out


#the deny by default macos profile for a tool, child processes allowed but only programs under the read roots
def macosToolProfile(workDir, roots):
    parts = []
    for root in roots:
        parts.append(f"(subpath {quoted(root)})")
    reads = " ".join(parts)
    #file-read-metadata and the root folder itself are allowed for the same reasons as the python profile
    return f"""(version 1)
(deny default)
(allow process-exec {reads})
(allow process-fork)
(allow file-read-metadata)
(allow file-read* {reads} (literal "/") (subpath "/usr/lib") (subpath "/usr/share") (subpath "/System/Library")
       (subpath "/Library/Apple/System") (subpath "/Library/Fonts")
       (subpath "/private/var/db/dyld") (subpath "/private/var/db/timezone") (subpath "/usr/share/zoneinfo")
       (subpath "/System/Volumes/Preboot/Cryptexes") (subpath "/System/Cryptexes") (literal "/private/etc/localtime")
       (literal "/dev/null") (literal "/dev/urandom") (literal "/dev/random") (subpath {quoted(workDir)}))
(allow file-write* (subpath {quoted(workDir)}) (literal "/dev/null"))
(allow sysctl-read)
(allow ipc-posix-shm)
(allow signal (target same-sandbox))
(deny network*)
"""


#the wrapped command for a sandbox mode, None when the mode has no OS sandbox
def wrappedArgv(mode, argv, workDir, roots, env):
    workDir = os.path.realpath(str(workDir))
    if mode == "bwrap":
        return bwrapToolArgv(shutil.which("bwrap") or "bwrap", list(argv), workDir, roots, env)
    if mode == "macos":
        out = ["/usr/bin/sandbox-exec", "-p", macosToolProfile(workDir, roots)]
        out.extend(argv)
        return out
    return None


#runs the self tests of the tool sandbox, a trivial program must work and escapes must fail
class ToolProbe:

    def __init__(self, sandbox):
        self.sandbox = sandbox

    #one wrapped python program, its exit code and output, None when it could not start
    async def runWrapped(self, code, timeout=probeTimeoutS):
        sandbox = self.sandbox
        work = os.path.realpath(tempfile.mkdtemp(prefix="la-tool-probe-"))
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": work, "TMPDIR": work}
        argv = [sandbox.python, "-I", "-S", "-c", code]
        roots = safeRoots(sandbox.readRoots, sandbox.dataDir)
        wrapped = wrappedArgv(sandbox.mode, argv, work, roots, env)
        if wrapped is None:
            shutil.rmtree(work, ignore_errors=True)
            return None
        try:
            proc = await asyncio.create_subprocess_exec(*wrapped, cwd=work, env=env, stdin=asyncio.subprocess.DEVNULL,
                                                        stdout=asyncio.subprocess.PIPE,
                                                        stderr=asyncio.subprocess.DEVNULL, start_new_session=True)
        except OSError:
            shutil.rmtree(work, ignore_errors=True)
            return None
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout)
        except asyncio.TimeoutError:
            out = b""
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            await proc.wait()
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return proc.returncode, out.decode("utf-8", "replace")

    #true and an empty reason when tools can run safely, else false and why
    async def run(self):
        trivial = await self.runWrapped("print('ok')")
        if trivial is None or trivial[0] != 0 or trivial[1].strip() != "ok":
            return False, "a trivial program does not run in the tool sandbox"
        dataDir = self.sandbox.dataDir
        dataDir.mkdir(parents=True, exist_ok=True)
        target = dataDir / f".tool-probe-{secrets.token_hex(6)}"
        secret = dataDir / f".tool-secret-{secrets.token_hex(6)}"
        secret.write_text("secret")
        readable = secret
        if self.sandbox.dbPath and self.sandbox.dbPath.exists():
            readable = self.sandbox.dbPath
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.setblocking(False)
        port = server.getsockname()[1]
        try:
            wrote = await self.runWrapped(f"open({str(target)!r}, 'w').write('x')")
            read = await self.runWrapped(f"print(len(open({str(readable)!r}, 'rb').read(8)))")
            connectCode = f"import socket\ns = socket.socket()\ns.settimeout(2)\ns.connect(('127.0.0.1', {port}))"
            sock = await self.runWrapped(connectCode)
            connected = self.sandbox.accepted(server)
        finally:
            server.close()
            written = target.exists()
            target.unlink(missing_ok=True)
            secret.unlink(missing_ok=True)
        if written or (wrote is not None and wrote[0] == 0):
            return False, "the tool sandbox could write into the app's data folder"
        if read is not None and read[0] == 0:
            return False, "the tool sandbox could read the app's database"
        if connected or (sock is not None and sock[0] == 0):
            return False, "the tool sandbox could open a network connection"
        return True, ""
