#the read side of a module, the module view, unit details, cards and the concept graph
from ..core.ids import now
from ..core.text import loadJson
from ..mathbuzz.fundamentals_module import isBuiltin
from ..mathbuzz.fundamentals_module import unitProgress
from ..orchestrator.explain_check import contentWordCount
from ..orchestrator.explain_check import realWords
from ..orchestrator.learner import dueReviews
from .common import idPattern
from .common import pageSteps
from .common import profileOf
from .common import retryKeys
from .stats import buildState
from .stats import moduleStatus
from .stats import nextDeadline

#the bookkeeping keys of a section the browser never gets
hiddenKeys = ("instructions", "requested_at", "claim", "chain") + retryKeys

howToSteps = [
    "Work through the units that feed your goal (the table shows which). Each step is tagged Simple, Building up or "
    "Harder.",
    "Answer every quick check before moving on. If you get one wrong, re-read that step.",
    "Rate each step (Got it / Shaky / Lost) and explain it back in your own words: the module adapts to what you find "
    "hard.",
    "Do your reviews on My learning when they are due.",
]


#the sections of a unit as the sidebar and dashboard show them, empty until the outline exists
def sectionCounts(u):
    page = None
    if u["status"] != "planned":
        page = loadJson(u["page_json"], None)
    secs = []
    ready = 0
    for x in (page or {}).get("sections", []):
        status = x.get("status") or "ready"
        secs.append({"id": x["id"], "nav": x.get("nav", ""), "kind": x.get("kind", "teach"), "status": status})
        if status == "ready":
            ready += 1
    return {"sections": secs, "sections_total": len(secs), "sections_ready": ready}


#the ids of the steps on a page
def liveSteps(page):
    out = set()
    for sec, st in pageSteps(page):
        out.add(st["id"])
    return out


#the read views of the module service
class ReadViews:

    #the step ratings of a unit for the steps still on the page
    def ratings(self, unitId, page=None):
        rows = self.db.all("SELECT step_id, value FROM step_events WHERE unit_id=? AND kind='rating' ORDER BY "
                           "created_at", (unitId,))
        live = liveSteps(page)
        out = {}
        for r in rows:
            if r["step_id"] in live:
                out[r["step_id"]] = r["value"]
        return out

    #one unit as the sidebar shows it
    def unitSummary(self, u, states):
        cids = loadJson(u["concept_ids_json"], [])
        known = []
        masteries = []
        for c in cids:
            if c in states:
                known.append(c)
                masteries.append(states[c].pMastery)
        kind = u["kind"]
        if kind not in ("lesson", "lab", "project"):
            kind = "lesson"
        mastery = 0.0
        if masteries:
            mastery = round(sum(masteries) / len(masteries), 3)
        studied = bool(u["studied"])
        if isBuiltin(u["space_id"]):
            mastery, studied = unitProgress(u)
        out = {"id": u["id"], "position": u["position"], "title": u["title"], "short": u["short"] or u["title"][:32],
               "kind": kind, "summary": u["summary"], "status": u["status"], "progress": round(u["progress"], 3),
               "studied": studied, "mastery": mastery, "concept_ids": known,
               "goal_ids": loadJson(u["goal_ids_json"], []), "document_ids": loadJson(u["document_ids_json"], []),
               "error": u["error"]}
        out.update(sectionCounts(u))
        return out

    #the learner states of a space by concept id
    def states(self, spaceId):
        out = {}
        for s in self.learner.states(spaceId):
            out[s.id] = s
        return out

    #the unit page, opening an unfinished unit moves it up the queue from the section being viewed
    def unitDetail(self, unitId, viewing=None):
        u = self.unit(unitId)
        if u["status"] in ("planned", "outlined"):
            #opened units go first, a poll of the unit already opened last writes nothing
            cur = self.db.execute(
                "UPDATE units SET requested_at=? WHERE id=? AND (requested_at IS NULL OR requested_at < "
                "(SELECT MAX(requested_at) FROM units))", (now(), unitId))
            if u["status"] == "planned" and cur.rowcount:
                self.kick()
        if self.ctx.scheduler is not None:
            section = None
            if viewing and idPattern.match(viewing):
                section = viewing
            self.ctx.scheduler.view(unitId, section)
        out = self.unitSummary(u, self.states(u["space_id"]))
        out["page"] = loadJson(u["page_json"], None)
        if out["page"]:
            self.publicPage(unitId, out["page"])
        for sec, st in pageSteps(out["page"]):
            #answer material, only returned in a check result after the student submits
            st.pop("key_ideas", None)
        out["step_ratings"] = self.ratings(unitId, out["page"])
        out["explain_checks"] = self.checks(unitId, out["page"])
        out["answers"] = self.answers(out["page"])
        out["exercise_attempts"] = self.exerciseResults(out["page"])
        return out

    #a stored page without its bookkeeping, with the queue position of each open section
    def publicPage(self, unitId, page):
        page.pop("build_id", None)
        page.pop("next_step", None)
        positions = {}
        for it in self.queue():
            if it["unit_id"] == unitId:
                positions[it["section_id"]] = it["position"]
        for sec in page["sections"]:
            for k in hiddenKeys:
                sec.pop(k, None)
            if sec.get("status") != "writing":
                sec.pop("started_at", None)
            sec["status"] = sec.get("status") or "ready"
            sec["queue_position"] = None
            if sec["status"] in ("planned", "writing"):
                sec["queue_position"] = positions.get(sec["id"])

    #the latest check my explanation result per live step with its thumbs up or down
    def checks(self, unitId, page):
        live = liveSteps(page)
        feedback = {}
        sql = "SELECT text, value FROM step_events WHERE unit_id=? AND kind='check_feedback'"
        for r in self.db.all(sql, (unitId,)):
            feedback[r["text"]] = r["value"]
        out = {}
        for e in self.db.all("SELECT * FROM step_events WHERE unit_id=? AND kind='explain' ORDER BY created_at",
                             (unitId,)):
            r = loadJson(e["value"], {})
            if e["step_id"] not in live or not r:
                continue
            r = dict(r)
            if "key_ideas_hidden" not in r:
                #stored before the stub attempt rule, the rule is applied to the stored text
                missing = list(r.get("key_ideas_missing") or [])
                show = contentWordCount(e["text"] or "") >= realWords and bool(r.get("key_ideas_found"))
                r["key_ideas_missing"] = []
                if show:
                    r["key_ideas_missing"] = missing
                r["key_ideas_missing_count"] = len(missing)
                r["key_ideas_hidden"] = bool(missing) and not show
            r["check_id"] = e["id"]
            r["feedback_value"] = feedback.get(e["id"])
            out[e["step_id"]] = r
        return out

    #stored results of the checks and quiz questions of the page that the student already answered
    def answers(self, page):
        ids = []
        for sec in (page or {}).get("sections", []):
            for q in sec.get("questions") or []:
                ids.append(q["id"])
            for st in sec.get("steps") or []:
                for b in st["blocks"]:
                    if b.get("type") == "check" and b.get("question"):
                        ids.append(b["question"]["id"])
        out = {}
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            marks = ",".join("?" * len(part))
            for a in self.db.all(f"SELECT id, question_id, score, confidence, feedback_json FROM attempts WHERE "
                                 f"question_id IN ({marks})", tuple(part)):
                fb = loadJson(a["feedback_json"], {})
                fb.pop("learning", None)
                fb["attempt_id"] = a["id"]
                fb["score"] = a["score"]
                fb["confidence"] = a["confidence"]
                out[a["question_id"]] = fb
        return out

    #real attempts of an exercise
    def realAttempts(self, exerciseId):
        from ..orchestrator.exercises import Exercises
        ex = self.db.one("SELECT * FROM exercises WHERE id=?", (exerciseId,))
        if not ex:
            return 0
        return Exercises(self.ctx).realAttempts(ex)

    #the latest result of every exercise on the page that has one
    def exerciseResults(self, page):
        out = {}
        for sec, st in pageSteps(page):
            for b in st["blocks"]:
                if b.get("type") != "exercise" or not b.get("exercise"):
                    continue
                xid = b["exercise"]["id"]
                rows = self.db.all("SELECT passed, ran, result_json FROM exercise_attempts WHERE exercise_id=? "
                                   "ORDER BY created_at", (xid,))
                if not rows:
                    continue
                r = loadJson(rows[-1]["result_json"], {})
                out[xid] = {"attempt": len(rows), "passed": bool(rows[-1]["passed"]), "ran": bool(rows[-1]["ran"]),
                            "tests": r.get("tests", []), "level": r.get("level", "incorrect"),
                            "feedback": r.get("feedback", ""), "misconception": r.get("misconception", ""),
                            "solution_available": self.realAttempts(xid) >= 2, "error": r.get("error"),
                            "review_only": bool(r.get("review_only", False))}
        return out

    #the goals of a space, soonest first
    def goals(self, spaceId):
        out = []
        for g in self.db.all("SELECT * FROM goals WHERE space_id=? ORDER BY COALESCE(due_at, 9e18), created_at",
                             (spaceId,)):
            out.append({"id": g["id"], "title": g["title"], "kind": g["kind"], "description": g["description"],
                        "weight": g["weight"], "due_at": g["due_at"], "status": g["status"],
                        "unit_ids": loadJson(g["unit_ids_json"], [])})
        return out

    #the numbers on the dashboard
    def stats(self, spaceId, states, units, goals, struggles):
        studied = 0
        for u in units:
            if (unitProgress(u)[1] if isBuiltin(spaceId) else u["studied"]):
                studied += 1
        mastered = 0
        for s in states.values():
            if s.state == "mastered":
                mastered += 1
        return {"units_total": len(units), "units_studied": studied, "concepts_total": len(states),
                "concepts_mastered": mastered, "reviews_due": len(dueReviews(list(states.values()))),
                "struggles": struggles, "next_deadline": nextDeadline(goals)}

    #how to use the module, code steps only when the module has code
    def howTo(self, prof):
        out = list(howToSteps)
        if prof.get("prefs", {}).get("code_language") not in (None, "", "none"):
            out.insert(2, "Code is taught in stages: step through the code panel, then write it yourself and press "
                          "Check my code.")
        out.append("Ask the creator to change anything: add a unit, make a section simpler, add a deadline.")
        return out

    #the module dashboard
    def moduleView(self, spaceId):
        sp = self.space(spaceId)
        prof = profileOf(sp)
        states = self.states(spaceId)
        units = self.units(spaceId)
        goals = self.goals(spaceId)
        struggles = self.struggles(spaceId, units)
        prefs = {}
        for k in prof.get("prefs", {}):
            prefs[k] = str(prof["prefs"][k])
        summaries = []
        for u in units:
            summaries.append(self.unitSummary(u, states))
        return {"id": sp["id"], "title": sp["title"], "subtitle": prof.get("subtitle", ""),
                "lead": prof.get("lead", ""), "goal": sp["goal"], "level": prof.get("level", "unknown"),
                "prefs": prefs, "status": moduleStatus(prof, units),
                "questions": prof.get("build", {}).get("questions") or [],
                "build": buildState(self.db, spaceId, prof, units, self.queue), "units": summaries, "goals": goals,
                "stats": self.stats(spaceId, states, units, goals, len(struggles)), "how_to": self.howTo(prof),
                "next": self.nextStep(spaceId, units, struggles)}

    #a card for a space from before modules
    def legacyCard(self, sp):
        docs = self.db.one("SELECT COUNT(*) AS n FROM documents WHERE space_id=?", (sp["id"],))["n"]
        return {"id": sp["id"], "title": sp["title"], "subtitle": "From an earlier version", "lead": sp["goal"],
                "status": "legacy", "units_total": 0, "units_studied": 0, "concepts_total": 0, "concepts_mastered": 0,
                "next_deadline": None, "updated_at": sp["updated_at"], "created_at": sp["created_at"],
                "documents": docs}

    #the module list, newest first
    def cards(self):
        out = []
        for sp in self.db.all("SELECT * FROM spaces ORDER BY updated_at DESC"):
            prof = profileOf(sp)
            if not prof.get("module"):
                out.append(self.legacyCard(sp))
                continue
            states = self.states(sp["id"])
            units = self.units(sp["id"])
            stats = self.stats(sp["id"], states, units, self.goals(sp["id"]), 0)
            docs = self.db.one("SELECT COUNT(*) AS n FROM documents WHERE space_id=?", (sp["id"],))["n"]
            card = {"id": sp["id"], "title": sp["title"], "subtitle": prof.get("subtitle", ""),
                    "lead": prof.get("lead", ""), "status": moduleStatus(prof, units),
                    "units_total": stats["units_total"], "units_studied": stats["units_studied"],
                    "concepts_total": stats["concepts_total"], "concepts_mastered": stats["concepts_mastered"],
                    "next_deadline": stats["next_deadline"], "updated_at": sp["updated_at"],
                    "created_at": sp["created_at"], "documents": docs}
            out.append(card)
        return out

    #the concept map, units, concepts, prerequisite edges, goals and documents
    def graph(self, spaceId):
        self.space(spaceId)
        states = self.learner.states(spaceId)
        units = self.units(spaceId)
        unitConcepts = {}
        for u in units:
            unitConcepts[u["id"]] = loadJson(u["concept_ids_json"], [])
        primary = {}
        for r in self.db.all("SELECT id, unit_id FROM concepts WHERE space_id=?", (spaceId,)):
            primary[r["id"]] = r["unit_id"]
        concepts = []
        live = set()
        for s in states:
            live.add(s.id)
            home = primary.get(s.id)
            also = []
            for u in units:
                if s.id in unitConcepts[u["id"]] and u["id"] != home:
                    also.append(u["id"])
            if home is None and also:
                home = also[0]
                also = also[1:]
            concepts.append({"id": s.id, "name": s.name, "summary": s.summary, "unit_id": home, "also_units": also,
                             "state": s.state, "mastery": round(s.pMastery, 3)})
        edges = []
        for e in self.db.all("SELECT src, dst FROM concept_edges WHERE space_id=? AND kind='prereq'", (spaceId,)):
            if e["src"] in live and e["dst"] in live:
                edges.append({"src": e["src"], "dst": e["dst"], "kind": "prereq"})
        goals = []
        for g in self.goals(spaceId):
            cids = []
            for uid in g["unit_ids"]:
                for c in unitConcepts.get(uid, []):
                    if c in live and c not in cids:
                        cids.append(c)
            goals.append({"id": g["id"], "title": g["title"], "concept_ids": cids, "unit_ids": g["unit_ids"]})
        return {"units": self.graphUnits(units), "concepts": concepts, "edges": edges, "goals": goals,
                "documents": self.graphDocuments(spaceId, units)}

    #the units of the concept map
    def graphUnits(self, units):
        out = []
        for u in units:
            item = {"id": u["id"], "short": u["short"] or u["title"][:32], "title": u["title"],
                    "colour": (u["position"] - 1) % 5, "status": u["status"]}
            item.update(sectionCounts(u))
            out.append(item)
        return out

    #the documents of the concept map with the units that use them
    def graphDocuments(self, spaceId, units):
        docs = []
        for d in self.db.all("SELECT id, title, filename, pages FROM documents WHERE space_id=? ORDER BY created_at",
                             (spaceId,)):
            unitIds = []
            for u in units:
                if d["id"] in loadJson(u["document_ids_json"], []):
                    unitIds.append(u["id"])
            docs.append({"id": d["id"], "title": d["title"] or d["filename"], "filename": d["filename"],
                         "unit_ids": unitIds, "pages": d["pages"]})
        return docs
