#a new module, its request and files, the blueprint job and the units, goals and concepts it stores
import datetime
import inspect
import json
import logging

from ..ai.blueprint_checks import checkBlueprint
from ..ai.blueprint_checks import isFillerMisconception
from ..ai.errors import AIUnavailable
from ..ai.module_drafts import moduleBlueprintSchema
from ..ai.module_prompts import blueprintMessages
from ..ai.planner import planBuild
from ..ai.planner import readHardware
from ..ai.planner import routeModels
from ..ai.planner import trimUnits
from ..ai.planner import unitBudgetText
from ..assistants.prompting import assistantRules
from ..assistants.prompting import withRules
from ..assistants.store import settleAtBlueprint
from ..core.coord import activity
from ..core.ids import newId
from ..core.ids import now
from ..learning.graph import conceptKey
from ..learning.preferences import cleanPreferences
from ..orchestrator.curriculum import Curriculum
from ..orchestrator.curriculum import cleanField
from .common import Conflict
from .common import ModuleError
from .common import NotFound
from .common import cleanLang
from .common import levels
from .common import parseDue
from .common import profileOf
from .common import scoped

log = logging.getLogger("learnanything.modules")


#the blueprint check with what the student and the materials state
class BlueprintCheck:

    def __init__(self, nDocuments, request, evidence, deadline):
        self.nDocuments = nDocuments
        self.request = request
        self.evidence = evidence
        self.deadline = deadline

    def __call__(self, bp):
        return checkBlueprint(bp, self.nDocuments, self.request, self.evidence, self.deadline)


#the build job of one module
class BuildJob:

    def __init__(self, service, spaceId):
        self.service = service
        self.spaceId = spaceId

    async def __call__(self, handle):
        await self.service.build(self.spaceId, handle)


#the preferences of a new module made safe, a ModuleError for one that is not allowed
#the old keys code_language, level and deadline are stored as before and the learning choices beside them
def cleanPrefs(prefs):
    clean, errors = cleanPreferences(prefs or {})
    if errors:
        raise ModuleError(errors[0])
    stored = {}
    for k in clean:
        if k == "codeLanguage":
            stored["code_language"] = clean[k]
        else:
            stored[k] = clean[k]
    return stored


#the concepts of the units planned for the curriculum, each concept once, earlier units are intro
def plannedConcepts(units):
    n = max(1, len(units))
    planned = []
    seen = set()
    for unitId, i, concepts in units:
        for j in range(len(concepts)):
            c = concepts[j]
            if c["key"] in seen:
                continue
            seen.add(c["key"])
            difficulty = "advanced"
            if i < n / 3:
                difficulty = "intro"
            elif i < 2 * n / 3:
                difficulty = "core"
            bloom = "apply"
            if j == 0:
                bloom = "understand"
            planned.append({"key": c["key"], "name": c["name"], "summary": c["summary"], "difficulty": difficulty,
                            "importance": 0.75, "bloom": bloom, "prerequisites": c["prerequisites"],
                            "misconceptions": c["misconceptions"], "sections": [i]})
    return planned


#creating a module and storing its blueprint
class BlueprintBuild:

    #turn a space from before modules into a module, its goal is the request and its documents feed the blueprint
    def convert(self, spaceId):
        sp = self.db.one("SELECT * FROM spaces WHERE id=?", (spaceId,))
        if not sp:
            raise NotFound("Module not found")
        prof = profileOf(sp)
        if prof.get("module"):
            raise Conflict("This is already a module.")
        level = "unknown"
        prefs = {}
        if prof.get("level") in levels:
            level = prof.get("level")
            prefs = {"level": level}
        prof.update({"module": True, "request": (sp["goal"] or sp["title"] or "")[:4000], "prefs": prefs,
                     "level": level, "subtitle": "", "lead": "", "build": {"state": "queued", "error": ""}})
        self.saveProfile(spaceId, prof)
        prof["build"]["job_id"] = self.submitBuild(spaceId)
        self.saveProfile(spaceId, prof)
        return {"id": spaceId, "status": "building"}

    #a new module from a request, preferences and files, the files are read first
    def create(self, request, prefs, files):
        from ..assistants.select import mathsRejection
        from ..assistants.select import mathsRequest
        from ..ingest.extract import UnsupportedFile
        from ..ingest.pipeline import Ingestor
        request = (request or "").strip()[:4000]
        if not request and not files:
            raise ModuleError("Say what you want to learn, or attach some material.")
        clean = cleanPrefs(prefs)
        #MathBuzz only teaches maths, so every new module is a maths one whatever the request says
        clean["subject"] = "maths"
        if request and not mathsRequest(request):
            raise ModuleError(mathsRejection)
        first = request
        if not first:
            names = []
            for name, data in files:
                names.append(name)
            first = ", ".join(names)
        title = cleanField(" ".join(first.split()[:6]), 60) or "New module"
        sid = newId()
        prof = {"module": True, "request": request, "prefs": clean, "level": clean.get("level", "unknown"),
                "subtitle": "", "lead": "", "build": {"state": "queued", "error": ""}}
        self.db.execute("INSERT INTO spaces(id, title, goal, profile_json, created_at, updated_at) "
                        "VALUES (?,?,?,?,?,?)", (sid, title, request[:2000], json.dumps(prof), now(), now()))
        ingestor = Ingestor(self.ctx)
        results = []
        for name, data in files[:20]:
            try:
                item = {"filename": name, "ok": True}
                item.update(ingestor.accept(sid, name, data))
                results.append(item)
            except UnsupportedFile as error:
                results.append({"filename": name, "ok": False, "error": str(error)})
        prof["build"]["job_id"] = self.submitBuild(sid)
        self.saveProfile(sid, prof)
        return {"id": sid, "files": results}

    #the learner answered the questions of a build that needed more context, the answer joins the request
    def provideContext(self, spaceId, text):
        sp = self.space(spaceId)
        prof = profileOf(sp)
        if prof.get("build", {}).get("state") != "needs_context":
            raise Conflict("This module is not waiting for more context.")
        text = (text or "").strip()[:2000]
        if not text:
            raise ModuleError("Write a few words about what you want to learn.")
        prof["request"] = (prof.get("request", "") + "\n" + text)[:4000]
        prof["build"] = {"state": "queued", "error": "", "job_id": self.submitBuild(spaceId)}
        self.saveProfile(spaceId, prof)
        return {"id": spaceId, "status": "building"}

    #build a failed module again, for the Try again button after the local AI was not reachable
    def retryBuild(self, spaceId):
        sp = self.space(spaceId)
        prof = profileOf(sp)
        if prof.get("build", {}).get("state") != "failed":
            raise Conflict("This module has not failed.")
        prof["build"] = {"state": "queued", "error": "", "job_id": self.submitBuild(spaceId)}
        self.saveProfile(spaceId, prof)
        return {"id": spaceId, "status": "building"}

    #queue the blueprint job, the queue runs it after every ingest job already queued
    def submitBuild(self, spaceId):
        return self.ctx.jobs.addJob("module_build", BuildJob(self, spaceId), spaceId=spaceId, refId=spaceId,
                                    message="Waiting for your materials to be read")

    #at start up modules whose blueprint was interrupted or never ran are queued again
    def resumeBuilds(self):
        for sp in self.db.all("SELECT * FROM spaces"):
            prof = profileOf(sp)
            waiting = prof.get("build", {}).get("state") in ("queued", "blueprint")
            if prof.get("module") and waiting and not self.db.one("SELECT 1 FROM units WHERE space_id=? LIMIT 1",
                                                                  (sp["id"],)):
                prof["build"] = {"state": "queued", "error": "", "job_id": self.submitBuild(sp["id"])}
                self.saveProfile(sp["id"], prof)

    #the ready documents of a space with their headings, for the blueprint prompt
    def docDigest(self, spaceId):
        docs = self.db.all("SELECT * FROM documents WHERE space_id=? AND status='ready' ORDER BY created_at",
                           (spaceId,))
        out = []
        for i in range(min(12, len(docs))):
            d = docs[i]
            heads = []
            seen = set()
            for c in self.db.all("SELECT heading, page FROM chunks WHERE document_id=? ORDER BY ordinal", (d["id"],)):
                h = cleanField(c["heading"] or "", 80)
                if h and h not in seen:
                    seen.add(h)
                    heads.append((h, c["page"]))
            out.append({"index": i, "id": d["id"], "filename": d["filename"], "title": d["title"],
                        "pages": d["pages"], "summary": cleanField(d["summary"], 500), "headings": heads[:40]})
        return out

    #ask the model for the blueprint of the module
    async def blueprint(self, prof, sp, docs):
        request = prof.get("request") or sp["goal"] or sp["title"]
        evidence = []
        for d in docs:
            heads = []
            for h, page in d["headings"]:
                heads.append(h)
            evidence.append(f"{d['title']} {d['summary']} " + " ".join(heads))
        check = BlueprintCheck(len(docs), prof.get("request") or sp["goal"] or "", "\n".join(evidence),
                               prof.get("prefs", {}).get("deadline", ""))
        plan = prof.get("plan")
        messages = blueprintMessages(scoped(request, prof.get("prefs", {})), prof.get("prefs", {}), docs,
                                     datetime.date.today().isoformat())
        messages = withRules(messages, assistantRules(self.db, sp["id"], "blueprint"))
        messages[-1].content += unitBudgetText(plan)
        models = routeModels(self.ctx.router, plan, "blueprint", "module")
        bp = await self.ctx.router.askJson("module", moduleBlueprintSchema, messages, check=check, maxTokens=4096,
                                           temperature=0.3, models=models)
        return trimUnits(bp, plan)

    #the pace and chunk the learner profile recommends, None when there is no evidence yet
    def profileHint(self, spaceId):
        if not spaceId:
            return None
        try:
            from ..engagement import learnerProfile
            advice = learnerProfile(self.db, spaceId).get("recommendation") or {}
        except Exception:
            log.warning("learner profile failed for %s", spaceId, exc_info=True)
            return None
        if advice.get("evidence") != "demonstrated":
            return None
        return {"pace": advice.get("pace"), "chunk": advice.get("chunk")}

    #the plan of this build from the learning preferences and this computer, stored with the module
    async def planFor(self, prof, spaceId=None):
        hardware = await readHardware(self.ctx)
        plan = planBuild(prof.get("prefs", {}), hardware, self.profileHint(spaceId))
        prof["plan"] = plan
        return plan

    #research when the learner gave no material, defensive because the research area may not be there
    #returns the questions to ask the learner when there is not enough reliable knowledge, else an empty list
    async def research(self, prof, sp, spaceId):
        try:
            from ..research import gather
        except ImportError:
            return []
        request = prof.get("request") or sp["goal"] or sp["title"]
        try:
            found = gather(self.ctx, spaceId, request, prof.get("prefs", {}))
            if inspect.isawaitable(found):
                found = await found
        except Exception:
            #research must never stop a course from being built from what the model knows
            log.warning("research failed for %s", spaceId, exc_info=True)
            return []
        if not isinstance(found, dict) or found.get("sufficient", True):
            return []
        questions = []
        for q in found.get("questions") or []:
            questions.append(cleanField(str(q), 300))
        return questions or ["Can you tell me a little more about what you want to learn?"]

    #the blueprint job, design the module and place its concepts
    async def build(self, spaceId, handle):
        sp = self.db.one("SELECT * FROM spaces WHERE id=?", (spaceId,))
        if not sp or handle.cancelled():
            return
        prof = profileOf(sp)
        build = dict(prof.get("build", {}))
        build["state"] = "blueprint"
        build["error"] = ""
        prof["build"] = build
        self.saveProfile(spaceId, prof)
        docs = self.docDigest(spaceId)
        if not docs:
            handle.progress(0.1, "Looking for reliable sources")
            questions = await self.research(prof, sp, spaceId)
            if questions:
                prof["build"] = {"state": "needs_context", "error": "", "questions": questions,
                                 "job_id": build.get("job_id", "")}
                self.saveProfile(spaceId, prof)
                handle.progress(1.0, "I need a little more context")
                return
            docs = self.docDigest(spaceId)
        handle.progress(0.2, "Designing your module: units, concepts and goals")
        await self.planFor(prof, spaceId)
        self.saveProfile(spaceId, prof)
        try:
            async with activity.foreground("blueprint"):
                bp = await self.blueprint(prof, sp, docs)
        except AIUnavailable as error:
            prof["build"]["state"] = "failed"
            prof["build"]["error"] = str(error)[:400]
            self.saveProfile(spaceId, prof)
            raise
        if handle.cancelled() or not self.db.one("SELECT 1 FROM spaces WHERE id=?", (spaceId,)):
            return
        handle.progress(0.7, "Placing concepts on your map")
        await self.storeBlueprint(spaceId, bp, docs)
        #the assistant of the module is settled now that its subject and units are known
        try:
            await settleAtBlueprint(self.ctx.router, self.db, spaceId)
        except Exception:
            log.warning("assistant pick failed for %s", spaceId, exc_info=True)
        prof = profileOf(self.db.one("SELECT * FROM spaces WHERE id=?", (spaceId,)))
        prof["build"]["state"] = "units"
        prof["build"]["error"] = ""
        self.saveProfile(spaceId, prof)
        handle.progress(1.0, f"Planned {len(bp['units'])} units")
        self.db.logEvent(spaceId, "module_planned", {"units": len(bp["units"]), "goals": len(bp["goals"])})
        self.kick()

    #store the goals and units of a blueprint and attach its concepts
    async def storeBlueprint(self, spaceId, bp, docs):
        sp = self.db.one("SELECT * FROM spaces WHERE id=?", (spaceId,))
        prof = profileOf(sp)
        prefs = prof.setdefault("prefs", {})
        lang = prefs.get("code_language") or cleanLang(bp["code_language"])
        if lang and lang != "none":
            prefs["code_language"] = lang
        prof["subtitle"] = cleanField(bp["subtitle"], 160)
        prof["lead"] = cleanField(bp["lead"], 600)
        subject = cleanField(bp.get("subject") or "", 60)
        if subject:
            prof["subject"] = subject
        if prof.get("level") not in levels:
            prof["level"] = bp["level"]
        self.db.execute("UPDATE spaces SET title=?, profile_json=?, updated_at=? WHERE id=?",
                        (cleanField(bp["title"], 80) or sp["title"], json.dumps(prof), now(), spaceId))
        goals = list(bp["goals"])
        deadline = prefs.get("deadline", "")
        if not goals:
            title = f"Understand {cleanField(bp['title'], 60)}"
            if deadline:
                title = "Deadline"
            goals = [{"title": title, "kind": "milestone", "description": cleanField(sp["goal"] or bp["lead"], 400),
                      "due": "", "weight": 0}]
            for u in bp["units"]:
                u["goals"] = [0]
        if deadline:
            #the deadline of the student is the due date of the main goal
            goals[0]["due"] = deadline
        goalIds = []
        for g in goals:
            goalIds.append(newId())
        unitIds = []
        for u in bp["units"]:
            unitIds.append(newId())
        row = self.db.one("SELECT COALESCE(MAX(position), 0) AS p FROM units WHERE space_id=?", (spaceId,)) or {}
        base = row["p"] or 0
        for gi in range(len(goals)):
            g = goals[gi]
            linked = []
            for i in range(len(bp["units"])):
                if gi in bp["units"][i]["goals"]:
                    linked.append(unitIds[i])
            self.db.execute("INSERT INTO goals(id, space_id, title, kind, description, weight, due_at, status, "
                            "unit_ids_json, created_at) VALUES (?,?,?,?,?,?,?, 'open', ?, ?)",
                            (goalIds[gi], spaceId, cleanField(g["title"], 120), g["kind"],
                             cleanField(g["description"], 600), g["weight"] or None, parseDue(g["due"]),
                             json.dumps(linked), now()))
        sectionChunks = {}
        attach = []
        for i in range(len(bp["units"])):
            u = bp["units"][i]
            self.storeUnit(spaceId, unitIds[i], base + i + 1, u, docs, goalIds, sectionChunks, i)
            attach.append((unitIds[i], i, u["concepts"]))
        await self.attachConcepts(spaceId, attach, sectionChunks)

    #one unit row of a blueprint with its source pages
    def storeUnit(self, spaceId, unitId, position, u, docs, goalIds, sectionChunks, i):
        refs = []
        docIds = []
        if u["document"] >= 0:
            d = docs[u["document"]]
            refs.append({"document_id": d["id"], "page_start": u["page_start"], "page_end": u["page_end"]})
            docIds.append(d["id"])
            if u["page_start"]:
                rows = self.db.all("SELECT id FROM chunks WHERE document_id=? AND COALESCE(page, 0) BETWEEN ? AND ? "
                                   "ORDER BY ordinal LIMIT 6", (d["id"], u["page_start"],
                                                                u["page_end"] or u["page_start"]))
            else:
                rows = self.db.all("SELECT id FROM chunks WHERE document_id=? ORDER BY ordinal LIMIT 6", (d["id"],))
            chunkIds = []
            for r in rows:
                chunkIds.append(r["id"])
            sectionChunks[i] = chunkIds
        unitGoals = []
        for g in u["goals"]:
            unitGoals.append(goalIds[g])
        self.db.execute(
            "INSERT INTO units(id, space_id, position, title, short, kind, summary, status, goal_ids_json, "
            "document_ids_json, source_refs_json, created_at, updated_at) VALUES (?,?,?,?,?,?,?, 'planned', ?,?,?,?,?)",
            (unitId, spaceId, position, cleanField(u["title"], 120), cleanField(u["short"], 32), u["kind"],
             cleanField(u["summary"], 400), json.dumps(unitGoals), json.dumps(docIds), json.dumps(refs), now(), now()))

    #merge the concepts of units into the concept graph in batches of twenty, each concept in the first unit with it
    async def attachConcepts(self, spaceId, units, sectionChunks=None):
        planned = plannedConcepts(units)
        curriculum = Curriculum(self.ctx)
        keyMap = {}
        for k in range(0, len(planned), 20):
            await curriculum.merge(spaceId, {"concepts": planned[k:k + 20]}, "module", sectionChunks)
            keyMap.update(curriculum.lastKeyMap)
        for r in self.db.all("SELECT id, key FROM concepts WHERE space_id=? AND status='active'", (spaceId,)):
            keyMap.setdefault(r["key"], r["id"])
        for unitId, i, concepts in units:
            ids = []
            for c in concepts:
                if c["key"] in keyMap and keyMap[c["key"]] not in ids:
                    ids.append(keyMap[c["key"]])
            self.db.execute("UPDATE units SET concept_ids_json=?, updated_at=? WHERE id=?",
                            (json.dumps(ids), now(), unitId))
            for cid in ids:
                self.db.execute("UPDATE concepts SET unit_id=? WHERE id=? AND unit_id IS NULL", (unitId, cid))

    #concepts for a unit the creator adds, cleaned like the blueprint
    def newUnitConcepts(self, plan, title):
        concepts = plan["concepts"][:4]
        if not concepts:
            concepts = [{"key": conceptKey(title), "name": title,
                         "summary": cleanField(plan["summary"], 300) or f"What {title} is and how to use it.",
                         "prerequisites": [], "misconceptions": []}]
        for c in concepts:
            c["key"] = conceptKey(c["key"] or c["name"])
            prerequisites = []
            for p in c["prerequisites"]:
                prerequisites.append(conceptKey(p))
            c["prerequisites"] = prerequisites
            kept = []
            for m in c["misconceptions"]:
                if not isFillerMisconception(m, c["name"], c["summary"]):
                    kept.append(m)
            c["misconceptions"] = kept[:3]
        return concepts
