#the one object the rest of the app uses for tools, the registry, the router, the runner and the artefacts
import asyncio
import logging
from pathlib import Path

from .artifacts import ArtifactStore
from .detect import Detector
from .registry import ToolRegistry
from .router import ToolRouter
from .runner import ToolRunner

log = logging.getLogger("learnanything.tools")


#everything about tools for the tutor, creator, section generator, improver and the api
class ToolService:

    def __init__(self, dataDir, ai, holder, toolsDir=None, searchPath=None, activity=None, workRoot=None):
        self.registry = ToolRegistry(toolsDir, Detector(searchPath), mathsOnly=toolsDir is None)
        self.problems = self.registry.load()
        self.store = ArtifactStore(Path(dataDir) / "artifacts")
        self.runner = ToolRunner(self.registry, self.store, holder, activity=activity, workRoot=workRoot)
        self.router = ToolRouter(self.registry, ai)
        self.holder = holder
        self.detected = False
        self.detecting = None

    #detect installed tools once, at start or on first use
    async def start(self):
        await self.ensureDetected()

    #stop the job lanes
    async def stop(self):
        await self.runner.stop()

    #detect unless it was done, refresh forces a new check
    async def ensureDetected(self, refresh=False):
        if refresh:
            await self.registry.detect(refresh=True)
            self.detected = True
            return
        if self.detected:
            return
        if self.detecting is None:
            self.detecting = asyncio.ensure_future(self.registry.detect())
        try:
            await self.detecting
        except asyncio.CancelledError:
            raise
        except Exception:
            #a failed check is forgotten so the next use tries again instead of failing for ever
            self.detecting = None
            raise
        self.detected = True

    #one short line per installed tool for a system prompt, context may hold tools to limit it
    async def catalogueLine(self, context=None):
        await self.ensureDetected()
        return self.registry.catalogueLine(context)

    #the guide parts for one chosen action and templates
    def toolGuide(self, toolId, actionId, templateIds):
        return self.registry.toolGuide(toolId, actionId, templateIds)

    #what the tools panel shows
    async def info(self, refresh=False):
        await self.ensureDetected(refresh)
        sandbox = getattr(self.holder, "sandbox", None)
        status = {"mode": "review", "detail": "the OS sandbox is not running"}
        if sandbox is not None and callable(getattr(sandbox, "status", None)):
            status = sandbox.status()
        if sandbox is not None and callable(getattr(sandbox, "toolStatus", None)):
            status = sandbox.toolStatus()
        hook = sandbox is not None and callable(getattr(sandbox, "wrapCommand", None))
        return {"tools": self.registry.toolInfo(), "problems": self.problems,
                "sandbox": {"mode": status.get("mode"), "detail": status.get("detail"), "toolHook": hook}}

    #pick a tool for a request and plan its call, nothing runs, the ui or caller confirms first
    async def suggest(self, request, profile=None, context=None):
        await self.ensureDetected()
        pick = await self.router.pickTool(request, profile, context)
        if pick["tool"] is None:
            return {"pick": pick, "plan": None}
        plan = await self.router.planCall(pick["tool"], pick["action"], request, context)
        return {"pick": pick, "plan": plan}

    #run a call, fast tools are awaited, others are queued unless wait is true
    async def run(self, toolId, actionId, templateId, params, quality="preview", wait=None):
        await self.ensureDetected()
        return await self.runner.submit(toolId, actionId, templateId, params, quality=quality, wait=wait)

    #a copy of one job or None
    def job(self, jobId):
        return self.runner.job(jobId)

    #wait for a queued job
    async def waitJob(self, jobId, timeout=30.0):
        return await self.runner.waitJob(jobId, timeout)

    #the visual block a page stores for a finished job, None when the job has no artefact
    def visualBlock(self, job):
        if not job or job.get("status") != "done" or not job.get("artifact"):
            return None
        artifact = job["artifact"]
        manifest = self.store.manifest(artifact["hash"]) or {}
        names = []
        for item in artifact["files"]:
            names.append(item["name"])
        return {"kind": "artifact", "tool": job["tool"], "action": job["action"], "template": job["template"],
                "params": manifest.get("params", {}), "artifact": {"hash": artifact["hash"], "files": names}}

    #suggest, run and wait in one step, for a model that wants a visual now, None when no tool fits
    async def makeVisual(self, request, profile=None, context=None, timeout=25.0):
        suggestion = await self.suggest(request, profile, context)
        plan = suggestion["plan"]
        if plan is None or plan.get("error"):
            return None
        job = await self.run(plan["tool"], plan["action"], plan["template"], plan["params"], wait=False)
        if job.get("status") == "rejected":
            return None
        #a slow job only starts when the models rest, so waiting here would only stall the caller
        if job["status"] not in ("done", "failed") and job.get("cost") == "slow":
            return None
        if job["status"] not in ("done", "failed"):
            job = await self.waitJob(job["id"], timeout)
        return self.visualBlock(job)


#the tool service of a running app, made on first use and kept on the context
def toolService(ctx):
    service = getattr(ctx, "tools", None)
    if service is not None:
        return service
    service = ToolService(ctx.settings.dataDir, ctx.router, ctx)
    ctx.tools = service
    return service
