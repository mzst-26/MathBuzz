#installs a voice in the background for the app, the same pinned and checksum checked installer as ./start --get-voice
import collections
import importlib
import os
import re
import signal
import subprocess
import sys
import threading
import time

#the engines the app can install, the order of the install card
installEngines = ("phonon", "kokoro", "kitten", "piper", "pocket")
percentPattern = re.compile(r"(\d{1,3}(?:\.\d+)?)%")
lineBreaks = re.compile(r"[\r\n]")
#lines of installer output kept for the progress view
tailLines = 40


#the installer command for one engine, run with the python of the app
def installerCommand(engine):
    return [sys.executable, "-m", "learnanything.voice_install", engine]


#the last percent figure in a piece of installer output, None when there is none
def lastPercent(text):
    found = percentPattern.findall(text)
    if not found:
        return None
    value = float(found[-1])
    if value > 100:
        return None
    return value


#one installer at a time, its state and the tail of its output
class InstallManager:

    def __init__(self, dataDir, command=installerCommand):
        self.dataDir = dataDir
        self.command = command
        self.lock = threading.Lock()
        self.proc = None
        self.lines = collections.deque(maxlen=tailLines)
        self.partial = ""
        self.state = self.idleState()

    def idleState(self):
        return {"state": "idle", "engine": None, "started_at": None, "finished_at": None, "exit_code": None,
                "percent": None}

    def running(self):
        return self.state["state"] == "running"

    #the progress for GET /api/voices/install
    def status(self):
        with self.lock:
            out = dict(self.state)
            out["running"] = self.running()
            log = list(self.lines)
            if self.partial.strip():
                log.append(self.partial.strip())
            out["log"] = log
            return out

    #start the installer for an engine, a false result and the reason when it cannot start
    def start(self, engine):
        if engine not in installEngines:
            return False, "Unknown voice engine."
        with self.lock:
            if self.running():
                return False, f"Another voice is being installed ({self.state['engine']}). Wait for it to finish."
            env = dict(os.environ)
            env["LA_DATA_DIR"] = str(self.dataDir)
            env["PYTHONUNBUFFERED"] = "1"
            try:
                proc = subprocess.Popen(self.command(engine), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, env=env, start_new_session=os.name == "posix")
            except OSError as e:
                return False, f"The installer could not start ({e.strerror or e})."
            self.proc = proc
            self.lines.clear()
            self.partial = ""
            self.state = self.idleState()
            self.state["state"] = "running"
            self.state["engine"] = engine
            self.state["started_at"] = int(time.time())
        reader = threading.Thread(target=self.follow, args=(proc,), name="la-voice-install", daemon=True)
        reader.start()
        return True, ""

    #keep whole lines, the last partial line and the latest percent of a download
    def addOutput(self, text):
        with self.lock:
            percent = lastPercent(text)
            if percent is not None:
                self.state["percent"] = percent
            pieces = lineBreaks.split(self.partial + text)
            self.partial = pieces[-1]
            for i in range(len(pieces) - 1):
                piece = pieces[i].strip()
                #a progress bar redraws itself with carriage returns, only real lines are kept
                if piece and lastPercent(piece) is None:
                    self.lines.append(piece[:300])

    #read the installer output until it ends, then record how it ended
    def follow(self, proc):
        block = proc.stdout.read1(4096)
        while block:
            self.addOutput(block.decode("utf-8", "replace"))
            block = proc.stdout.read1(4096)
        code = proc.wait()
        #packages installed by the installer can be found by this process now
        importlib.invalidate_caches()
        with self.lock:
            if self.partial.strip() and lastPercent(self.partial) is None:
                self.lines.append(self.partial.strip()[:300])
            self.partial = ""
            self.state["exit_code"] = code
            self.state["finished_at"] = int(time.time())
            if code == 0:
                self.state["state"] = "done"
                self.state["percent"] = 100.0
            else:
                self.state["state"] = "failed"
            self.proc = None

    #at shutdown an installer is interrupted, so it deletes its temporary files, then stopped
    def close(self):
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGINT)
            else:
                proc.terminate()
            proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            try:
                proc.kill()
            except OSError:
                return
