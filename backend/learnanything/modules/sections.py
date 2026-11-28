#writing one section at a time, claimed under the unit lock, verified, converted and published the moment it is done
import asyncio
import json
import logging
import secrets

from ..orchestration.graph import CourseGraph
from ..orchestration.scouts import usedAssets
from ..ai.errors import AIUnavailable
from ..ai.errors import runtimeDown
from ..ai.smallmode.unit import draftTeaching
from ..ai.module_drafts import teachingKinds
from ..core.coord import activity
from ..core.coord import nextStepId
from ..core.coord import sectionHash
from ..core.coord import unitLock
from ..core.ids import newId
from ..core.ids import now
from ..core.text import loadJson
from ..orchestrator.learner import Learner
from . import common
from .common import ModuleError
from .common import hasContent
from .common import retryKeys
from .drafting import SectionDrafting
from .grounding import markSection
from .grounding import researchSources
from .grounding import syncKnowledge
from .outline import OutlineWriter
from .page import PageBuilder
from .page import checkPage
from .toolvisuals import resolveArtifacts

log = logging.getLogger("learnanything.modules")


#a section whose writer is gone, back to the queue keeping its content, or ready or failed after an error
def unclaim(sec, error=None):
    had = hasContent(sec)
    sec.pop("claim", None)
    sec.pop("started_at", None)
    if error is None:
        sec["status"] = "planned"
    elif had:
        sec["status"] = "ready"
        for k in ("instructions", "requested_at") + retryKeys:
            sec.pop(k, None)
    else:
        sec["status"] = "failed"
        sec["error"] = error or "the section could not be written"


#the index of a section on a page, None when it is not there
def sectionIndex(page, sectionId):
    sections = (page or {}).get("sections") or []
    for i in range(len(sections)):
        if sections[i]["id"] == sectionId:
            return i
    return None


#a drafted section ready to be converted by a page builder
class Drafted:

    def __init__(self, kind, outlineSection, draft, scenes=None):
        self.kind = kind
        self.outlineSection = outlineSection
        self.draft = draft
        self.scenes = scenes

    #the contract section
    def build(self, builder):
        if self.kind in teachingKinds:
            return builder.section(self.outlineSection, self.draft, self.scenes)
        if self.kind == "cheatsheet":
            return builder.cheatsheet(self.outlineSection, self.draft)
        return builder.quiz(self.outlineSection, self.draft)


#outlines and sections of units
class UnitGenerator(OutlineWriter, SectionDrafting):

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.learner = Learner(ctx.db)

    #write one section, every way out releases its claim so a section is never left writing with no writer
    async def writeSection(self, unitId, sectionId, claim=None):
        claim = claim or secrets.token_hex(6)
        async with unitLock(unitId):
            unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
            page = None
            if unit:
                page = loadJson(unit["page_json"], None)
            if not unit or not page or unit["status"] == "planned":
                return
            i = sectionIndex(page, sectionId)
            if i is None or page["sections"][i].get("status") != "planned":
                return
            sec = page["sections"][i]
            sec["status"] = "writing"
            sec["started_at"] = now()
            sec["claim"] = claim
            buildId = page.get("build_id")
            instructions = str(sec.get("instructions") or unit["instructions"] or "")
            self.db.execute("UPDATE units SET page_json=?, updated_at=? WHERE id=?", (json.dumps(page), now(), unitId))
        settled = False
        try:
            settled = await self.writeClaimed(unit, page, sectionId, claim, buildId, instructions)
        except asyncio.CancelledError:
            await self.releaseClaim(unitId, sectionId, claim)
            settled = True
            raise
        except Exception as error:
            log.exception("section %s of unit %s failed", sectionId, unitId)
            await self.releaseClaim(unitId, sectionId, claim, error=str(error)[:300])
            settled = True
            raise
        finally:
            if not settled:
                await self.releaseClaim(unitId, sectionId, claim)

    #release a writing claim if it is still this writers, returns whether it was
    async def releaseClaim(self, unitId, sectionId, claim, error=None):
        async with unitLock(unitId):
            unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
            page = None
            if unit:
                page = loadJson(unit["page_json"], None)
            i = sectionIndex(page, sectionId)
            if i is None:
                return False
            sec = page["sections"][i]
            if sec.get("status") != "writing" or sec.get("claim") != claim:
                return False
            unclaim(sec, error)
            if unit["status"] in ("outlined", "ready", "failed"):
                self.store(unit, page, None)
            else:
                #the unit is being planned again, its old page stays as it is without the claim
                self.db.execute("UPDATE units SET page_json=?, updated_at=? WHERE id=?",
                                (json.dumps(page), now(), unitId))
            return True

    #a section written again starts a new chain of versions, stored as its first version when it replaces content
    def newChain(self, unit, page, cur, newSec, had):
        newSec["chain"] = newId()
        top = self.db.one("SELECT MAX(rev) AS r, COUNT(*) AS n FROM section_revisions WHERE unit_id=? AND "
                          "section_id=? AND rev IS NOT NULL", (unit["id"], cur["id"]))
        if not had and not (top and top["n"]):
            return
        body = {}
        for k in newSec:
            if k not in ("revision", "improved_at"):
                body[k] = newSec[k]
        rev = 0
        if top and top["r"] is not None:
            rev = top["r"] + 1
        baseHash = ""
        if had:
            baseHash = sectionHash(cur)
        self.db.execute(
            "INSERT INTO section_revisions(id, space_id, unit_id, section_id, rev, page_section_json, base_hash, "
            "pass_kind, models_json, scores_json, summary, accepted, reason, created_at, build_id, chain, "
            "content_hash) VALUES (?,?,?,?,?,?,?, 'rewrite', '{}', '{}', ?, 1, ?, ?, ?, ?, ?)",
            (newId(), unit["space_id"], unit["id"], cur["id"], rev, json.dumps(body), baseHash, "Written again",
             "the section was written again (a rewrite): a new chain of versions starts here", now(),
             page.get("build_id") or "", newSec["chain"], sectionHash(newSec)))

    #draft the section, a teaching section, a cheat sheet or a quiz
    async def draft(self, unit, page, outline, s, instructions, module, concepts, lang, vlog):
        sectionId = s["id"]
        kind = s["kind"]
        label = kind
        if kind in teachingKinds:
            label = "section"
        async with activity.foreground(label):
            if kind in teachingKinds:
                before, after, previous = self.neighbours(unit, page, sectionId)
                index = outline["sections"].index(s)
                d = await draftTeaching(self, unit, module, outline, s, index, concepts, lang, instructions,
                                        before=before, after=after, previousUnit=previous)
                await resolveArtifacts(self.ctx, unit, d, module.get("subject") or "")
                CourseGraph(self.db, unit["space_id"]).done(sectionId, usedAssets(d))
                scenes = await self.scenes(module, s, d, vlog)
                return Drafted(kind, s, d, scenes)
            if kind == "cheatsheet":
                return Drafted(kind, s, await self.cheatsheet(unit, module, outline, concepts))
            return Drafted(kind, s, await self.quiz(unit, module, concepts))

    #draft a claimed section and merge the result into the page read again under the lock
    async def writeClaimed(self, unit, page, sectionId, claim, buildId, instructions):
        unitId = unit["id"]
        if not self.db.one("SELECT 1 FROM spaces WHERE id=?", (unit["space_id"],)):
            #the module was deleted meanwhile
            return False
        outline = loadJson(unit["outline_json"], None) or {"title": page.get("title", ""), "sections": []}
        s = None
        for x in outline.get("sections", []):
            if x["id"] == sectionId:
                s = x
        vlog = []
        module, concepts, lang = self.context(unit)
        drafted = None
        err = ""
        down = False
        bad = False
        try:
            if s is None:
                raise ModuleError("this section is no longer in the unit's plan")
            drafted = await self.draft(unit, page, outline, s, instructions, module, concepts, lang, vlog)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            #one broken section never blocks the queue
            down = runtimeDown(error)
            bad = not down and isinstance(error, AIUnavailable)
            if not isinstance(error, (AIUnavailable, ModuleError)):
                log.exception("section %s of unit %s failed", sectionId, unitId)
            err = str(getattr(error, "message", "") or error)[:300]
        async with unitLock(unitId):
            result = self.merge(unitId, sectionId, claim, buildId, s, drafted, concepts, vlog, err, down, bad)
        if result is None:
            return True
        newSec, err = result
        if self.db.one("SELECT 1 FROM spaces WHERE id=?", (unit["space_id"],)):
            ready = newSec is not None and newSec.get("status") == "ready"
            self.db.logEvent(unit["space_id"], "section_written", {"unit": unitId, "section": sectionId, "ok": not err,
                                                                   "retry": bool(down or bad) and not ready,
                                                                   "verify": vlog[:20]})
        return True

    #convert a draft with a page builder, the new section and the error, the rows are dropped when it is not used
    def convert(self, unit, page, i, drafted, concepts, vlog):
        builder = None
        newSec = None
        err = ""
        try:
            builder = PageBuilder(self.ctx, unit, concepts, vlog, stepStart=nextStepId(self.db, page, unit["id"]))
            newSec = drafted.build(builder)
            if page["sections"][i].get("supplementary"):
                newSec["supplementary"] = True
            #steps cite the sources research found, a step no source stands behind is flagged uncertain
            if newSec.get("kind") in teachingKinds:
                markSection(self.db, unit["space_id"], unit["id"], newSec, researchSources(self.db, unit["space_id"]))
            if newSec.get("status") == "ready":
                #the contract, checked before anything is replaced
                sections = list(page["sections"])
                sections[i] = newSec
                checked = dict(page)
                checked["sections"] = sections
                checkPage(checked)
            else:
                err = "the draft had nothing usable in it"
            page["next_step"] = max(builder.counter, int(page.get("next_step") or 1))
        except Exception as error:
            #a converter bug fails this section only
            log.exception("converting section %s of unit %s failed", page["sections"][i]["id"], unit["id"])
            err = str(error)[:300]
            newSec = None
        if (newSec is None or newSec.get("status") != "ready") and builder is not None:
            builder.dropCreated()
        return newSec, err

    #put the result into the page read again under the lock, None when the draft belongs to an old page
    def merge(self, unitId, sectionId, claim, buildId, s, drafted, concepts, vlog, err, down, bad):
        unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
        page = None
        if unit:
            page = loadJson(unit["page_json"], None)
        i = sectionIndex(page, sectionId)
        cur = None
        if i is not None:
            cur = page["sections"][i]
        mine = cur is not None and cur.get("status") == "writing" and cur.get("claim") == claim
        if not unit or not page or unit["status"] == "planned" or page.get("build_id") != buildId:
            #deleted, or the whole unit is being rewritten, the claim is released on the page stored now
            if mine:
                unclaim(cur)
                self.db.execute("UPDATE units SET page_json=?, updated_at=? WHERE id=?",
                                (json.dumps(page), now(), unitId))
            return None
        if not mine:
            return None
        newSec = None
        if drafted is not None:
            newSec, convertErr = self.convert(unit, page, i, drafted, concepts, vlog)
            if convertErr:
                err = convertErr
                #a draft with nothing usable counts as invalid output, a converter bug does not
                bad = bad or newSec is not None
        had = hasContent(cur)
        message = None
        name = (s or cur).get("nav", sectionId)
        if newSec is not None and newSec.get("status") == "ready":
            self.newChain(unit, page, cur, newSec, had)
            page["sections"][i] = newSec
        elif down or (bad and int(cur.get("fails") or 0) + 1 < common.maxBad):
            #an outage or invalid output fewer than maxBad times, back to the queue after a pause
            key = "fails"
            base = common.retryBadS
            if down:
                key = "unavailable"
                base = common.retryUnavailableS
            n = int(cur.get(key) or 0) + 1
            cur[key] = n
            cur["retry_at"] = now() + common.retryDelay(base, n)
            cur["status"] = "planned"
            cur.pop("claim", None)
            cur.pop("started_at", None)
        elif had:
            #a rewrite that failed keeps the previous content
            cur["status"] = "ready"
            for k in ("instructions", "requested_at", "started_at", "claim") + retryKeys:
                cur.pop(k, None)
            if err:
                message = f"Couldn't rewrite “{name}”: {err}"[:500]
        else:
            failed = PageBuilder(self.ctx, unit, concepts, vlog).failed(s or cur)
            failed["planned_steps"] = cur.get("planned_steps") or []
            failed["error"] = err or "the section could not be written"
            page["sections"][i] = failed
            if err:
                message = f"Couldn't write “{name}”: {err}"[:500]
        self.store(unit, page, message)
        return newSec, err

    #write the page back and settle the unit, ready once every section is written, failed when no teaching section was
    def store(self, unit, page, error):
        secs = page["sections"]
        openCount = 0
        okCount = 0
        for x in secs:
            if x.get("status") in ("planned", "writing"):
                openCount += 1
            if x["kind"] in teachingKinds and x.get("status") == "ready":
                okCount += 1
        settled = len(secs) - openCount
        status = unit["status"]
        err = error
        if not openCount and status in ("outlined", "failed"):
            valid = True
            if okCount:
                try:
                    checkPage(page)
                except ValueError as problem:
                    log.error("unit %s page failed validation: %s", unit["id"], problem)
                    valid = False
            if okCount and valid:
                status = "ready"
                err = None
            else:
                status = "failed"
                err = error or "None of the sections could be written."
        elif openCount and status == "failed":
            status = "outlined"
        self.db.execute("UPDATE units SET page_json=?, status=?, progress=?, error=?, updated_at=? WHERE id=?",
                        (json.dumps(page), status, round(settled / max(1, len(secs)), 3), err, now(), unit["id"]))
        if status == "ready" and unit["status"] != "ready":
            self.db.execute("UPDATE units SET instructions='', requested_at=NULL, pending_sections_json='[]' "
                            "WHERE id=?", (unit["id"],))
            self.db.logEvent(unit["space_id"], "unit_ready", {"unit": unit["id"], "position": unit["position"]})
        self.db.execute("UPDATE spaces SET updated_at=? WHERE id=?", (now(), unit["space_id"]))
        #the knowledge graph follows every written section
        syncKnowledge(self.db, unit["space_id"])
