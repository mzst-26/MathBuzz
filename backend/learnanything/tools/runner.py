#checks and queues tool runs, fast ones run at once, medium ones beside, slow ones one at a time when the models rest
import asyncio
import logging
import time
from collections import OrderedDict

from ..core.coord import activity as appActivity
from ..core.ids import newId
from ..core.schema import errorText
from ..core.schema import validate
from .browser import BrowserExecution
from .cache import cacheKey
from .execute import Execution
from .execute import publicArtifact
from .execute import usableSandbox

log = logging.getLogger("learnanything.tools")
#seconds each cost class may run, see docs/research/TOOLS.md section 5.2
defaultTimeouts = {"fast": 2.0, "medium": 20.0, "slow": 600.0}
#the most jobs kept in memory
jobLimit = 300


#a refused call with the http status the api answers with
def rejected(status, message, toolId=None, actionId=None, templateId=None):
    return {"id": None, "status": "rejected", "httpStatus": status, "error": message, "tool": toolId,
            "action": actionId, "template": templateId}


#the install hint of a tool that is missing
def installHint(manifest):
    install = manifest["install"]
    name = manifest["name"]
    return f"{name} is not installed. Install it with: {install['mac']} (macOS) or {install['linux']} (Linux)."


#the cost class of one call
def costOf(manifest, action, quality):
    if quality == "final" and action.get("finalCost"):
        return action["finalCost"]
    if action.get("cost"):
        return action["cost"]
    return manifest["cost"]


#the template of a call, None with a refusal when it is missing or wrong
def chooseTemplate(action, templateId, toolId):
    if templateId is None or templateId == "":
        if len(action["templates"]) == 1:
            return action["templates"][0], None
        names = ", ".join(action["templates"])
        return None, rejected(422, f"Choose a template for {action['id']}: {names}", toolId, action["id"])
    if templateId not in action["templates"]:
        return None, rejected(404, f"Unknown template {templateId} for {toolId} {action['id']}", toolId, action["id"])
    return templateId, None


#runs tool calls and keeps their jobs
class ToolRunner:

    def __init__(self, registry, store, holder, activity=None, workRoot=None, mediumSlots=2):
        self.registry = registry
        self.store = store
        #the app context or any object with a sandbox attribute
        self.holder = holder
        self.activity = activity or appActivity
        self.workRoot = workRoot
        self.timeouts = dict(defaultTimeouts)
        self.outputCap = 1024 * 1024
        self.mediumCount = mediumSlots
        self.jobs = OrderedDict()
        self.events = {}
        self.tasks = set()
        self.lanes = None

    #the data folder of the app from the holder settings, empty when the holder has none
    def dataDir(self):
        settings = getattr(self.holder, "settings", None)
        if settings is None:
            return ""
        return str(getattr(settings, "dataDir", "") or "")

    #the queues and locks, made inside the running event loop
    def ensureLanes(self):
        if self.lanes is not None:
            return self.lanes
        lanes = {"slowQueue": asyncio.Queue(), "medium": asyncio.Semaphore(self.mediumCount),
                 "fast": asyncio.Semaphore(4), "heavy": asyncio.Lock()}
        lanes["slowWorker"] = asyncio.ensure_future(self.slowLoop(lanes["slowQueue"]))
        self.lanes = lanes
        return lanes

    #stop the workers, used when the app stops and by tests
    async def stop(self):
        pending = list(self.tasks)
        if self.lanes is not None:
            pending.append(self.lanes["slowWorker"])
        for task in pending:
            task.cancel()
        for task in pending:
            try:
                await task
            except asyncio.CancelledError:
                pass
        self.lanes = None

    #check a call, return the call dict and the clean params, or a refusal
    def prepare(self, toolId, actionId, templateId, params, quality):
        manifest = self.registry.tool(toolId)
        if manifest is None:
            return None, None, rejected(404, f"Unknown tool {toolId}", toolId)
        action = self.registry.action(toolId, actionId)
        if action is None:
            return None, None, rejected(404, f"Unknown action {actionId} for {toolId}", toolId, actionId)
        templateId, refusal = chooseTemplate(action, templateId, toolId)
        if refusal is not None:
            return None, None, refusal
        if not self.registry.installed(toolId):
            return None, None, rejected(409, installHint(manifest), toolId, actionId, templateId)
        card = self.registry.template(toolId, templateId)
        clean, errors = validate(card["schema"], params)
        if errors:
            return None, None, rejected(422, "Invalid params: " + errorText(errors), toolId, actionId, templateId)
        module = self.registry.runModule(toolId)
        if module is None:
            return None, None, rejected(500, f"The {manifest['name']} integration is broken", toolId, actionId)
        status = self.registry.status(toolId)
        folder = self.registry.folder(toolId)
        call = {"id": actionId, "tool": toolId, "toolName": manifest["name"], "template": templateId,
                "templateFile": str(folder / "templates" / card["file"]), "templatesDir": str(folder / "templates"),
                "toolDir": str(folder), "commands": dict(status["commands"]), "version": status["version"],
                "templateVersion": card["version"], "quality": quality, "sandbox": manifest["sandbox"],
                "heavy": manifest.get("heavy", False), "cost": costOf(manifest, action, quality),
                "runsIn": manifest.get("runsIn", "server"), "dataDir": self.dataDir()}
        checker = getattr(module, "check", None)
        if callable(checker):
            try:
                problems = checker(call, clean)
            except Exception:
                #a crash in the check of a run file refuses this call only, the api must not answer 500 with a trace
                log.exception("check of %s failed", toolId)
                return None, None, rejected(500, f"The {manifest['name']} integration is broken", toolId, actionId)
            if problems:
                return None, None, rejected(422, "; ".join(problems), toolId, actionId, templateId)
        call["key"] = cacheKey(toolId, actionId, templateId, clean, status["version"], card["version"], quality)
        return call, clean, None

    #a new job for a call
    def newJob(self, call):
        stamp = time.time()
        job = {"id": newId(), "tool": call["tool"], "action": call["id"], "template": call["template"],
               "quality": call["quality"], "cost": call["cost"], "status": "queued", "progress": 0.0,
               "message": "Waiting", "error": None, "cached": False, "artifact": None, "createdAt": stamp,
               "startedAt": None, "finishedAt": None}
        self.jobs[job["id"]] = job
        self.events[job["id"]] = asyncio.Event()
        while len(self.jobs) > jobLimit:
            oldId, old = self.jobs.popitem(last=False)
            self.events.pop(oldId, None)
        return job

    #check, then run or queue one call, wait None waits for fast tools only
    async def submit(self, toolId, actionId, templateId, params, quality="preview", wait=None):
        call, clean, refusal = self.prepare(toolId, actionId, templateId, params, quality)
        if refusal is not None:
            return refusal
        if call["sandbox"] == "required":
            sandbox, reason = await usableSandbox(self.holder)
            if sandbox is None:
                message = f"{call['toolName']} runs code, so it only runs inside the OS sandbox: {reason}."
                return rejected(409, message, toolId, actionId, call["template"])
        job = self.newJob(call)
        manifest = self.store.manifest(call["key"])
        if manifest is not None:
            job["cached"] = True
            self.finish(job, manifest, "")
            return dict(job)
        lanes = self.ensureLanes()
        if wait is None:
            wait = call["cost"] == "fast"
        if call["cost"] == "fast":
            async with lanes["fast"]:
                await self.execute(job, call, clean)
            return dict(job)
        if call["cost"] == "medium":
            task = asyncio.ensure_future(self.runMedium(job, call, clean))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
        else:
            lanes["slowQueue"].put_nowait((job, call, clean))
            job["message"] = "Queued, starts when the models are idle"
        if wait:
            return await self.waitJob(job["id"], self.timeouts[call["cost"]] + 30)
        return dict(job)

    #a medium job, heavy tools take turns
    async def runMedium(self, job, call, params):
        lanes = self.ensureLanes()
        async with lanes["medium"]:
            if call["heavy"]:
                async with lanes["heavy"]:
                    await self.execute(job, call, params)
                return
            await self.execute(job, call, params)

    #the slow lane, one job at a time and never while a model is generating
    async def slowLoop(self, queue):
        while True:
            job, call, params = await queue.get()
            try:
                while self.activity.isBusy():
                    await self.activity.waitChange(1.0)
                async with self.lanes["heavy"]:
                    await self.execute(job, call, params)
            except asyncio.CancelledError:
                raise
            except Exception:
                #one broken job must not stop the lane
                log.exception("slow tool job failed")
                self.finish(job, None, "The tool job failed unexpectedly.")
            finally:
                queue.task_done()

    #run one job and store how it ended
    async def execute(self, job, call, params):
        module = self.registry.runModule(call["tool"])
        job["status"] = "running"
        job["message"] = "Running"
        job["progress"] = 0.1
        job["startedAt"] = time.time()
        #a browser tool runs no process, its checked spec is the artefact the page draws
        if call["runsIn"] == "browser":
            execution = BrowserExecution(self, call, params, module)
        else:
            execution = Execution(self, call, params, module)
        try:
            manifest, problem = await execution.run()
        except asyncio.CancelledError:
            raise
        except Exception:
            #a crash in a run file hook, the sandbox or the store must fail this job only, never leave it running
            log.exception("tool job %s failed", call["tool"])
            manifest = None
            problem = "The tool job failed unexpectedly."
        self.finish(job, manifest, problem)

    #mark a job done or failed and wake its waiters
    def finish(self, job, manifest, problem):
        job["finishedAt"] = time.time()
        if job["startedAt"] is None:
            job["startedAt"] = job["finishedAt"]
        if manifest is None:
            job["status"] = "failed"
            job["error"] = problem or "The tool failed."
            job["message"] = "Failed"
        else:
            job["status"] = "done"
            job["progress"] = 1.0
            job["message"] = "Done"
            job["artifact"] = publicArtifact(manifest)
        event = self.events.get(job["id"])
        if event is not None:
            event.set()

    #a copy of one job or None
    def job(self, jobId):
        job = self.jobs.get(jobId)
        if job is None:
            return None
        return dict(job)

    #wait until a job ends or the timeout passes, then return it
    async def waitJob(self, jobId, timeout):
        event = self.events.get(jobId)
        if event is None:
            return self.job(jobId)
        try:
            await asyncio.wait_for(event.wait(), timeout)
        except asyncio.TimeoutError:
            pass
        return self.job(jobId)
