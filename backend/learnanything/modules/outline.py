#the outline of a unit, its context, sources and sections, published at once as a page of planned sections
import asyncio
import json
import logging
import secrets

from ..orchestration.graph import CourseGraph
from ..ai.errors import AIUnavailable
from ..ai.errors import runtimeDown
from ..ai.fence import fence
from ..ai.module_checks import fixOutline
from ..ai.module_checks import outlineOverlaps
from ..ai.module_drafts import teachingKinds
from ..ai.module_drafts import unitOutlineSchema
from ..ai.module_prompts import outlineMessages
from ..ai.planner import applyOutlineBudget
from ..ai.planner import outlineBudgetText
from ..ai.planner import routeModels
from .grounding import syncKnowledge
from ..core.coord import activity
from ..core.coord import nextStepId
from ..core.coord import unitLock
from ..core.ids import now
from ..core.text import loadJson
from ..orchestrator.curriculum import cleanField
from ..orchestrator.learner import Learner
from . import common
from .common import cleanLang
from .common import hasContent
from .common import profileOf
from .common import scoped
from .page import PageBuilder
from .page import checkPage
from ..assistants.prompting import assistantRules
from ..assistants.prompting import withRules

log = logging.getLogger("learnanything.modules")
#seconds a later unit waits before it looks again at the first unit
holdSeconds = 1.0


#the outline check, one repair round when a section teaches the concept of another unit
class OutlineCheck:

    def __init__(self, lang, keys, others, own):
        self.lang = lang
        self.keys = keys
        self.others = others
        self.own = own
        self.repaired = False

    def __call__(self, o):
        problems = fixOutline(o, self.lang, self.keys)
        if problems:
            return problems
        notes = outlineOverlaps(o, self.others, self.own)
        if notes and not self.repaired:
            self.repaired = True
            return ["these sections teach another unit's concept: " + "; ".join(notes[:4])]
        return []


#the part of the unit generator that plans a unit
class OutlineWriter:

    #the module, the concepts of the unit and its code language
    def context(self, unit):
        sp = self.db.one("SELECT * FROM spaces WHERE id=?", (unit["space_id"],))
        prof = profileOf(sp)
        goals = []
        for g in self.db.all("SELECT title FROM goals WHERE space_id=? AND id IN (SELECT value FROM json_each(?))",
                             (unit["space_id"], unit["goal_ids_json"])):
            goals.append(g["title"])
        module = {"title": sp["title"], "level": prof.get("level", "unknown"),
                  "goal": scoped(prof.get("request") or sp["goal"], prof.get("prefs")), "goals": goals,
                  "other_units": self.otherUnits(unit),
                  "plan": prof.get("plan")}
        learner = Learner(self.db)
        concepts = []
        for cid in loadJson(unit["concept_ids_json"], []):
            c = self.db.one("SELECT id, key, name, summary FROM concepts WHERE id=?", (cid,))
            if c:
                entry = dict(c)
                entry["misconceptions"] = learner.misconceptionsFor(cid)[:3]
                concepts.append(entry)
        lang = cleanLang(prof.get("prefs", {}).get("code_language", ""))
        if lang == "none":
            lang = ""
        return module, concepts, lang

    #the other units of the module and the names of their concepts, the outline must not teach them
    def otherUnits(self, unit):
        out = []
        for u in self.db.all("SELECT id, position, title, concept_ids_json FROM units WHERE space_id=? AND id<>? "
                             "ORDER BY position", (unit["space_id"], unit["id"])):
            ids = []
            for c in loadJson(u["concept_ids_json"], []):
                if isinstance(c, str):
                    ids.append(c)
            ids = ids[:8]
            names = []
            if ids:
                marks = ",".join("?" * len(ids))
                for r in self.db.all(f"SELECT name FROM concepts WHERE id IN ({marks})", tuple(ids)):
                    names.append(r["name"])
            out.append({"position": u["position"], "title": u["title"], "concepts": names})
        return out

    #the source documents of a unit with their page ranges
    def docs(self, unit):
        out = {}
        for r in loadJson(unit["source_refs_json"], []):
            d = self.db.one("SELECT id, filename, title FROM documents WHERE id=?", (r["document_id"],))
            if d:
                entry = dict(d)
                entry.update(r)
                out[d["id"]] = entry
        return out

    #the headings and pages of the sources of a unit, fenced
    def sourceOverview(self, unit):
        lines = []
        for d in self.docs(unit).values():
            a = d.get("page_start") or 0
            b = d.get("page_end") or 0
            rows = self.db.all("SELECT heading, page FROM chunks WHERE document_id=? AND (? = 0 OR COALESCE(page, 0) "
                               "BETWEEN ? AND ?) ORDER BY ordinal LIMIT 80", (d["id"], a, a, b or a))
            seen = []
            for r in rows:
                h = cleanField(r["heading"] or "", 80)
                if h and (h, r["page"]) not in seen:
                    seen.append((h, r["page"]))
            heads = []
            for h, p in seen[:30]:
                if p:
                    heads.append(f"{h} (p. {p})")
                else:
                    heads.append(h)
            pages = ""
            if a:
                pages = f" pages {a}-{b}"
            lines.append(f"{d['filename']}{pages}: " + "; ".join(heads))
        if not lines:
            return ""
        return fence("\n".join(lines)[:3000], "SOURCES")[0]

    #write the outline, a section still teaching another unit after the repair is dropped while two remain
    async def outline(self, unit, module, concepts, lang, vlog=None):
        keys = []
        own = []
        for c in concepts:
            keys.append(c["key"])
            own.append(c["name"])
        others = module.get("other_units") or []
        messages = outlineMessages(module, unit, concepts, self.sourceOverview(unit), unit["instructions"], lang)
        rules = assistantRules(self.db, unit["space_id"], "outline", concepts=own)
        messages = withRules(messages, rules)
        plan = module.get("plan")
        messages[-1].content += outlineBudgetText(plan)
        models = routeModels(self.ctx.router, plan, "outline", "module")
        o = await self.ctx.router.askJson("module", unitOutlineSchema, messages,
                                          check=OutlineCheck(lang, keys, others, own), maxTokens=2048, temperature=0.3,
                                          models=models)
        if not outlineOverlaps(o, others, own):
            return applyOutlineBudget(o, plan)
        for s in list(o["sections"]):
            if s["kind"] not in ("teach", "toolkit"):
                continue
            if not outlineOverlaps({"sections": [s]}, others, own):
                continue
            teaching = 0
            for x in o["sections"]:
                if x["kind"] in teachingKinds:
                    teaching += 1
            if teaching > 2:
                o["sections"].remove(s)
                if vlog is not None:
                    vlog.append(f"outline: dropped section {s['nav']!r}: another unit teaches it")
        return applyOutlineBudget(o, plan)

    #a later unit waits for its outline until the first section of the first unit is written, so the learner can
    #start at once, only modules planned with a first section to reach early wait and a requested unit never does
    def holdForFirst(self, unit, plan):
        if not plan or not plan.get("firstReady") or unit.get("requested_at"):
            return False
        first = self.db.one("SELECT id, status, page_json FROM units WHERE space_id=? ORDER BY position LIMIT 1",
                            (unit["space_id"],))
        if not first or first["id"] == unit["id"] or first["status"] != "outlined":
            return False
        waiting = False
        for sec in (loadJson(first["page_json"], None) or {}).get("sections") or []:
            if hasContent(sec):
                return False
            if sec.get("kind") in teachingKinds and sec.get("status") in common.openStatuses:
                waiting = True
        return waiting

    #write the outline of a unit and publish it at once as a page of planned sections
    async def outlineUnit(self, unitId):
        unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
        if not unit or unit["status"] != "planned":
            return
        if not self.db.one("SELECT 1 FROM spaces WHERE id=?", (unit["space_id"],)):
            return
        module, concepts, lang = self.context(unit)
        if self.holdForFirst(unit, module.get("plan")):
            self.db.execute("UPDATE units SET retry_at=?, updated_at=? WHERE id=? AND status='planned'",
                            (now() + holdSeconds, now(), unitId))
            return
        vlog = []
        try:
            async with activity.foreground("outline"):
                outline = await self.outline(unit, module, concepts, lang, vlog)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            #one unit plan failing never stops the others
            if not isinstance(error, AIUnavailable):
                log.exception("outline of unit %s failed", unitId)
            await self.outlineFailed(unitId, error)
            return
        async with unitLock(unitId):
            unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
            if not unit or unit["status"] != "planned":
                return
            #new step ids continue after every id this unit ever used, so old ratings never attach to new steps
            builder = PageBuilder(self.ctx, unit, concepts, vlog)
            page = builder.skeleton(outline)
            page["next_step"] = nextStepId(self.db, loadJson(unit["page_json"], None), unitId)
            page["build_id"] = secrets.token_hex(6)
            self.db.execute("UPDATE units SET status='outlined', outline_json=?, page_json=?, progress=0, error=NULL, "
                            "pending_sections_json='[]', retry_at=NULL, fails=0, updated_at=? WHERE id=?",
                            (json.dumps(outline), json.dumps(page), now(), unitId))
        self.db.logEvent(unit["space_id"], "unit_outlined", {"unit": unitId, "position": unit["position"],
                                                             "sections": len(outline["sections"])})
        self.db.execute("UPDATE spaces SET updated_at=? WHERE id=?", (now(), unit["space_id"]))
        CourseGraph(self.db, unit["space_id"]).plan(unitId, outline["sections"])
        #planned sections get knowledge nodes early so sources can attach to them
        syncKnowledge(self.db, unit["space_id"])

    #an outline that could not be written, an outage or a few bad tries wait and retry
    #after maxBad real failures a rewrite falls back to its previous page and a unit with no page fails
    async def outlineFailed(self, unitId, error):
        down = runtimeDown(error)
        message = f"The page plan couldn't be written: {error}"[:500]
        async with unitLock(unitId):
            unit = self.db.one("SELECT * FROM units WHERE id=?", (unitId,))
            if not unit or unit["status"] != "planned":
                return
            fails = int(unit.get("fails") or 0)
            if not down:
                fails += 1
            if down or fails < common.maxBad:
                n = fails
                base = common.retryBadS
                if down:
                    n = int(unit.get("fails") or 0) + 1
                    base = common.retryUnavailableS
                self.db.execute("UPDATE units SET retry_at=?, fails=?, updated_at=? WHERE id=? AND status='planned'",
                                (now() + common.retryDelay(base, n), fails, now(), unitId))
                return
            page = loadJson(unit["page_json"], None)
            status = "failed"
            err = message
            if page and page.get("sections"):
                status = self.previousStatus(page)
                if status != "failed":
                    err = "The rewrite couldn't be planned, so the previous version is kept: " + str(error)[:300]
            stored = unit["page_json"]
            if page:
                stored = json.dumps(page)
            self.db.execute("UPDATE units SET status=?, error=?, page_json=?, instructions='', retry_at=NULL, fails=0, "
                            "updated_at=? WHERE id=?", (status, err, stored, now(), unitId))

    #the state the previous page of a unit is in, with no section left writing
    def previousStatus(self, page):
        for sec in page["sections"]:
            if sec.get("status") in ("writing", "generating"):
                sec["status"] = "planned"
                if hasContent(sec):
                    sec["status"] = "ready"
                sec.pop("claim", None)
                sec.pop("started_at", None)
        isOpen = False
        ready = False
        for x in page["sections"]:
            if x.get("status") in ("planned", "writing"):
                isOpen = True
            if x.get("kind") in teachingKinds and x.get("status", "ready") == "ready":
                ready = True
        if isOpen and page.get("build_id"):
            return "outlined"
        if ready:
            try:
                checkPage(page)
                return "ready"
            except ValueError:
                return "failed"
        return "failed"
