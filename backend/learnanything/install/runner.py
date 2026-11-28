#runs programs and downloads for the installer, one small class so tests can swap it for a fake
import os
import signal
import subprocess
import threading
import urllib.request


#the learner pressed cancel
class Cancelled(Exception):
    pass


#a step failed, the message is shown to the learner
class StepError(RuntimeError):
    pass


blockSize = 1 << 16


class Runner:

    #run a program with an argument list, never a shell, every output line goes to onLine
    def run(self, argv, onLine, cancel, env=None):
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, env=env, text=True, errors="replace",
                                    start_new_session=os.name == "posix")
        except OSError as e:
            raise StepError(f"Could not start {argv[0]}: {e.strerror or e}") from e
        #a program that prints nothing for a long time must still stop on cancel, a watcher stops it
        ended = threading.Event()

        def watch():
            while not ended.is_set():
                if cancel.wait(0.2):
                    self.stop(proc)
                    return

        watcher = threading.Thread(target=watch, name="la-install-cancel", daemon=True)
        watcher.start()
        try:
            for line in proc.stdout:
                onLine(line.rstrip())
                if cancel.is_set():
                    break
            code = proc.wait()
        finally:
            ended.set()
            watcher.join()
        if cancel.is_set():
            self.stop(proc)
            raise Cancelled()
        return code

    #stop a program and its children
    def stop(self, proc):
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGTERM)
            else:
                proc.terminate()
            proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()

    #start a program that keeps running after the installer, its output goes to a file
    def startDetached(self, argv, logPath, env=None):
        log = open(logPath, "ab")
        kwargs = {}
        if os.name == "posix":
            kwargs["start_new_session"] = True
        try:
            return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=env, **kwargs)
        except OSError as e:
            raise StepError(f"Could not start {argv[0]}: {e.strerror or e}") from e
        finally:
            log.close()

    #download an https file into dest, a partial file is continued, onProgress gets bytes done and the total
    def fetch(self, url, dest, onProgress, cancel):
        if not url.startswith("https://"):
            raise StepError("Only https downloads are allowed.")
        have = 0
        if dest.exists():
            have = dest.stat().st_size
        request = urllib.request.Request(url)
        if have:
            request.add_header("Range", f"bytes={have}-")
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except OSError as e:
            raise StepError(f"Download failed: {e}") from e
        mode = "ab"
        if response.status != 206:
            have = 0
            mode = "wb"
        total = have + int(response.headers.get("Content-Length", 0))
        with dest.open(mode) as out:
            block = response.read(blockSize)
            while block:
                if cancel.is_set():
                    raise Cancelled()
                out.write(block)
                have += len(block)
                onProgress(have, total)
                block = response.read(blockSize)
        response.close()

    #the text of a small https file
    def fetchText(self, url):
        if not url.startswith("https://"):
            raise StepError("Only https downloads are allowed.")
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read(2000000).decode("utf-8", "replace")
        except OSError as e:
            raise StepError(f"Download failed: {e}") from e
