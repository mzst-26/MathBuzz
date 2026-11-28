#one video job, plan, then each scene one by one, stored as it is made so the player can start on scene 1
import asyncio
import json
import logging
import time

from ...ai.errors import AIUnavailable
from ...core.coord import activity
from ...db import now
from .adapter import Recipes
from .facts import buildFacts
from .facts import loadJson
from .plan import makePlan
from .scene import critique
from .scene import makeVideoScene

log = logging.getLogger("learnanything.videos")
final = ("done", "failed", "cancelled")
running = ("queued", "planning", "writing")


#the column list of an update, such as a=?, b=?
def setClause(kw):
    parts = []
    for k in kw:
        parts.append(f"{k}=?")
    return ", ".join(parts)


#raised inside a job when the video was cancelled while it was running
class Cancelled(Exception):
    pass


#makes the videos
class VideoMaker:

    def __init__(self, ctx, recipes=None):
        self.ctx = ctx
        self.db = ctx.db
        self.rec = recipes or Recipes()

    def status(self, vid):
        r = self.db.one("SELECT status FROM videos WHERE id=?", (vid,))
        if r:
            return r["status"]
        return None

    def alive(self, vid):
        if self.status(vid) not in running:
            raise Cancelled()

    #update columns of a video that is still running
    def setVideo(self, vid, **kw):
        kw["updated_at"] = now()
        cols = setClause(kw)
        self.db.execute(f"UPDATE videos SET {cols} WHERE id=? AND status IN ('queued','planning','writing')",
                        (*kw.values(), vid))

    def setScene(self, vid, idx, **kw):
        kw["updated_at"] = now()
        cols = setClause(kw)
        self.db.execute(f"UPDATE video_scenes SET {cols} WHERE video_id=? AND idx=?", (*kw.values(), vid, idx))

    #the facts of a video row
    def facts(self, v):
        return buildFacts(self.db, v)

    async def plan(self, facts, avoid=None, note=""):
        return await makePlan(self.ctx, self.rec, facts, avoid, note)

    async def scene(self, facts, plan, i, note="", previous=None, used=None):
        return await makeVideoScene(self.ctx, self.rec, facts, plan, i, note, previous, used)

    async def critique(self, facts, sc, rid, f):
        return await critique(self.ctx, self.rec, facts, sc, rid, f)

    #run one video job, a broken video never stops the queue
    async def run(self, vid):
        v = self.db.one("SELECT * FROM videos WHERE id=?", (vid,))
        if not v or v["status"] in final:
            return
        try:
            async with activity.foreground("video"):
                await self.runJob(v)
        except Cancelled:
            self.unwrite(vid)
        except asyncio.CancelledError:
            self.unwrite(vid)
            raise
        except AIUnavailable as error:
            self.fail(vid, str(error))
        except Exception as error:
            log.exception("video %s failed", vid)
            self.fail(vid, f"Something went wrong while making this video: {error}")

    #after a cancel or a shutdown no scene stays writing, a restart queues the job again from planned
    def unwrite(self, vid):
        self.db.execute("UPDATE video_scenes SET status='planned', updated_at=? WHERE video_id=? AND status='writing'",
                        (now(), vid))

    def fail(self, vid, msg):
        self.setVideo(vid, status="failed", error=msg[:500], message="The video could not be made.",
                      finished_at=now())

    #videos keep their own queue but yield to section writing, for at most limit seconds so a video is never starved
    async def yieldToSections(self, limit=30.0):
        t0 = time.monotonic()
        while "section" in activity.kinds() and time.monotonic() - t0 < limit:
            await activity.waitChange(min(2.0, limit))

    #the base video of an edit, or None
    def baseOf(self, v):
        return self.db.one("SELECT * FROM videos WHERE unit_id=? AND target=? AND version=?",
                           (v["unit_id"], v["target"], v["base_version"]))

    #store a new plan and its planned scenes
    def storePlan(self, vid, plan):
        with self.db.tx() as c:
            c.execute("DELETE FROM video_scenes WHERE video_id=?", (vid,))
            for i in range(len(plan["scenes"])):
                s = plan["scenes"][i]
                c.execute("INSERT INTO video_scenes(video_id, idx, status, title, move, idea, recipe, updated_at) "
                          "VALUES (?,?, 'planned', ?,?,?,?,?)",
                          (vid, i, s["title"], s.get("move", ""), s.get("idea", ""), s["recipe"], now()))
            c.execute("UPDATE videos SET plan_json=?, updated_at=? WHERE id=? AND status IN ('queued','planning')",
                      (json.dumps(plan), now(), vid))

    #the plan of a job, a job resumed after a restart keeps its plan and its finished scenes
    async def planFor(self, v, facts, base, note):
        vid = v["id"]
        plan = loadJson(v["plan_json"], None)
        if plan is not None:
            return plan
        self.setVideo(vid, status="planning", progress=0.03, message="Planning the lesson…")
        if base is not None and v["mode"] == "fix":
            return self.copyForFix(v, base)
        avoid = []
        if base:
            for s in (loadJson(base["plan_json"], {}) or {}).get("scenes", []):
                avoid.append(s["title"])
        await self.yieldToSections()
        plan = await self.plan(facts, avoid=avoid, note=note)
        self.alive(vid)
        self.storePlan(vid, plan)
        return plan

    #how many scenes are finished
    def doneScenes(self, vid):
        n = 0
        for x in self.db.all("SELECT status FROM video_scenes WHERE video_id=?", (vid,)):
            if x["status"] in ("ready", "failed"):
                n += 1
        return n

    async def runJob(self, v):
        vid = v["id"]
        if not self.rec.ok:
            self.fail(vid, "The video recipes aren't installed in this copy of Learn Anything.")
            return
        facts = self.facts(v)
        if facts is None:
            self.fail(vid, "This part of the page no longer exists.")
            return
        if not v["started_at"]:
            self.setVideo(vid, started_at=now())
        note = v["note"] or ""
        base = None
        if v["kind"] == "edit":
            base = self.baseOf(v)
            if not base:
                self.fail(vid, "The version this edit starts from no longer exists.")
                return
        plan = await self.planFor(v, facts, base, note)
        self.alive(vid)
        self.db.execute("UPDATE video_scenes SET status='planned' WHERE video_id=? AND status='writing'", (vid,))
        rows = self.db.all("SELECT * FROM video_scenes WHERE video_id=? ORDER BY idx", (vid,))
        total = len(rows)
        self.setVideo(vid, status="writing", progress=0.1, message=f"Writing scene 1 of {total}…")
        previous = None
        if base is not None and v["mode"] == "fix":
            r = self.db.one("SELECT slots_json, recipe FROM video_scenes WHERE video_id=? AND idx=?",
                            (base["id"], v["scene_index"]))
            if r:
                previous = {"recipe": r["recipe"], "slots": loadJson(r["slots_json"], None)}
        used = set()
        for r in rows:
            if r["status"] == "ready":
                used.add(r["narration"])
        for r in rows:
            if r["status"] in ("ready", "failed"):
                continue
            await self.writeScene(v, facts, plan, r, total, note, previous, used)
        ready = self.db.one("SELECT COUNT(*) AS n FROM video_scenes WHERE video_id=? AND status='ready'", (vid,))["n"]
        if not ready:
            self.fail(vid, "None of the scenes could be made.")
            return
        self.setVideo(vid, status="done", progress=1.0, message="Ready", finished_at=now(), error=None)
        self.db.logEvent(v["space_id"], "video_ready", {"video": vid, "unit": v["unit_id"], "target": v["target"],
                                                       "version": v["version"], "scenes": total, "ready": ready})

    #write one scene and store it
    async def writeScene(self, v, facts, plan, r, total, note, previous, used):
        vid = v["id"]
        i = r["idx"]
        self.alive(vid)
        progress = round(0.1 + 0.88 * self.doneScenes(vid) / max(1, total), 3)
        self.setVideo(vid, progress=progress, message=f"Writing scene {i + 1} of {total}…")
        self.setScene(vid, i, status="writing")
        fix = v["mode"] == "fix" and i == v["scene_index"]
        await self.yieldToSections()
        useNote = ""
        if fix or v["mode"] == "new":
            useNote = note
        before = None
        if fix:
            before = previous
        res = await self.scene(facts, plan, i, note=useNote, previous=before, used=used)
        self.alive(vid)
        if res is None:
            self.setScene(vid, i, status="failed",
                          issues_json=json.dumps(["no valid scene and no page content to build one from"]))
            return
        used.add(res["narration"])
        self.setScene(vid, i, status="ready", recipe=res["recipe"], slots_json=json.dumps(res["slots"]),
                      spec_source=res["source"], narration=res["narration"], says_json=json.dumps(res["says"]),
                      issues_json=json.dumps(res["issues"][:8]), model=res["model"], ms=res["ms"])

    #edit fix, the scenes of the base version are copied byte for byte and only the flagged scene is planned again
    def copyForFix(self, v, base):
        plan = loadJson(base["plan_json"], {}) or {}
        with self.db.tx() as c:
            c.execute("DELETE FROM video_scenes WHERE video_id=?", (v["id"],))
            c.execute("INSERT INTO video_scenes(video_id, idx, status, title, move, idea, recipe, slots_json, "
                      "spec_source, narration, says_json, takeaways_json, issues_json, kept, model, ms, updated_at) "
                      "SELECT ?, idx, status, title, move, idea, recipe, slots_json, spec_source, narration, "
                      "says_json, takeaways_json, issues_json, 1, model, ms, ? FROM video_scenes WHERE video_id=? "
                      "ORDER BY idx", (v["id"], now(), base["id"]))
            c.execute("UPDATE video_scenes SET status='planned', kept=0, slots_json=NULL, narration='', "
                      "says_json='[]', issues_json='[]', spec_source=NULL, model=NULL, ms=NULL "
                      "WHERE video_id=? AND idx=?", (v["id"], v["scene_index"]))
            c.execute("UPDATE videos SET plan_json=?, updated_at=? WHERE id=?", (base["plan_json"], now(), v["id"]))
        return plan
