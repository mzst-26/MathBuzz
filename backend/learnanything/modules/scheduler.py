#the build worker, every planned unit gets its outline first, then sections are written one queue for all modules
import asyncio
import json
import logging
import secrets
import time

from ..core.coord import nextStepId
from ..core.ids import now
from ..core.text import loadJson
from ..orchestrator.curriculum import cleanField
from .common import hasContent
from .page import checkPage
from .queue import sectionQueue

log = logging.getLogger("learnanything.modules")
#while the runtime is offline it is probed this often and nothing new starts
probeSeconds = 5.0


#the section ids a stored list of pending rewrites asks for, with their instructions
def pendingRewrites(text):
    out = {}
    for p in loadJson(text, []):
        if isinstance(p, dict):
            out[p.get("section_id")] = p.get("instructions", "")
    return out


#what to do when a build job ends, a writing claim it still holds is released and errors are noted
class JobDone:

    def __init__(self, scheduler, key, claim):
        self.scheduler = scheduler
        self.key = key
        self.claim = claim

    def __call__(self, task):
        from .sections import UnitGenerator
        sch = self.scheduler
        key = self.key
        sch.jobs.pop(key, None)
        failed = task.cancelled() or task.exception() is not None
        if self.claim and key[1] and failed:
            #safety net, the claim goes back to the queue or fails
            err = None
            if not task.cancelled():
                err = str(task.exception())[:300]
            try:
                asyncio.ensure_future(UnitGenerator(sch.ctx).releaseClaim(key[0], key[1], self.claim, err))
            except RuntimeError:
                pass
        if not task.cancelled() and task.exception() is not None:
            log.error("build job %s failed: %r", key, task.exception())
            if key[1]:
                text = f"Something went wrong while writing this unit: {task.exception()}"[:500]
                sch.ctx.db.execute("UPDATE units SET error=?, updated_at=? WHERE id=?", (text, now(), key[0]))
            else:
                text = f"Something went wrong: {task.exception()}"[:500]
                sch.ctx.db.execute("UPDATE units SET status='failed', error=?, updated_at=? WHERE id=? AND "
                                   "status='planned'", (text, now(), key[0]))
        sch.wake.set()


#the build pipeline, structure first, then content section by section, nothing ready is rewritten unasked
class UnitScheduler:

    def __init__(self, ctx):
        self.ctx = ctx
        self.wake = asyncio.Event()
        self.task = None
        #running jobs by unit id and section id, an empty section id is an outline
        self.jobs = {}
        self.viewing = None
        self.probeAt = 0.0
        try:
            self.parallel = max(1, min(2, int(getattr(ctx.settings, "sectionParallel", 1) or 1)))
        except (TypeError, ValueError):
            self.parallel = 1

    #after a restart interrupted work goes back to planned and old pending rewrites join the queue
    def recover(self):
        db = self.ctx.db
        self.recoverGenerating()
        db.execute("UPDATE units SET status='planned', progress=0 WHERE status='generating'")
        for u in db.all("SELECT id, status, page_json, pending_sections_json FROM units WHERE page_json IS NOT NULL"):
            page = loadJson(u["page_json"], None)
            if not page:
                continue
            pending = pendingRewrites(u["pending_sections_json"])
            changed = False
            for sec in page.get("sections", []):
                if sec.get("status") in ("writing", "generating") or sec["id"] in pending:
                    sec["status"] = "planned"
                    sec.pop("started_at", None)
                    sec.pop("claim", None)
                    if pending.get(sec["id"]):
                        sec["instructions"] = pending[sec["id"]]
                    changed = True
            if changed:
                if "build_id" not in page:
                    page["build_id"] = secrets.token_hex(6)
                    page["next_step"] = nextStepId(db, page, u["id"])
                db.execute("UPDATE units SET page_json=?, pending_sections_json='[]' WHERE id=?",
                           (json.dumps(page), u["id"]))

    #a unit an older version left generating keeps its finished sections and continues section by section
    #without an outline covering what is missing it is planned again from scratch
    def recoverGenerating(self):
        db = self.ctx.db
        for u in db.all("SELECT id, page_json, outline_json, pending_sections_json FROM units WHERE "
                        "status='generating'"):
            page = loadJson(u["page_json"], None)
            outline = loadJson(u["outline_json"], None) or {}
            if not page or not page.get("sections"):
                continue
            plan = {}
            for x in outline.get("sections") or []:
                if isinstance(x, dict):
                    plan[x.get("id")] = x
            pending = set(pendingRewrites(u["pending_sections_json"]))
            anyContent = False
            unplanned = False
            for x in page["sections"]:
                if hasContent(x):
                    anyContent = True
                elif x.get("status") != "failed" and x["id"] not in plan:
                    unplanned = True
            if not anyContent or unplanned:
                continue
            for x in page["sections"]:
                x.pop("claim", None)
                x.pop("started_at", None)
                if hasContent(x):
                    x["status"] = "ready"
                    if x["id"] in pending:
                        x["status"] = "planned"
                elif x.get("status") != "failed":
                    x["status"] = "planned"
                    planned = []
                    for t in (plan[x["id"]].get("steps") or [])[:4]:
                        planned.append(cleanField(t, 120))
                    x.setdefault("planned_steps", planned)
            if "build_id" not in page:
                page["build_id"] = secrets.token_hex(6)
            page["next_step"] = nextStepId(db, page, u["id"])
            status = self.recoveredStatus(page)
            if status is None:
                continue
            db.execute("UPDATE units SET status=?, page_json=?, pending_sections_json='[]', updated_at=? WHERE id=?",
                       (status, json.dumps(page), now(), u["id"]))

    #outlined while something is planned, ready when all is finished, None for an old page the browser cannot render
    def recoveredStatus(self, page):
        for x in page["sections"]:
            if x.get("status") == "planned":
                return "outlined"
        try:
            checkPage(page)
        except ValueError:
            return None
        return "ready"

    def start(self):
        from .service import ModuleService
        self.recover()
        ModuleService(self.ctx).resumeBuilds()
        self.task = asyncio.create_task(self.run())

    async def stop(self):
        tasks = []
        if self.task:
            tasks.append(self.task)
        tasks.extend(self.jobs.values())
        for t in tasks:
            t.cancel()
        for t in tasks:
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass

    def kick(self):
        self.wake.set()

    #the student is looking at this unit and section, the queue continues from there
    def view(self, unitId, sectionId):
        self.viewing = {"unit_id": unitId, "section_id": sectionId or None, "at": time.time()}

    def queue(self):
        return sectionQueue(self.ctx.db, self.viewing)

    #the planned unit whose outline is written next, opened units first
    def pickOutline(self):
        return self.ctx.db.one(
            "SELECT u.id FROM units u JOIN spaces s ON s.id = u.space_id WHERE u.status = 'planned' "
            "AND (u.retry_at IS NULL OR u.retry_at <= ?) "
            "ORDER BY (u.requested_at IS NULL), u.requested_at DESC, s.created_at, u.position LIMIT 1", (now(),))

    #the next section to write, not waiting out a pause and not already running
    def pickSection(self, queue=None):
        t = now()
        if queue is None:
            queue = self.queue()
        for it in queue:
            free = (it["unit_id"], it["section_id"]) not in self.jobs
            if it["status"] == "planned" and it["eligible"] and float(it.get("retry_at") or 0) <= t and free:
                return it
        return None

    #seconds until the earliest pause ends, a section or an outline, or None
    def nextRetry(self):
        t = now()
        times = []
        for it in self.queue():
            if it["status"] == "planned" and it.get("retry_at"):
                times.append(float(it["retry_at"]))
        row = self.ctx.db.one("SELECT MIN(retry_at) AS r FROM units WHERE status='planned' AND retry_at IS NOT NULL")
        if row and row["r"]:
            times.append(float(row["r"]))
        if not times:
            return None
        return max(0.2, min(times) - t)

    def spawn(self, key, coro, claim=""):
        task = asyncio.create_task(coro)
        self.jobs[key] = task
        task.add_done_callback(JobDone(self, key, claim))

    #true while the runtime is unreachable, nothing new starts so a short outage fails nothing
    async def offline(self):
        router = self.ctx.router
        if router.status != "offline":
            return False
        if time.monotonic() >= self.probeAt:
            self.probeAt = time.monotonic() + probeSeconds
            try:
                await router.refresh()
            except Exception:
                pass
        return router.status == "offline"

    #start what can start now, outlines before any section
    def startWork(self, gen):
        while len(self.jobs) < self.parallel:
            outlining = False
            for k in self.jobs:
                if not k[1]:
                    outlining = True
            row = self.pickOutline()
            if row is not None:
                if outlining or (row["id"], "") in self.jobs:
                    break
                self.spawn((row["id"], ""), gen.outlineUnit(row["id"]))
                continue
            if outlining:
                break
            it = self.pickSection()
            if it is None:
                break
            claim = secrets.token_hex(6)
            self.spawn((it["unit_id"], it["section_id"]), gen.writeSection(it["unit_id"], it["section_id"], claim),
                       claim)

    async def run(self):
        from .sections import UnitGenerator
        gen = UnitGenerator(self.ctx)
        while True:
            self.wake.clear()
            wait = 15.0
            if await self.offline():
                await self.sleep(probeSeconds)
                continue
            try:
                self.startWork(gen)
                nxt = self.nextRetry()
                if nxt is not None:
                    wait = min(wait, nxt)
            except asyncio.CancelledError:
                raise
            except Exception:
                #the loop itself must never die
                log.exception("unit scheduler")
            await self.sleep(wait)

    #wait for a kick or the time given
    async def sleep(self, seconds):
        try:
            await asyncio.wait_for(self.wake.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            pass

    #the unit id of a running job, None when nothing runs
    def busy(self):
        for key in self.jobs:
            return key[0]
        return None
