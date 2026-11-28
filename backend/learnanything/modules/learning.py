#my learning, struggles, the next step, explanations, mastery by unit and coaching tips
import logging
import random
import re
import time

from ..core.text import loadJson
from ..orchestrator.curriculum import Curriculum
from ..orchestrator.learner import dueReviews
from .common import findStep
from .common import pageSteps

log = logging.getLogger("learnanything.modules")


#sort key for weighted struggles, heaviest first
def weightOrder(item):
    return -item[0]


#sort key for explanations, newest first
def newestFirst(item):
    return -item[1]["created_at"]


#strategy tips from patterns, in the spirit of the coach of the study hub
def coachTips(answered, days, struggles, explanations, perUnit, dueCount):
    week = set()
    for i in range(7):
        week.add(time.strftime("%Y-%m-%d", time.localtime(time.time() - i * 86400)))
    recent = len(days & week)
    confident = 0
    lost = 0
    for s in struggles:
        if s["kind"] == "confident_error":
            confident += 1
        if s["kind"] == "lost":
            lost += 1
    notYet = 0
    for e in explanations:
        if e["verdict"] == "not_yet" and not e.get("unsure"):
            notYet += 1
    out = []
    if not answered:
        out.append(("Start retrieving, not rereading", "Answer the quick checks as you go and pick a confidence "
                    "level. Testing yourself is one of the two most useful study techniques; rereading is one of "
                    "the least."))
    if dueCount:
        verb = " is"
        if dueCount > 1:
            verb = "s are"
        out.append(("Do your revision queue first", f"{dueCount} concept{verb} due for review. Spaced retrieval beats "
                    "re-studying, so clear the queue before new material."))
    if days and recent < 3:
        out.append(("Spread your sessions out", f"You studied on {recent} of the last 7 days. Several short "
                    "sessions on different days are remembered better than one long one."))
    if confident:
        verb = " was"
        if confident > 1:
            verb = "s were"
        out.append(("Fix your confident errors now", f"{confident} answer{verb} wrong while you felt certain. Those "
                    "are the easiest misconceptions to correct if you revisit them straight away: re-read the step, "
                    "then try the check again tomorrow."))
    if notYet:
        verb = " was"
        if notYet > 1:
            verb = "s were"
        out.append(("Rework the explanations marked not yet", f"{notYet} explanation{verb} checked as not yet right. "
                    "Re-read the step, write it again from memory, then check it again."))
    if lost >= 2:
        out.append(("Switch method on the steps you lost", "For steps rated Lost: listen while you read, redo the "
                    "worked example with it covered, then use the panel to test a prediction."))
    if len(answered) >= 10 and not explanations:
        out.append(("Explain things back in your own words", "Saying a step in your own words beats rereading "
                    "it. Use Explain it back on the steps you found hardest."))
    strong = 0
    for p in perUnit:
        if p["checks"] >= 4 and p["mastery"] >= 0.8:
            strong += 1
    if strong >= 2:
        out.append(("Mix your practice", "Your reviews mix questions from different units on purpose. Interleaving "
                    "teaches you to pick the right method, which is what assessments test."))
    if not out:
        out.append(("Keep going", "Work through the next unit that feeds your goal, answering every check."))
    tips = []
    for title, text in out:
        tips.append({"title": title, "text": text})
    return tips


#the learning views of the module service
class LearningViews:

    #every question of the units of a space with its latest attempt
    def unitQuestions(self, spaceId):
        return self.db.all(
            "SELECT q.id, q.prompt, q.concept_id, json_extract(q.data_json, '$.unit_id') AS unit_id, "
            "json_extract(q.data_json, '$.step_id') AS step_id, json_extract(q.data_json, '$.section_id') AS "
            "section_id, a.score, a.confidence, a.created_at FROM questions q LEFT JOIN attempts a ON "
            "a.question_id = q.id WHERE q.space_id=? AND json_extract(q.data_json, '$.unit_id') IS NOT NULL",
            (spaceId,))

    #one struggle item, the step title and section filled in from the page
    def struggleItem(self, units, pages, uid, stepId, sectionId, title, reason, kind):
        u = units[uid]
        if stepId and (sectionId is None or title == ""):
            sec, st = findStep(pages.get(uid), stepId)
            if st:
                sectionId = sectionId or sec["id"]
                title = title or st["title"]
        return {"unit_id": uid, "unit": u["short"] or u["title"], "section_id": sectionId, "step_id": stepId,
                "title": title or u["title"], "reason": reason, "kind": kind}

    #what the student finds hard, weighted, at most forty
    def struggles(self, spaceId, units):
        byId = {}
        pages = {}
        live = set()
        for u in units:
            byId[u["id"]] = u
            pages[u["id"]] = loadJson(u["page_json"], None)
            for sec, st in pageSteps(pages[u["id"]]):
                live.add((u["id"], st["id"]))
        out = []
        rating = {}
        verdicts = {}
        for e in self.db.all("SELECT unit_id, step_id, kind, value, verdict FROM step_events WHERE space_id=? "
                             "ORDER BY created_at", (spaceId,)):
            k = (e["unit_id"], e["step_id"])
            if e["kind"] == "rating":
                rating[k] = e["value"]
            elif e["kind"] == "explain":
                #the tutor not being sure is not counted against the student
                verdicts[k] = e["verdict"]
                if loadJson(e["value"], {}).get("tutor_unsure"):
                    verdicts[k] = "unsure"
        for (uid, sid), r in rating.items():
            if r in ("shaky", "lost") and uid in byId and (uid, sid) in live:
                weight = 1.5
                if r == "lost":
                    weight = 2.5
                out.append((weight, self.struggleItem(byId, pages, uid, sid, None, "",
                                                      f"You rated this step {r.capitalize()}", r)))
        for (uid, sid), v in verdicts.items():
            if v == "not_yet" and uid in byId and (uid, sid) in live:
                out.append((1.5, self.struggleItem(byId, pages, uid, sid, None, "",
                                                   "Your explanation was checked as not yet right",
                                                   "explanation_not_yet")))
        for q in self.unitQuestions(spaceId):
            if q["score"] is None or q["unit_id"] not in byId or q["score"] >= 0.5:
                continue
            confident = (q["confidence"] or 0) >= 3
            title = ""
            section = q["section_id"]
            if not q["step_id"]:
                title = re.sub(r"\s+", " ", q["prompt"])[:90]
                section = section or "quiz"
            if confident:
                item = self.struggleItem(byId, pages, q["unit_id"], q["step_id"], section, title,
                                         "Confident but wrong on a check", "confident_error")
                out.append((3.0, item))
            else:
                item = self.struggleItem(byId, pages, q["unit_id"], q["step_id"], section, title, "Wrong on a check",
                                         "wrong_answer")
                out.append((1.0, item))
        homes = {}
        for r in self.db.all("SELECT id, unit_id FROM concepts WHERE space_id=?", (spaceId,)):
            homes[r["id"]] = r["unit_id"]
        for m in self.db.all("SELECT m.description, m.concept_id, c.name FROM misconceptions m JOIN concepts c ON "
                             "c.id = m.concept_id WHERE m.space_id=? AND m.status='active' AND c.status='active' "
                             "ORDER BY m.count DESC LIMIT 10", (spaceId,)):
            uid = homes.get(m["concept_id"])
            if uid in byId:
                out.append((2.0, self.struggleItem(byId, pages, uid, None, None, m["name"],
                                                   f"Misconception: {m['description'][:160]}", "misconception")))
        out.sort(key=weightOrder)
        items = []
        for weight, item in out[:40]:
            items.append(item)
        return items

    #the next step, remediation of a step the student lost comes before new material
    def nextStep(self, spaceId, units, struggles):
        try:
            base = Curriculum(self.ctx).nextStep(spaceId, random.Random(int(time.time() // 3600)))
        except Exception:
            #the dashboard must render even if the policy hiccups
            log.exception("next_step failed")
            base = None
        lost = None
        for s in struggles:
            if s["kind"] in ("lost", "shaky", "explanation_not_yet"):
                lost = s
                break
        if lost and (base is None or base["kind"] in ("learn", "practise", "done", "empty")):
            return self.remediation(spaceId, units, lost)
        if base and base.get("concept"):
            row = self.db.one("SELECT unit_id FROM concepts WHERE id=?", (base["concept"]["id"],))
            base["unit_id"] = None
            if row:
                base["unit_id"] = row["unit_id"]
        return base

    #go back over a lost step with another method
    def remediation(self, spaceId, units, lost):
        u = None
        for x in units:
            if x["id"] == lost["unit_id"]:
                u = x
                break
        sec, st = findStep(loadJson(u["page_json"], None), lost["step_id"] or "")
        concept = None
        if st and st.get("concept_id"):
            for c in self.learner.states(spaceId):
                if c.id == st["concept_id"]:
                    concept = c.public()
                    break
        if lost["kind"] == "explanation_not_yet":
            reason = f"Your explanation of “{lost['title']}” was checked as not yet right."
        else:
            reason = f"You rated “{lost['title']}” {lost['kind'].capitalize()}."
        reason += (" Go back over it with a different method: listen to it, redo the worked example with it covered, "
                   "then explain it back.")
        return {"kind": "remediate", "concept": concept, "unit_id": u["id"], "step_id": lost["step_id"],
                "reason": reason}

    #the explanations of the student, the latest per step, newest first
    def explanations(self, spaceId, pages):
        latest = {}
        for e in self.db.all("SELECT * FROM step_events WHERE space_id=? AND kind='explain' ORDER BY created_at",
                             (spaceId,)):
            latest[(e["unit_id"], e["step_id"])] = e
        out = []
        for (uid, sid), e in sorted(latest.items(), key=newestFirst):
            sec, st = findStep(pages.get(uid), sid)
            title = "A step from an earlier version of this unit"
            if st:
                title = st["title"]
            value = loadJson(e["value"], {})
            out.append({"unit_id": uid, "step_id": sid, "step": title, "text": e["text"], "verdict": e["verdict"],
                        "at": e["created_at"], "unsure": bool(value.get("tutor_unsure")),
                        "tip": str(value.get("tip") or "")})
        return out

    #the my learning view of a module
    def learning(self, spaceId):
        self.space(spaceId)
        units = self.units(spaceId)
        states = self.states(spaceId)
        goals = self.goals(spaceId)
        struggles = self.struggles(spaceId, units)
        homes = {}
        for r in self.db.all("SELECT id, unit_id FROM concepts WHERE space_id=?", (spaceId,)):
            homes[r["id"]] = r["unit_id"]
        due = []
        for s in dueReviews(list(states.values())):
            due.append({"concept_id": s.id, "name": s.name, "unit_id": homes.get(s.id), "due_at": s.dueAt})
        pages = {}
        for u in units:
            pages[u["id"]] = loadJson(u["page_json"], None)
        explanations = self.explanations(spaceId, pages)
        qs = self.unitQuestions(spaceId)
        touched = set()
        for e in self.db.all("SELECT DISTINCT unit_id FROM step_events WHERE space_id=?", (spaceId,)):
            touched.add(e["unit_id"])
        perUnit = []
        notStarted = []
        answered = []
        for q in qs:
            if q["score"] is not None:
                answered.append(q)
        for u in units:
            mine = []
            correct = 0
            for q in answered:
                if q["unit_id"] == u["id"]:
                    mine.append(q)
                    if q["score"] >= 0.75:
                        correct += 1
            summary = self.unitSummary(u, states)
            perUnit.append({"unit_id": u["id"], "title": u["short"] or u["title"], "mastery": summary["mastery"],
                            "studied": bool(u["studied"]), "checks": len(mine), "correct": correct})
            if not mine and not u["studied"] and u["id"] not in touched:
                notStarted.append({"unit_id": u["id"], "title": u["title"]})
        days = set()
        for t in self.db.all("SELECT created_at FROM attempts WHERE space_id=? UNION ALL SELECT created_at FROM "
                             "step_events WHERE space_id=?", (spaceId, spaceId)):
            days.add(time.strftime("%Y-%m-%d", time.localtime(t["created_at"])))
        return {"next": self.nextStep(spaceId, units, struggles), "due": due, "struggles": struggles,
                "explanations": explanations, "mastery_by_unit": perUnit, "not_started": notStarted,
                "coach": coachTips(answered, days, struggles, explanations, perUnit, len(due)),
                "stats": self.stats(spaceId, states, units, goals, len(struggles))}
