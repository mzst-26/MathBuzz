#adaptive placement diagnostic over the skill graph, plus the ordered learning path
import json
import random
import uuid
from pathlib import Path

from . import bkt

maxQuestions = 15
here = Path(__file__).parent
_data = None


def load():
    global _data
    if _data is None:
        raw = json.loads((here / "skills.json").read_text(encoding="utf-8"))
        skills = {s["id"]: s for s in raw["skills"]}
        questions = {}
        for s in raw["skills"]:
            for q in s["questions"]:
                questions[q["id"]] = q
        _data = (skills, questions)
    return _data


def skillsById():
    return load()[0]


def questionsById():
    return load()[1]


#skill ids in prerequisite order
def topoOrder(skills, only=None):
    order, seen = [], set()

    def visit(s):
        if s in seen or (only is not None and s not in only):
            return
        seen.add(s)
        for q in skills[s]["prereqs"]:
            visit(q)
        order.append(s)
    for s in skills:
        visit(s)
    return order


def relevantSkills(goal):
    skills = skillsById()
    if goal and goal in skills:
        return {goal} | set(bkt.ancestors(skills, goal))
    return set(skills)


#the ordered path with known, next and later marks
#each item carries the learner's real answer counts next to the BKT estimate, so the page never shows an
#estimate (which starts at the prior) as if it were a score: all-wrong means 0 correct, whatever p says
def path(mastery, goal=None, lang="en", direct=None):
    direct = direct or {}
    skills = skillsById()
    relevant = relevantSkills(goal)
    out, nextFound = [], False
    for s in topoOrder(skills, relevant):
        p = mastery.get(s, bkt.prior)
        if p >= bkt.knownAt:
            status = "known"
        elif not nextFound and all(mastery.get(q, bkt.prior) >= bkt.knownAt for q in skills[s]["prereqs"]):
            status, nextFound = "next", True
        else:
            status = "later"
        right, wrong = direct.get(s, (0, 0))
        out.append({"skill": s, "title": skills[s]["title"][lang], "p": round(p, 3), "status": status,
                    "correct": right, "asked": right + wrong})
    return out


def publicQuestion(q, lang):
    return {"id": q["id"], "skill": q["skill"], "prompt": q["prompt"][lang], "kind": q["kind"]}


class Diagnostic:

    def __init__(self, goal=None, lang="en", seed=None):
        skills = skillsById()
        self.id = uuid.uuid4().hex
        self.goal = goal if goal in skills else None
        self.lang = lang if lang in ("en", "es") else "en"
        self.relevant = relevantSkills(self.goal)
        self.mastery = {s: bkt.prior for s in skills}
        self.asked = []
        self.direct = {}
        self.current = None
        self.rng = random.Random(seed)

    def uncertain(self, s):
        return self.mastery[s] < bkt.knownAt and self.mastery[s] > bkt.unknownAt

    def isDone(self):
        if not self.asked:
            return False
        if len(self.asked) >= maxQuestions:
            return True
        return not any(self.uncertain(s) for s in self.relevant)

    #the skill with the most uncertainty, preferring the middle of what is left
    def pickSkill(self):
        skills = skillsById()
        open_ = [s for s in self.relevant if self.uncertain(s)]
        askedSkills = {questionsById()[q]["skill"] for q in self.asked}
        fresh = [s for s in open_ if any(q["id"] not in self.asked for q in skills[s]["questions"])]
        if not fresh:
            return None

        def score(s):
            unc = 1 - abs(self.mastery[s] - 0.5) * 2
            below = len([q for q in bkt.ancestors(skills, s) if q in self.relevant])
            above = len([q for q in bkt.descendants(skills, s) if q in self.relevant])
            middle = min(below, above + 1) / (below + above + 1)
            return unc + middle + (0 if s not in askedSkills else -0.15)
        return max(sorted(fresh), key=score)

    def nextQuestion(self):
        if self.isDone():
            self.current = None
            return None
        s = self.pickSkill()
        if s is None:
            self.current = None
            return None
        wanted = 1 if self.mastery[s] < 0.3 else 3 if self.mastery[s] > 0.6 else 2
        pool = [q for q in skillsById()[s]["questions"] if q["id"] not in self.asked]
        q = min(pool, key=lambda q: (abs(q["difficulty"] - wanted), q["id"]))
        self.current = q
        return q

    def answer(self, questionId, correct):
        q = questionsById()[questionId]
        self.asked.append(questionId)
        bkt.observe(skillsById(), self.mastery, q["skill"], correct, q["kind"], self.direct)
        return self.nextQuestion()

    def progress(self):
        return {"asked": len(self.asked), "max": maxQuestions}

    def result(self):
        return path(self.mastery, self.goal, self.lang, self.direct)
