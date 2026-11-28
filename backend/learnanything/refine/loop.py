#the background improver, one task that works on one section at a time while the app is idle
import asyncio
import contextlib
import logging
import os
import time

from ..ai.refine_schema import passLabel
from ..ai.router import backgroundCall
from ..core.coord import activity
from ..db import now
from . import resources
from .bridge import cleanField
from .guard import Guard
from .judge import Judge
from .passes import Passes
from .settings import Yielded
from .settings import loadSettings
from .targets import Picker
from .writer import Writer

log = logging.getLogger("learnanything.refine")


class Improver(Picker, Guard, Passes, Judge, Writer):
    #seconds of no student activity before a pass starts, light work waits longer
    idleSeconds = 20.0
    lightIdleSeconds = 60.0
    pollSeconds = 2.0
    #after a rejected pass 30 minutes, doubling per further rejection of that pass kind
    backoffSeconds = 1800.0
    #the reviewer found nothing worth changing
    nothingSeconds = 6 * 3600.0
    #after an accepted pass the same pass kind waits this long on that section
    settleSeconds = 1800.0
    #after any accepted pass the section waits, so every section gets a turn first
    sectionGap = 600.0
    #the student went back to an earlier version, leave it alone for a week
    restoreSeconds = 7 * 86400.0
    #the longest back off, two days
    maxBackoffSeconds = 2 * 86400.0
    #how often a running model call checks whether foreground work wants the machine
    checkSeconds = 0.25

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.task = None
        self.planCache = (0.0, None)
        self.preloaded = set()
        #the status endpoint cached plan
        self.statusCache = (0.0, None)
        self.off = False
        #the test suite sets this high so other tests pages never change
        if os.environ.get("LA_REFINE_IDLE_S"):
            self.idleSeconds = float(os.environ["LA_REFINE_IDLE_S"])
            self.lightIdleSeconds = self.idleSeconds
        self.state = {"state": "starting", "message": "Starting…", "current": None, "at": now()}

    def start(self):
        self.off = not loadSettings(self.db)["enabled"]
        self.task = asyncio.create_task(self.run())

    async def stop(self):
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.task

    #the settings changed, the plan is made again
    def settingsChanged(self, settings):
        self.off = not settings["enabled"]
        self.planCache = (0.0, None)

    def setState(self, state, message, current=None):
        self.state = {"state": state, "message": message, "current": current, "at": now()}

    async def run(self):
        backgroundCall.set(True)
        while True:
            result = ""
            try:
                result = await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                #the improver must never die
                log.exception("background improvement step failed")
            if result == "nothing":
                await asyncio.sleep(30.0)
            else:
                await asyncio.sleep(self.pollSeconds)

    #one decision, marks the call as background work
    async def tick(self):
        marker = backgroundCall.set(True)
        try:
            return await self.decideStep()
        finally:
            backgroundCall.reset(marker)

    #why the improver waits right now, an empty text when it may work
    def waitReason(self, settings):
        if not settings["enabled"]:
            self.setState("off", "Off: sections are not improved in the background.")
            return "off"
        idle = self.idleSeconds
        if settings["mode"] == "light":
            idle = self.lightIdleSeconds
        if not activity.idleFor(idle):
            if activity.isBusy():
                self.setState("paused", "Paused: you're using the model.")
            else:
                self.setState("paused", "Waiting for a quiet moment before improving anything.")
            return "busy"
        if self.ctx.router.status == "offline":
            self.setState("paused", "Paused: the local AI runtime isn't reachable right now.")
            return "busy"
        if settings["mode"] == "light" and resources.systemBusy():
            self.setState("paused", "Paused: your computer is busy (Light mode waits until it is idle).")
            return "busy"
        return ""

    async def decideStep(self):
        settings = loadSettings(self.db)
        waiting = self.waitReason(settings)
        if waiting:
            return waiting
        target = self.pickTarget()
        if target is None:
            self.setState("idle", "Nothing to improve right now. Sections are looked at again later.")
            return "nothing"
        plan = await self.plan(force=True)
        writer = plan.writer(target.kind)
        if not writer:
            self.setState("paused", "Paused: not enough free memory for a better model.")
            return "memory"
        judge = plan.judgeFor(writer)
        #models in memory before this job were loaded by someone else and are never unloaded by the improver
        self.preloaded = set()
        for model in plan.installed:
            if model.get("loaded"):
                self.preloaded.add(model["name"])
        label = passLabel.get(target.kind, target.kind)
        current = {"unit_id": target.unitId, "section_id": target.sectionId, "heading": target.heading,
                   "kind": target.kind, "label": label, "model": writer, "judge": judge}
        self.setState("working", f"Improving “{cleanField(target.heading, 80)}” — {label.lower()}",
                      current)
        try:
            result = await self.improve(target, writer, judge)
        except Yielded:
            if self.ctx.router.status == "offline":
                self.setState("paused", "Paused: the local AI runtime isn't reachable right now.")
            else:
                self.setState("paused", "Paused: you're using the model.")
            return "yielded"
        finally:
            await self.unloadModels({writer, judge})
        self.setState("idle", result["message"], {**current, "accepted": result["accepted"]})
        if result["accepted"]:
            return "accepted"
        return "rejected"

    #the choice of models now, kept for a few seconds unless forced
    async def plan(self, force=False):
        stamp, cached = self.planCache
        if cached is not None and not force and time.monotonic() - stamp < 5:
            return cached
        settings = loadSettings(self.db)
        models = await resources.localModels(self.ctx)
        memory = await asyncio.to_thread(resources.measureMemory)
        plan = resources.makePlan(models, memory, settings["mode"], settings["keep_free_gb"],
                                  ctxTokens=self.ctx.router.numCtx)
        self.planCache = (time.monotonic(), plan)
        return plan

    #unload the models this job loaded, never a role model of the app or one that was in memory before the job
    async def unloadModels(self, names):
        keep = set(self.preloaded)
        for choice in self.ctx.router.roles.values():
            if choice.model:
                keep.add(choice.model)
        for name in names:
            if name and name not in keep:
                with contextlib.suppress(Exception):
                    await resources.unload(self.ctx, name)

    #run one model call, cancel it and raise Yielded as soon as foreground work starts
    async def call(self, awaitable):
        if activity.shouldYield() or self.off:
            if asyncio.iscoroutine(awaitable):
                awaitable.close()
            raise Yielded()
        task = asyncio.ensure_future(awaitable)
        try:
            while True:
                done, pending = await asyncio.wait({task}, timeout=self.checkSeconds)
                if task in done:
                    return task.result()
                if activity.shouldYield() or self.off:
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await task
                    raise Yielded()
        except asyncio.CancelledError:
            task.cancel()
            raise
