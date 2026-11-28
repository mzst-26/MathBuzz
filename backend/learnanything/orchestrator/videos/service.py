#requests for videos, the status the panel polls, the versions of a unit, cancel and feedback
import re
import time

from ...db import newId
from ...db import now
from ...modules.common import Conflict
from ...modules.common import ModuleError
from ...modules.common import NotFound
from ...modules.service import ModuleService
from ..video_facts import contentHash
from ..video_facts import contentUnits
from .facts import loadJson
from .facts import locate

scopes = ("section", "step")
final = ("done", "failed", "cancelled")
active = ("queued", "planning", "writing")
noteMax = 500
idPattern = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
#first guess of the seconds per scene before any scene has been timed
sceneSeconds = 18.0
#a video of the quiz would read the answers out
noVideoKinds = ("quiz",)
planKeys = ("learner_question", "key_insight", "misconception", "example", "hook", "takeaways")


#a request that is wrong, answered with 422
class BadRequest(ModuleError):
    status = 422


#the columns of a video row the panel shows
def rowView(v):
    return {"id": v["id"], "unit_id": v["unit_id"], "section_id": v["section_id"], "step_id": v["step_id"],
            "scope": v["scope"], "version": v["version"], "kind": v["kind"], "mode": v["mode"],
            "base_version": v["base_version"], "scene_index": v["scene_index"], "status": v["status"],
            "pct": round(float(v["progress"] or 0) * 100), "message": v["message"], "error": v["error"],
            "feedback": v["feedback"], "created_at": v["created_at"], "updated_at": v["updated_at"]}


#the plan as the panel shows it
def planView(plan):
    if not plan:
        return None
    out = {}
    for k in planKeys:
        out[k] = plan.get(k)
    scenes = []
    for s in plan.get("scenes", []):
        scenes.append({"title": s.get("title"), "move": s.get("move"), "recipe": s.get("recipe"),
                       "idea": s.get("idea")})
    out["scenes"] = scenes
    out["by"] = plan.get("by", "model")
    return out


#the scene of a row as the panel shows it
def sceneView(r):
    slots = None
    if r["status"] == "ready":
        slots = loadJson(r["slots_json"], None)
    return {"index": r["idx"], "status": r["status"], "title": r["title"], "move": r["move"], "recipe": r["recipe"],
            "slots": slots, "source": r["spec_source"], "narration": r["narration"],
            "says": loadJson(r["says_json"], []), "kept": bool(r["kept"]), "model": r["model"]}


#the service behind the video routes
class VideoService:

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.modules = ModuleService(ctx)

    def unit(self, unitId):
        if not idPattern.match(unitId or ""):
            raise NotFound("Unit not found")
        u = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
        if not u:
            raise NotFound("Unit not found")
        #404 or 409 legacy, like every module endpoint
        self.modules.space(u["space_id"])
        return u

    def video(self, videoId):
        if not idPattern.match(videoId or ""):
            raise NotFound("Video not found")
        v = self.db.one("SELECT * FROM videos WHERE id=?", (videoId,))
        if not v:
            raise NotFound("Video not found")
        self.modules.space(v["space_id"])
        return v

    #the section of a unit that a video may be made of
    def target(self, unit, sectionId, stepId):
        page = loadJson(unit["page_json"], None)
        sec, st = locate(page, sectionId, stepId)
        if not sec:
            raise NotFound("Section not found")
        if stepId and not st:
            raise NotFound("Step not found")
        if sec.get("status") not in (None, "ready"):
            raise Conflict("This section isn't ready yet. Make a video once it has been written.")
        if sec.get("kind") in noVideoKinds:
            raise Conflict("Quizzes don't get videos: a video would give the answers away.")
        if not contentUnits(sec, stepId):
            raise Conflict("There is nothing on this part of the page to explain yet.")
        return sec, st

    #read the fields of a request, return what was asked
    def readRequest(self, body):
        scope = body.get("scope") or "section"
        sectionId = body.get("section_id") or ""
        stepId = body.get("step_id") or None
        kind = body.get("kind") or "new"
        note = (body.get("note") or "").strip()
        if scope not in scopes:
            raise BadRequest("scope must be section or step")
        if not idPattern.match(sectionId):
            raise BadRequest("section_id is required")
        if scope == "step" and not (stepId and idPattern.match(stepId)):
            raise BadRequest("a step video needs step_id")
        if scope == "section":
            stepId = None
        if kind not in ("new", "edit"):
            raise BadRequest("kind must be new or edit")
        if len(note) > noteMax:
            raise BadRequest(f"the note can be at most {noteMax} characters")
        return scope, sectionId, stepId, kind, note

    #check an edit, return the mode, the base version and the scene index
    def readEdit(self, body, unitId, target):
        mode = body.get("mode") or "fix"
        if mode not in ("fix", "new"):
            raise BadRequest("mode must be fix or new")
        try:
            baseVersion = int(body.get("base_version"))
        except (TypeError, ValueError):
            raise BadRequest("an edit needs base_version") from None
        base = self.db.one("SELECT * FROM videos WHERE unit_id=? AND target=? AND version=?",
                           (unitId, target, baseVersion))
        if not base:
            raise NotFound("That version doesn't exist")
        if base["status"] != "done":
            raise Conflict("That version isn't finished, so it can't be edited yet.")
        sceneIndex = None
        if mode == "fix":
            n = self.db.one("SELECT COUNT(*) AS n FROM video_scenes WHERE video_id=?", (base["id"],))["n"]
            try:
                sceneIndex = int(body.get("scene_index"))
            except (TypeError, ValueError):
                raise BadRequest("say which scene was unclear (scene_index)") from None
            if not 0 <= sceneIndex < n:
                raise BadRequest(f"scene_index must be between 0 and {n - 1}")
        return mode, baseVersion, sceneIndex

    #ask for a video, a job already running for the same part is returned instead
    def create(self, unitId, body):
        unit = self.unit(unitId)
        scope, sectionId, stepId, kind, note = self.readRequest(body)
        sec, st = self.target(unit, sectionId, stepId)
        target = sectionId
        if stepId:
            target = f"{sectionId}/{stepId}"
        mode = None
        baseVersion = None
        sceneIndex = None
        if kind == "edit":
            mode, baseVersion, sceneIndex = self.readEdit(body, unitId, target)
        else:
            note = ""
        marks = ",".join("?" * len(active))
        busy = self.db.one(f"SELECT id, version, status FROM videos WHERE unit_id=? AND target=? AND status IN "
                           f"({marks}) ORDER BY created_at DESC LIMIT 1", (unitId, target, *active))
        if busy:
            return {"id": busy["id"], "version": busy["version"], "status": busy["status"], "existing": True}
        vid = newId()
        with self.db.tx() as c:
            nxt = c.execute("SELECT COALESCE(MAX(version), 0) + 1 AS v FROM videos WHERE unit_id=? AND target=?",
                            (unitId, target)).fetchone()["v"]
            c.execute("INSERT INTO videos(id, space_id, unit_id, section_id, step_id, target, scope, version, kind, "
                      "mode, base_version, scene_index, note, status, message, source_hash, created_at, updated_at) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?, 'queued', 'Waiting to start…', ?, ?, ?)",
                      (vid, unit["space_id"], unitId, sectionId, stepId, target, scope, nxt, kind, mode, baseVersion,
                       sceneIndex, note, contentHash(sec, stepId), now(), now()))
        if self.ctx.videos is not None:
            self.ctx.videos.kick()
        return {"id": vid, "version": nxt, "status": "queued", "existing": False}

    def cancel(self, videoId):
        v = self.video(videoId)
        if v["status"] in final:
            return {"ok": True, "status": v["status"]}
        self.db.execute("UPDATE videos SET status='cancelled', error='Cancelled', message='Cancelled', finished_at=?, "
                        "updated_at=? WHERE id=? AND status IN ('queued','planning','writing')",
                        (now(), now(), videoId))
        #a scene being written when the job stops is not being written any more
        self.db.execute("UPDATE video_scenes SET status='planned', updated_at=? WHERE video_id=? AND "
                        "status='writing'", (now(), videoId))
        if self.ctx.videos is not None:
            self.ctx.videos.cancel(videoId)
        return {"ok": True, "status": "cancelled"}

    def feedback(self, videoId, rating, note=""):
        v = self.video(videoId)
        if rating not in ("up", "down"):
            raise BadRequest("rating must be up or down")
        if len(note or "") > noteMax:
            raise BadRequest(f"the note can be at most {noteMax} characters")
        if v["status"] != "done":
            raise Conflict("Rate a video once it has been made.")
        self.db.execute("UPDATE videos SET feedback=?, feedback_note=?, updated_at=? WHERE id=?",
                        (rating, (note or "").strip(), now(), videoId))
        self.db.logEvent(v["space_id"], "video_feedback",
                         {"video": videoId, "unit": v["unit_id"], "target": v["target"], "version": v["version"],
                          "rating": rating, "model": self.mainModel(videoId)})
        return {"ok": True, "feedback": rating}

    def mainModel(self, videoId):
        r = self.db.one("SELECT model, COUNT(*) AS n FROM video_scenes WHERE video_id=? AND model IS NOT NULL "
                        "GROUP BY model ORDER BY n DESC LIMIT 1", (videoId,))
        if r:
            return r["model"]
        return "page"

    #the status of a video with its plan and scenes
    def view(self, videoId):
        v = self.video(videoId)
        rows = self.db.all("SELECT * FROM video_scenes WHERE video_id=? ORDER BY idx", (videoId,))
        out = rowView(v)
        out["plan"] = planView(loadJson(v["plan_json"], None))
        scenes = []
        ready = 0
        finished = 0
        for r in rows:
            scenes.append(sceneView(r))
            if r["status"] == "ready":
                ready += 1
            if r["status"] in ("ready", "failed"):
                finished += 1
        out["scenes"] = scenes
        unit = self.db.one("SELECT title, page_json FROM units WHERE id=?", (v["unit_id"],))
        page = None
        if unit:
            page = loadJson(unit["page_json"], None)
        sec, st = locate(page, v["section_id"], v["step_id"])
        out["title"] = (st or sec or {}).get("title") or (sec or {}).get("heading") or ""
        out["stale"] = bool(sec) and contentHash(sec, v["step_id"]) != v["source_hash"]
        out["state"] = v["status"]
        out["eta_s"] = self.eta(v, len(rows), finished)
        out["scene_total"] = len(rows)
        out["scenes_ready"] = ready
        return out

    #the seconds left, from the time the finished scenes took
    def eta(self, v, total, done):
        if v["status"] in final:
            return 0
        started = v["started_at"]
        per = sceneSeconds
        if started and done:
            per = max(2.0, (time.time() - started) / max(1, done))
        guess = 2
        if v["scope"] == "section":
            guess = 3
        remaining = max(0, (total or guess) - done)
        extra = 0
        if v["status"] in ("queued", "planning"):
            extra = 12
        return int(per * remaining + extra)

    #every version of every video of a unit, grouped by section or step
    def listVideos(self, unitId):
        self.unit(unitId)
        rows = self.db.all("SELECT * FROM videos WHERE unit_id=? AND status != 'cancelled' ORDER BY target, version",
                           (unitId,))
        groups = {}
        for v in rows:
            if v["target"] not in groups:
                groups[v["target"]] = {"target": v["target"], "section_id": v["section_id"], "step_id": v["step_id"],
                                       "scope": v["scope"], "versions": [], "active": None}
            g = groups[v["target"]]
            item = rowView(v)
            item["scenes"] = self.db.one("SELECT COUNT(*) AS n FROM video_scenes WHERE video_id=?", (v["id"],))["n"]
            if v["status"] in active:
                g["active"] = item
            g["versions"].append(item)
        found = []
        for target in groups:
            found.append(groups[target])
        return {"unit_id": unitId, "videos": found}
