#install jobs, one at a time in the background, with progress, a log, cancel and safe repeats
import asyncio
import subprocess
import threading
import time
import uuid

from .catalogue import catalogue as buildCatalogue
from .recipes import planFor
from .runner import Cancelled
from .runner import StepError
from .steps import StepRunner

logLines = 200
finishedStates = ("done", "failed", "cancelled")
#item states that count as a good end
goodItems = ("installed", "skipped", "needsAdmin", "manual")


#install jobs for one machine, the catalogue, the runner and the status checks are given
class InstallJobs:

    def __init__(self, env, runner, ollama, status, components=None, sleep=time.sleep):
        self.env = env
        self.status = status
        if components is None:
            components = buildCatalogue()
        self.components = components
        self.steps = StepRunner(env, runner, ollama, sleep)
        self.lock = threading.RLock()
        #one install runs at a time, package managers lock their own databases
        self.running = threading.Lock()
        self.jobs = {}
        self.cancels = {}
        self.threads = {}
        #the component ids that a queued or running job will install
        self.active = {}
        #true lets a plan that needs administrator rights run when sudo works without a password prompt
        self.allowAdmin = False

    #the ids a request needs in install order, what a component needs comes first
    def expand(self, ids):
        out = []
        for id in ids:
            if id not in self.components:
                raise KeyError(id)
            for need in self.components[id]["needs"]:
                if need not in out:
                    out.append(need)
            if id not in out:
                out.append(id)
        return out

    #start a job for some ids, a repeated click gets the job that already does it
    def start(self, ids):
        order = self.expand(ids)
        with self.lock:
            fresh = []
            running = None
            for id in order:
                if id in self.active:
                    running = self.active[id]
                else:
                    fresh.append(id)
            if not fresh and running is not None:
                return self.view(self.jobs[running])
            jobId = uuid.uuid4().hex[:12]
            items = []
            for id in fresh:
                item = self.components[id]
                items.append({"id": id, "name": item["name"], "state": "pending", "percent": 0.0, "message": "",
                              "command": "", "admin": False, "sizeMb": item["sizeMb"]})
                self.active[id] = jobId
            job = {"id": jobId, "ids": list(ids), "state": "queued", "percent": 0.0, "items": items, "log": [],
                   "error": "", "startedAt": int(time.time()), "finishedAt": None, "attention": []}
            self.jobs[jobId] = job
            self.cancels[jobId] = threading.Event()
            worker = threading.Thread(target=self.work, args=(jobId,), name="la-install", daemon=True)
            self.threads[jobId] = worker
        worker.start()
        return self.view(job)

    #a copy of a job that is safe to send
    def view(self, job):
        with self.lock:
            out = dict(job)
            items = []
            for item in job["items"]:
                items.append(dict(item))
            out["items"] = items
            out["log"] = list(job["log"])
            out["attention"] = list(job["attention"])
            return out

    #one job or None
    def get(self, jobId):
        job = self.jobs.get(jobId)
        if job is None:
            return None
        return self.view(job)

    #the id of the job that is installing a component, None when none is
    def jobFor(self, componentId):
        with self.lock:
            return self.active.get(componentId)

    #ask a job to stop, a pull or a download continues later where it stopped
    def cancel(self, jobId):
        job = self.jobs.get(jobId)
        if job is None:
            return None
        event = self.cancels[jobId]
        event.set()
        return self.view(job)

    #wait for a job to end, used by the command line and the tests
    def wait(self, jobId, timeout=None):
        worker = self.threads.get(jobId)
        if worker is not None:
            worker.join(timeout)
        return self.get(jobId)

    #change an item and the totals under the lock
    def update(self, job, item, state=None, percent=None, message=None, line=None):
        with self.lock:
            if state is not None:
                item["state"] = state
            if percent is not None:
                item["percent"] = percent
            if message is not None:
                item["message"] = message
            if line:
                job["log"].append(line[:300])
                del job["log"][:-logLines]
            self.total(job)

    #the job percent weighs every item by its size
    def total(self, job):
        weight = 0.0
        done = 0.0
        for item in job["items"]:
            size = max(item["sizeMb"], 1)
            weight += size
            if item["state"] in goodItems:
                done += size
            else:
                done += size * item["percent"] / 100.0
        job["percent"] = round(done * 100.0 / weight, 1) if weight else 100.0

    #the background thread of one job
    def work(self, jobId):
        job = self.jobs[jobId]
        cancel = self.cancels[jobId]
        with self.running:
            with self.lock:
                job["state"] = "running"
            try:
                self.runItems(job, cancel)
            finally:
                self.finish(job, cancel)

    #close a job, the state follows what its items ended as
    def finish(self, job, cancel):
        with self.lock:
            state = "done"
            error = ""
            for item in job["items"]:
                if item["state"] in ("pending", "running"):
                    item["state"] = "cancelled"
                if item["state"] in ("failed", "blocked") and not error:
                    error = item["message"]
                    state = "failed"
                if item["state"] == "needsAdmin" or item["state"] == "manual":
                    job["attention"].append(item["id"])
                self.active.pop(item["id"], None)
            if cancel.is_set():
                state = "cancelled"
                error = ""
            job["state"] = state
            job["error"] = error
            job["finishedAt"] = int(time.time())
            self.total(job)

    #install the items in order, a failed need blocks what depends on it
    def runItems(self, job, cancel):
        bad = []
        for item in job["items"]:
            if cancel.is_set():
                return
            component = self.components[item["id"]]
            blocked = None
            for need in component["needs"]:
                if need in bad:
                    blocked = need
            if blocked is not None:
                self.update(job, item, state="blocked", message=f"{self.components[blocked]['name']} comes first.")
                bad.append(item["id"])
                continue
            self.runItem(job, item, component, cancel)
            if item["state"] not in goodItems or item["state"] in ("needsAdmin", "manual"):
                bad.append(item["id"])

    #install one component, already installed ones are skipped so a repeat does nothing
    def runItem(self, job, item, component, cancel):
        self.update(job, item, state="running", message="Checking")
        try:
            names = None
            if component["kind"] == "model":
                names = self.status.modelNames()
            before = self.run(self.status.one(component, names))
            if before["installed"]:
                self.update(job, item, state="skipped", percent=100.0, message="Already installed")
                return
            plan = planFor(component, self.env)
            if not plan["available"]:
                self.update(job, item, state="manual", message=plan["note"])
                return
            if plan["admin"] and not self.adminReady():
                item["command"] = plan["command"]
                item["admin"] = True
                self.update(job, item, state="needsAdmin", message=plan["note"])
                return
            self.runSteps(job, item, component, plan, cancel)
        except Cancelled:
            self.update(job, item, state="cancelled", message="Stopped. Press Install to continue.")
        except StepError as e:
            self.update(job, item, state="failed", message=str(e), line=str(e))
        except Exception as e:
            #a bug or an odd system must end the item, never leave the job running for ever
            text = f"Unexpected error: {e}"
            self.update(job, item, state="failed", message=text, line=text)

    #true when administrator rights were allowed and sudo needs no password right now
    def adminReady(self):
        if not self.allowAdmin:
            return False
        if self.env.isRoot:
            return True
        try:
            return subprocess.run(["sudo", "-n", "true"], capture_output=True, check=False, timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    #run the steps of a plan and check the result
    def runSteps(self, job, item, component, plan, cancel):
        count = len(plan["steps"])
        for index in range(count):
            step = plan["steps"][index]

            def report(percent, line):
                shown = None
                if percent is not None:
                    shown = round((index * 100.0 + percent) / count, 1)
                self.update(job, item, percent=shown, message=line or None, line=line)

            self.update(job, item, message=f"Installing ({index + 1} of {count})")
            self.steps.run(step, component, cancel, report)
        after = self.run(self.status.one(component))
        if not after["installed"]:
            message = "The install finished but the program is not found yet. Press Check again, or restart the app."
            self.update(job, item, state="failed", message=message, line=message)
            return
        self.update(job, item, state="installed", percent=100.0, message="Installed")

    #run a status coroutine from this thread
    def run(self, coroutine):
        return asyncio.run(coroutine)
