#the module service, the chat acts as the creator of a teaching environment (docs/MODULE_SYSTEM.md sections 2 and 3)
import json

from ..core.ids import now
from ..orchestrator.learner import Learner
from .actions import StudentActions
from .blueprint import BlueprintBuild
from .common import Conflict
from .common import NotFound
from .common import profileOf
from .creator import CreatorChat
from .learning import LearningViews
from .reads import ReadViews


#a stored json object, empty when it is missing or broken
def parseJson(text):
    try:
        found = json.loads(text or "{}")
    except ValueError:
        return {}
    if not isinstance(found, dict):
        return {}
    return found


#create modules, store blueprints and learning signals, the creator chat and every read view
class ModuleService(ReadViews, LearningViews, StudentActions, BlueprintBuild, CreatorChat):

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.learner = Learner(ctx.db)

    #wake the build worker
    def kick(self):
        if self.ctx.scheduler is not None:
            self.ctx.scheduler.kick()

    #a module, 404 when unknown and 409 legacy for a space from before modules so the page offers convert
    def space(self, spaceId):
        sp = self.db.one("SELECT * FROM spaces WHERE id=?", (spaceId,))
        if not sp:
            raise NotFound("Module not found")
        if not profileOf(sp).get("module"):
            raise Conflict("legacy")
        return sp

    #write the profile, keys written elsewhere since it was read (the assistant, the subject) are kept
    def saveProfile(self, spaceId, prof):
        with self.db.tx() as conn:
            row = conn.execute("SELECT profile_json FROM spaces WHERE id=?", (spaceId,)).fetchone()
            merged = dict(prof)
            if row is not None:
                stored = parseJson(row["profile_json"])
                for key in stored:
                    if key not in merged:
                        merged[key] = stored[key]
            conn.execute("UPDATE spaces SET profile_json=?, updated_at=? WHERE id=?",
                         (json.dumps(merged), now(), spaceId))
        #the caller keeps using its dict, so it sees the kept keys too
        for key in merged:
            if key not in prof:
                prof[key] = merged[key]

    def unit(self, unitId):
        u = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
        if not u:
            raise NotFound("Unit not found")
        return u

    #the units of a module in order
    def units(self, spaceId):
        return self.db.all("SELECT * FROM units WHERE space_id=? ORDER BY position", (spaceId,))
