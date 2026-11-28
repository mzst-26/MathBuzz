#what the student does on a unit page, rewrites, write now, ratings, check my explanation and studied
import json
import secrets

from ..core.coord import activity
from ..core.coord import nextStepId
from ..core.coord import unitLock
from ..core.ids import newId
from ..core.ids import now
from ..core.text import loadJson
from ..orchestrator import explain_check as xc
from ..orchestrator import explain_tiny as tiny
from .grounding import recordEvent
from .common import BadInput
from .common import Conflict
from .common import profileOf
from .common import NotFound
from .common import findStep
from .common import idPattern
from .common import retryKeys
from .common import sectionOf
from .common import stepText
from .queue import sectionQueue
from ..tutor.memstore import MemoryStore

#the share of steps that must be rated before a unit counts as studied
minRated = 80

#the result fields of a model check, empty when the model was not available
checkFields = ("right", "missing", "tip")


#the student actions of the module service
class StudentActions:

    #rewrite one section, it joins the front of the queue and stays visible until replaced, or the whole unit
    async def regenerate(self, unitId, instructions="", sectionId=None):
        u = self.unit(unitId)
        if profileOf(self.space(u["space_id"])).get("builtin"):
            raise Conflict("This built-in module is never rewritten.")
        instructions = (instructions or "").strip()[:2000]
        if sectionId:
            await self.requestSection(u, sectionId, instructions=instructions, rewrite=True)
        else:
            self.db.execute("UPDATE units SET status='planned', progress=0, error=NULL, instructions=?, "
                            "requested_at=?, pending_sections_json='[]', retry_at=NULL, fails=0, updated_at=? WHERE "
                            "id=?", (instructions, now(), now(), unitId))
        self.db.logEvent(u["space_id"], "unit_regenerate", {"unit": unitId, "section": sectionId})
        self.kick()
        return {"ok": True}

    #put a section at the front of the queue, a written one only for a rewrite, else a conflict
    async def requestSection(self, u, sectionId, instructions="", rewrite=False):
        if not idPattern.match(sectionId or ""):
            raise NotFound("Section not found")
        async with unitLock(u["id"]):
            u = self.unit(u["id"])
            page = loadJson(u["page_json"], None)
            if not page or u["status"] == "planned":
                raise Conflict("This unit's sections haven't been planned yet. They appear in a moment.")
            sec = sectionOf(page, sectionId)
            if sec is None:
                raise NotFound("Section not found")
            status = sec.get("status") or "ready"
            if status == "writing":
                if rewrite:
                    raise Conflict("That section is being written right now.")
                raise Conflict("writing")
            if status == "ready" and not rewrite:
                raise Conflict("This section is already written.")
            sec["status"] = "planned"
            sec["requested_at"] = now()
            #the student asked, so try now with a fresh count
            for k in retryKeys + ("error",):
                sec.pop(k, None)
            if instructions:
                sec["instructions"] = instructions
            if "build_id" not in page:
                #a page from before section by section building
                page["build_id"] = secrets.token_hex(6)
                page["next_step"] = nextStepId(self.db, page, u["id"])
            unitStatus = u["status"]
            if unitStatus == "failed":
                unitStatus = "outlined"
            self.db.execute("UPDATE units SET page_json=?, status=?, updated_at=? WHERE id=?",
                            (json.dumps(page), unitStatus, now(), u["id"]))
        return sec

    #write this now, a planned or failed section moves to the front of the queue
    async def writeNow(self, unitId, sectionId):
        u = self.unit(unitId)
        self.space(u["space_id"])
        try:
            await self.requestSection(u, sectionId)
        except Conflict as error:
            if error.message != "writing":
                raise
            return {"ok": True, "status": "writing", "queue_position": 0}
        self.db.logEvent(u["space_id"], "section_write_now", {"unit": unitId, "section": sectionId})
        self.kick()
        position = None
        for it in self.queue():
            if it["unit_id"] == unitId and it["section_id"] == sectionId:
                position = it["position"]
                break
        return {"ok": True, "status": "planned", "queue_position": position}

    #the section queue of every module
    def queue(self):
        if self.ctx.scheduler is not None:
            return self.ctx.scheduler.queue()
        return sectionQueue(self.db)

    #the part of the queue of one module, positions count every section ahead in every module
    def queueView(self, spaceId):
        self.space(spaceId)
        out = []
        for it in self.queue():
            if it["space_id"] == spaceId:
                out.append({"unit_id": it["unit_id"], "section_id": it["section_id"], "heading": it["heading"],
                            "nav": it["nav"], "kind": it["kind"], "unit_position": it["unit_position"],
                            "status": it["status"], "position": it["position"]})
        return out

    #the unit, section and step of a step id
    def step(self, unitId, stepId):
        u = self.unit(unitId)
        sec, st = findStep(loadJson(u["page_json"], None), stepId)
        if st is None:
            raise NotFound("Step not found")
        return u, sec, st

    #got it, shaky or lost on a step
    def rate(self, unitId, stepId, rating):
        u, sec, st = self.step(unitId, stepId)
        activity.touch("rating")
        self.db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, created_at) "
                        "VALUES (?,?,?,?, 'rating', ?, ?)", (newId(), u["space_id"], unitId, stepId, rating, now()))
        cid = st.get("concept_id")
        if cid and rating == "got" and self.db.one("SELECT 1 FROM concepts WHERE id=?", (cid,)):
            self.learner.expose(cid, u["space_id"])
        self.db.logEvent(u["space_id"], "step_rated", {"unit": unitId, "step": stepId, "rating": rating})
        return {"ok": True}

    #the step as the student sees it when the page still shows an earlier version of its section
    #rev is the revision on screen, minus one is the version without revision metadata
    def heldStep(self, unitId, sec, stepId, rev):
        current = (sec.get("revision") or {}).get("rev")
        if current is None:
            current = -1
        if rev is None or rev == current:
            return None
        chain = sec.get("chain", "")
        if rev == -1:
            row = self.db.one("SELECT page_section_json FROM section_revisions WHERE unit_id=? AND section_id=? AND "
                              "chain=? AND rev IS NOT NULL ORDER BY rev LIMIT 1", (unitId, sec["id"], chain))
        else:
            row = self.db.one("SELECT page_section_json FROM section_revisions WHERE unit_id=? AND section_id=? AND "
                              "chain=? AND rev=?", (unitId, sec["id"], chain, rev))
        old = {}
        if row:
            old = loadJson(row["page_section_json"], {})
        for x in old.get("steps") or []:
            if x.get("id") == stepId:
                return x
        return None

    #one of three hint levels for an explanation, from a nudge to almost the answer, by the light model
    async def explainHint(self, unitId, stepId, text, level, rev=None):
        u, sec, st = self.step(unitId, stepId)
        st = self.heldStep(unitId, sec, stepId, rev) or st
        body = stepText(st)
        ideas = []
        for k in st.get("key_ideas") or []:
            idea = xc.ideaFromPhrase(k)
            if idea:
                ideas.append(idea)
        if not ideas:
            ideas = xc.deriveIdeas(st.get("title", ""), body)
        missing = list(xc.scoreIdeas(ideas, text.strip()[:4000]).missing)
        return await tiny.explainHint(self.ctx.router, st.get("title", ""), body, text.strip()[:4000], missing, level)

    #check my explanation, key ideas and two model readings reconciled, stored as a step event
    async def explain(self, unitId, stepId, text, rev=None):
        u, sec, st = self.step(unitId, stepId)
        activity.touch("explain")
        st = self.heldStep(unitId, sec, stepId, rev) or st
        text = text.strip()[:4000]
        words = xc.contentWordCount(text)
        if words < xc.minWords:
            #not an attempt, no model call, nothing stored and no learning signal
            raise BadInput("Write a sentence or two in your own words first: what the step says, and why it is true.")
        body = stepText(st)
        ideas = []
        for k in st.get("key_ideas") or []:
            idea = xc.ideaFromPhrase(k)
            if idea:
                ideas.append(idea)
        if not ideas:
            ideas = xc.deriveIdeas(st.get("title", ""), body)
        score = xc.scoreIdeas(ideas, text)
        keyVerdict = xc.keyVerdict(score)
        #rules first, the tiny model only judges what rules cannot, a slow model saves the answer for later
        samples = []
        decided = tiny.precheck(st.get("title", ""), body, text, score)
        if decided:
            samples.append(decided)
        else:
            messages = tiny.tinyMessages(st.get("title", ""), body, text, score)
            try:
                reading = await tiny.tinyReading(self.ctx.router, messages)
            except tiny.ExplainTimeout:
                return self.explainPending(u, unitId, stepId, text)
            if reading:
                samples.append(reading)
        result = self.explainResult(u, st, text, words, score, keyVerdict, samples)
        checkId = newId()
        self.db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, text, verdict, "
                        "created_at) VALUES (?,?,?,?, 'explain', ?, ?, ?, ?)",
                        (checkId, u["space_id"], unitId, stepId, json.dumps(result), text, result["verdict"], now()))
        self.db.logEvent(u["space_id"], "explain_check", {"unit": unitId, "step": stepId, "verdict": result["verdict"],
                                                          "unsure": result["tutor_unsure"],
                                                          "model": result["model_verdict"], "keys": keyVerdict})
        result["check_id"] = checkId
        return result

    #the model was too slow, the answer is saved without a verdict and nothing counts against the student
    def explainPending(self, u, unitId, stepId, text):
        result = {"ok": True, "verdict": None, "check_pending": True,
                  "feedback": "Saved. The checker took too long this time. Submit again later to get it checked."}
        self.db.execute("DELETE FROM step_events WHERE unit_id=? AND step_id=? AND kind='explain_pending'",
                        (unitId, stepId))
        self.db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, text, verdict, "
                        "created_at) VALUES (?,?,?,?, 'explain_pending', ?, ?, '', ?)",
                        (newId(), u["space_id"], unitId, stepId, json.dumps(result), text, now()))
        self.db.logEvent(u["space_id"], "explain_pending", {"unit": unitId, "step": stepId})
        return result

    #the stored result of a check, missing ideas named only after a real attempt that found one, or a second one
    def explainResult(self, u, st, text, words, score, keyVerdict, samples):
        check = None
        if samples:
            check = samples[0]
        if check is not None:
            modelVerdict = xc.modelVerdict(check)
            spread = set()
            for c in samples:
                spread.add(xc.modelVerdict(c))
            unsure, reason = xc.reconcile(check, score)
            if not unsure and "correct" in spread and "not_yet" in spread:
                unsure = True
                reason = "two readings of your explanation by the checker disagreed"
            verdict = modelVerdict
            uncertain = unsure
        else:
            modelVerdict = None
            unsure = False
            reason = ""
            verdict = keyVerdict or "not_yet"
            uncertain = True
        real = words >= xc.realWords
        earlierReal = False
        if real:
            for r in self.db.all("SELECT value FROM step_events WHERE unit_id=? AND step_id=? AND kind='explain'",
                                 (u["id"], st["id"])):
                if loadJson(r["value"], {}).get("real_attempt"):
                    earlierReal = True
        reveal = real and (bool(score.found) or earlierReal)
        wrong = ""
        if check:
            wrong = check["wrong"]
        recorded = self.recordMisconception(u, st, wrong, unsure, verdict, samples)
        missing = []
        if reveal:
            missing = score.missing
        result = {"ok": True, "verdict": verdict, "feedback": xc.composeFeedback(check, score, unsure, reason),
                  "key_ideas_found": score.found, "key_ideas_missing": missing,
                  "key_ideas_missing_count": len(score.missing), "key_ideas_hidden": bool(score.missing) and not reveal,
                  "real_attempt": real, "key_ideas_total": score.total, "uncertain": bool(uncertain)}
        for name in checkFields:
            result[name] = ""
            if check:
                result[name] = check[name]
        result["wrong"] = wrong
        result["offtopic"] = bool(check and check["offtopic"])
        result["tutor_unsure"] = unsure
        result["unsure_reason"] = reason
        result["model_verdict"] = modelVerdict
        result["key_verdict"] = keyVerdict
        result["misconception_recorded"] = recorded
        return result

    #a stated misconception goes to the misconception memory when every reading agrees and the tutor is sure
    def recordMisconception(self, u, st, wrong, unsure, verdict, samples):
        cid = st.get("concept_id")
        if not wrong or unsure or verdict == "correct":
            return False
        for c in samples:
            if not c["wrong"]:
                return False
        #the tutor remembers the wrong idea so it can come back to it later
        memory = MemoryStore(self.db)
        memory.add(u["space_id"], {"kind": "misconception", "text": wrong, "source": "check", "page": u["id"],
                                   "step": st.get("id") or ""})
        if not cid:
            return False
        if not self.db.one("SELECT 1 FROM concepts WHERE id=?", (cid,)):
            return False
        self.learner.addMisconception(u["space_id"], cid, wrong, "explain it back")
        return True

    #thumbs up or down on a check, the latest wins, not a learning signal
    def checkFeedback(self, checkId, value):
        if not idPattern.match(checkId or ""):
            raise NotFound("Check not found")
        e = self.db.one("SELECT * FROM step_events WHERE id=? AND kind='explain'", (checkId,))
        if not e:
            raise NotFound("Check not found")
        u = self.db.one("SELECT id, space_id FROM units WHERE id=?", (e["unit_id"],))
        if not u or u["space_id"] != e["space_id"]:
            raise NotFound("Check not found")
        #404 unknown module, 409 legacy space, like every module route
        self.space(e["space_id"])
        v = "down"
        if value > 0:
            v = "up"
        self.db.execute("DELETE FROM step_events WHERE kind='check_feedback' AND text=?", (checkId,))
        self.db.execute("INSERT INTO step_events(id, space_id, unit_id, step_id, kind, value, text, verdict, "
                        "created_at) VALUES (?,?,?,?, 'check_feedback', ?, ?, ?, ?)",
                        (newId(), e["space_id"], e["unit_id"], e["step_id"], v, checkId, e["verdict"], now()))
        self.db.logEvent(e["space_id"], "check_feedback", {"check": checkId, "value": v, "verdict": e["verdict"]})
        return {"ok": True, "value": v}

    #why a unit cannot be marked studied yet, empty when it has really been worked through
    def notStudiedYet(self, u):
        page = loadJson(u["page_json"], None)
        if not page:
            return "This unit has not been written yet."
        for sec in page.get("sections") or []:
            if (sec.get("status") or "ready") != "ready":
                return "Some sections are still being written. Mark it studied once they are ready."
        steps = []
        for sec in page.get("sections") or []:
            if sec.get("kind") in ("cheatsheet", "quiz"):
                continue
            for st in sec.get("steps") or []:
                steps.append(st["id"])
        if not steps:
            return "There is nothing to study in this unit yet."
        rows = self.db.all("SELECT DISTINCT step_id FROM step_events WHERE unit_id=? AND kind='rating'", (u["id"],))
        rated = set()
        for r in rows:
            rated.add(r["step_id"])
        done = 0
        for x in steps:
            if x in rated:
                done += 1
        if done * 100 < len(steps) * minRated:
            return f"Rate your steps first: {done} of {len(steps)} so far, at least {minRated}% are needed."
        return ""

    #mark a unit studied or not
    def setStudied(self, unitId, studied):
        u = self.unit(unitId)
        flag = 0
        if studied:
            flag = 1
            problem = self.notStudiedYet(u)
            if problem:
                raise Conflict(problem)
        self.db.execute("UPDATE units SET studied=?, updated_at=? WHERE id=?", (flag, now(), unitId))
        self.db.execute("UPDATE spaces SET updated_at=? WHERE id=?", (now(), u["space_id"]))
        if studied:
            recordEvent(self.db, u["space_id"], "completion", {"unitId": unitId, "text": u["title"]})
        return {"ok": True}
