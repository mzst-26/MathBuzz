#the revision table, one row per accepted version, restore or rejected attempt, and the student side of it
import copy
import json

from ..ai.refine_schema import passKinds
from ..ai.refine_schema import passLabel
from ..core.coord import nextStepId
from ..core.coord import sectionHash
from ..core.coord import unitLock
from ..db import newId
from ..db import now
from . import bridge
from .settings import keepRejected
from .settings import keepRevs
from .settings import readJson
from .targets import Target
from .targets import studentKept


#one row of section_revisions, an accepted version with rev 1, 2 and so on (rev 0 is the original it replaced), a
#restore, or a rejected attempt with rev None and the reason, chain is the content chain of the section
def record(db, target, kind, accepted, reason, section=None, baseHash="", models=None, scores=None, summary="",
           rev=None, chain=None, buildId=""):
    sql = ("INSERT INTO section_revisions(id, space_id, unit_id, section_id, rev, page_section_json, base_hash, "
           "pass_kind, models_json, scores_json, summary, accepted, reason, created_at, build_id, chain, "
           "content_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
    if chain is None:
        chain = target.chain
    contentHash = ""
    if section:
        contentHash = sectionHash(section)
    flag = 0
    if accepted:
        flag = 1
    db.execute(sql, (newId(), target.spaceId, target.unitId, target.sectionId, rev, json.dumps(section or {}),
                     baseHash, kind, json.dumps(models or {}), json.dumps(scores or {}), summary[:300], flag,
                     reason[:500], now(), buildId or "", chain, contentHash))
    if kind in passKinds or kind == "restore":
        payload = {"unit": target.unitId, "section": target.sectionId, "kind": kind, "reason": reason[:200],
                   "models": models or {}}
        name = "refine_rejected"
        if accepted:
            name = "refine_accepted"
        db.logEvent(target.spaceId, name, payload)


#bounded history, per chain the first version and the last revisions stay, per pass kind the last rejected attempts
def prune(db, unitId, sectionId, chain):
    sql = ("SELECT id FROM section_revisions WHERE unit_id=? AND section_id=? AND chain=? AND rev IS NOT NULL "
           "ORDER BY rev")
    rows = db.all(sql, (unitId, sectionId, chain))
    if len(rows) > keepRevs + 1:
        for row in rows[1:-keepRevs]:
            db.execute("DELETE FROM section_revisions WHERE id=?", (row["id"],))
    sql = ("SELECT id FROM section_revisions WHERE unit_id=? AND section_id=? AND pass_kind=? AND "
           "rev IS NULL AND accepted=0 ORDER BY created_at DESC LIMIT -1 OFFSET ?")
    for kind in passKinds:
        for row in db.all(sql, (unitId, sectionId, kind, keepRejected)):
            db.execute("DELETE FROM section_revisions WHERE id=?", (row["id"],))


#a section as the student may see it, answer material stays on the server
def publicSection(section):
    section = copy.deepcopy(section)
    for step in section.get("steps") or []:
        step.pop("key_ideas", None)
    for key in ("chain", "claim"):
        section.pop(key, None)
    return section


#the section of a page by id, None when there is none
def findSection(page, sectionId):
    for section in page.get("sections") or []:
        if section["id"] == sectionId:
            return section
    return None


#the position of a section in a page, None when there is none
def sectionIndex(page, sectionId):
    sections = page.get("sections") or []
    for i in range(len(sections)):
        if sections[i]["id"] == sectionId:
            return i
    return None


#mixin of the service, the versions of a section and going back to one
class Revisions:

    #the unit row, the errors are the ones of the modules area so the api answers 404 and 409 as before
    def unitRow(self, unitId):
        moduleError, notFound, conflict = bridge.moduleErrors()
        unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
        if not unit:
            raise notFound("Unit not found")
        #404 for an unknown module and 409 for a legacy one
        bridge.moduleService(self.ctx).space(unit["space_id"])
        return unit

    #the revisions of a chain, oldest first
    def chainRows(self, unitId, sectionId, chain):
        sql = ("SELECT * FROM section_revisions WHERE unit_id=? AND section_id=? AND chain=? AND rev IS NOT NULL "
               "ORDER BY rev")
        return self.db.all(sql, (unitId, sectionId, chain))

    #per section of the unit the current revision and how many versions its chain has, viewing is the section on
    #the screen of the student, the improver leaves it alone meanwhile
    def unitRevisions(self, unitId, viewing=None):
        unit = self.unitRow(unitId)
        scheduler = getattr(self.ctx, "scheduler", None)
        if viewing and scheduler is not None:
            scheduler.view(unitId, viewing)
        page = readJson(unit["page_json"], None) or {}
        sql = ("SELECT section_id, chain, COUNT(*) AS n FROM section_revisions WHERE unit_id=? AND rev IS NOT NULL "
               "GROUP BY section_id, chain")
        counts = {}
        for row in self.db.all(sql, (unitId,)):
            counts[(row["section_id"], row["chain"])] = row["n"]
        out = {}
        for section in page.get("sections") or []:
            revision = section.get("revision")
            if revision:
                versions = counts.get((section["id"], section.get("chain", "")), 0)
                out[section["id"]] = {**revision, "versions": versions}
        return {"unit_id": unitId, "sections": out}

    #the versions of the current chain of a section, a rewrite starts a new chain
    def revisions(self, unitId, sectionId):
        unit = self.unitRow(unitId)
        moduleError, notFound, conflict = bridge.moduleErrors()
        page = readJson(unit["page_json"], None) or {}
        current = findSection(page, sectionId)
        if current is None:
            raise notFound("Section not found")
        currentHash = sectionHash(current)
        chain = current.get("chain", "")
        sql = ("SELECT pass_kind, chain, created_at FROM section_revisions WHERE unit_id=? AND section_id=? "
               "AND pass_kind IN ('restore', 'allow')")
        hist = self.db.all(sql, (unitId, sectionId))
        revs = []
        for row in self.chainRows(unitId, sectionId, chain):
            section = readJson(row["page_section_json"], {})
            scores = {}
            for key, value in readJson(row["scores_json"], {}).items():
                if key != "problems":
                    scores[key] = value
            revs.append({"rev": row["rev"], "kind": row["pass_kind"],
                         "label": passLabel.get(row["pass_kind"], row["pass_kind"]), "summary": row["summary"],
                         "models": readJson(row["models_json"], {}), "scores": scores,
                         "created_at": row["created_at"], "current": sectionHash(section) == currentHash,
                         "section": publicSection(section)})
        return {"unit_id": unitId, "section_id": sectionId, "current_rev": (current.get("revision") or {}).get("rev"),
                "kept_by_student": studentKept(hist, chain), "revisions": revs}

    #go back to an earlier version, a new revision is written that is a copy of it
    async def restore(self, unitId, sectionId, rev):
        moduleError, notFound, conflict = bridge.moduleErrors()
        self.unitRow(unitId)
        sql = "SELECT * FROM section_revisions WHERE unit_id=? AND section_id=? AND rev=?"
        row = self.db.one(sql, (unitId, sectionId, rev))
        if not row:
            raise notFound("Revision not found")
        async with unitLock(unitId):
            return self.restoreLocked(unitId, sectionId, rev, row)

    #the restore itself, called under the unit lock
    def restoreLocked(self, unitId, sectionId, rev, row):
        moduleError, notFound, conflict = bridge.moduleErrors()
        unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
        if not unit or unit["status"] != "ready":
            raise conflict("This unit is being written right now. Try again when it's ready.")
        page = readJson(unit["page_json"], None) or {}
        index = sectionIndex(page, sectionId)
        if index is None:
            raise notFound("Section not found")
        current = page["sections"][index]
        if current.get("status") != "ready":
            raise conflict("That section is being rewritten right now.")
        chain = current.get("chain", "")
        otherBuild = row["build_id"] and page.get("build_id") and row["build_id"] != page["build_id"]
        if row["chain"] != chain or otherBuild:
            raise conflict("That version belongs to an earlier version of this section (it was written again "
                           "since), so it can't be brought back.")
        section = readJson(row["page_section_json"], {})
        if sectionHash(section) == sectionHash(current):
            return {"ok": True, "rev": (current.get("revision") or {}).get("rev"), "changed": False}
        others = set()
        for other in page["sections"]:
            if other["id"] != sectionId:
                for step in other.get("steps") or []:
                    others.add(step["id"])
        for step in section.get("steps") or []:
            if step.get("id") in others:
                raise conflict("That version can't be brought back: its steps now belong to another section.")
        top = self.db.one("SELECT MAX(rev) AS r FROM section_revisions WHERE unit_id=? AND section_id=?",
                          (unitId, sectionId))
        newRev = (top["r"] or 0) + 1
        moment = now()
        clean = {}
        for key in section:
            if key not in ("revision", "improved_at", "claim"):
                clean[key] = section[key]
        clean["status"] = "ready"
        clean["chain"] = chain
        clean["revision"] = {"rev": newRev, "kind": "restore", "label": passLabel["restore"],
                             "summary": f"Back to version {rev}", "at": moment, "by": "student", "restored_from": rev}
        page["sections"][index] = clean
        #the newer version step ids stay used
        page["next_step"] = nextStepId(self.db, page, unitId)
        bridge.validatePage(page)
        target = Target(unitId, unit["space_id"], sectionId, "", "restore", chain=chain)
        record(self.db, target, "restore", True, f"the student went back to version {rev}", section=clean,
               baseHash=sectionHash(current), rev=newRev, summary=f"Back to version {rev}",
               buildId=page.get("build_id") or "")
        self.db.execute("UPDATE units SET page_json=?, updated_at=? WHERE id=?", (json.dumps(page), moment, unitId))
        prune(self.db, unitId, sectionId, chain)
        return {"ok": True, "rev": newRev, "changed": True}

    #the student lets the improver work on a section they had restored
    def allowImprove(self, unitId, sectionId):
        moduleError, notFound, conflict = bridge.moduleErrors()
        unit = self.unitRow(unitId)
        page = readJson(unit["page_json"], None) or {}
        current = findSection(page, sectionId)
        if current is None:
            raise notFound("Section not found")
        target = Target(unitId, unit["space_id"], sectionId, "", "allow", chain=current.get("chain", ""))
        record(self.db, target, "allow", True, "the student asked for improvements again")
        return {"ok": True}

    #the latest accepted improvements and restores of a module
    def improvements(self, moduleId, limit=30):
        bridge.moduleService(self.ctx).space(moduleId)
        sql = ("SELECT r.*, u.title AS unit_title, u.page_json FROM section_revisions r JOIN units u ON "
               "u.id = r.unit_id WHERE r.space_id=? AND r.pass_kind IN ('explain','design','checks','code',"
               "'restore') ORDER BY r.created_at DESC LIMIT ?")
        out = []
        for row in self.db.all(sql, (moduleId, max(1, min(100, limit)))):
            page = readJson(row["page_json"], {}) or {}
            section = findSection(page, row["section_id"]) or {}
            scores = readJson(row["scores_json"], {})
            shown = {}
            for key in ("old", "new"):
                if key in scores:
                    shown[key] = scores[key]
            out.append({"unit_id": row["unit_id"], "unit_title": row["unit_title"], "section_id": row["section_id"],
                        "heading": section.get("heading") or section.get("nav") or row["section_id"],
                        "kind": row["pass_kind"], "label": passLabel.get(row["pass_kind"], row["pass_kind"]),
                        "accepted": bool(row["accepted"]), "reason": row["reason"], "summary": row["summary"],
                        "rev": row["rev"], "models": readJson(row["models_json"], {}), "scores": shown,
                        "created_at": row["created_at"]})
        return {"module_id": moduleId, "items": out}
