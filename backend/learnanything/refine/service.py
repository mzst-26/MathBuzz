#what the api asks of the improver, settings, status and the revisions of sections
import asyncio
import contextlib
import json
import logging
import time

from ..core.coord import activity
from ..db import now
from . import bridge
from . import resources
from .revisions import Revisions
from .settings import cleanSettings
from .settings import loadSettings
from .settings import settingsKey

log = logging.getLogger("learnanything.refine")


class RefineService(Revisions):
    #the status endpoint measures memory and asks the runtime at most this often
    statusSeconds = 15.0

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db

    #the running improver, None when there is none
    def improver(self):
        return getattr(self.ctx, "refiner", None)

    def settings(self):
        return loadSettings(self.db)

    #save a change of the settings, returns the settings and a problem text
    def saveSettings(self, patch):
        settings, problem = cleanSettings(patch, loadSettings(self.db))
        if problem:
            return None, problem
        self.db.setMeta(settingsKey, json.dumps(settings))
        running = self.improver()
        if running:
            running.settingsChanged(settings)
        return settings, ""

    #memory and model choice for the status line, measured at most every few seconds, nothing is measured while the
    #improver is off and the last reading is shown
    async def planView(self, settings):
        running = self.improver()
        holder = running if running is not None else self.ctx
        stamp, cached = getattr(holder, "statusCache", None) or (0.0, None)
        if cached is not None and (not settings["enabled"] or time.monotonic() - stamp < self.statusSeconds):
            return cached
        mode = settings["mode"]
        keepFree = settings["keep_free_gb"]
        if not settings["enabled"]:
            return resources.makePlan([], resources.Memory(0, 0, "off"), mode, keepFree).asDict()
        try:
            if running is not None:
                plan = await running.plan()
            else:
                models = await resources.localModels(self.ctx)
                memory = await asyncio.to_thread(resources.measureMemory)
                plan = resources.makePlan(models, memory, mode, keepFree)
            view = plan.asDict()
        except Exception as error:
            #the status line never fails
            log.warning("refine status: %s", error)
            view = resources.makePlan([], resources.Memory(0, 0, "unknown"), mode, keepFree).asDict()
        with contextlib.suppress(AttributeError):
            holder.statusCache = (time.monotonic(), view)
        return view

    #the status of the improver for the api
    async def status(self):
        settings = loadSettings(self.db)
        running = self.improver()
        if running is not None:
            state = dict(running.state)
        else:
            state = {"state": "off", "message": "The improver is not running.", "current": None, "at": now()}
        if not settings["enabled"]:
            state = {**state, "state": "off", "message": "Off: sections are not improved in the background."}
        view = await self.planView(settings)
        sql = ("SELECT SUM(accepted AND pass_kind IN ('explain','design','checks','code')) AS a, "
               "SUM(NOT accepted) AS r FROM section_revisions")
        counts = self.db.one(sql)
        return {**settings, **state, "memory": view["memory"], "models": view["models"],
                "budget_gb": view["budget_gb"], "why": view["why"], "installed": view["installed"],
                "foreground": activity.kinds(), "accepted": int(counts["a"] or 0), "rejected": int(counts["r"] or 0)}

    #the learner asked for a section to be improved, the note waits for the improver and the section goes first
    def requestImprovement(self, unitId, sectionId, hint):
        from .revisions import findSection
        from .targets import requestKey
        moduleError, notFound, conflict = bridge.moduleErrors()
        unit = self.unitRow(unitId)
        page = json.loads(unit["page_json"] or "{}")
        if findSection(page, sectionId) is None:
            raise notFound("Section not found")
        saved = dict(hint)
        saved["at"] = now()
        self.db.setMeta(requestKey(unitId, sectionId), json.dumps(saved))
        #a section the learner restored is opened to improvements again
        self.allowImprove(unitId, sectionId)
        return {"ok": True, "queued": True}
