#which fundamentals skills a module builds on, from an explicit keyword map and the prerequisite closure
from . import bkt, diagnostic

maxNeeded = 4
needBelow = 0.6

#each group: keywords (lowercase substrings), the skills they point at and a short reason for the learner
groups = [
    (("eigen", "matrix", "matrices", "vector", "linear algebra"),
     ("simultaneous-equations", "straight-lines", "expressions"),
     "Eigenvectors and matrices are built on solving simultaneous equations and reading straight lines."),
    (("derivative", "gradient", "differentiat", "calculus"),
     ("functions", "straight-lines", "quadratics", "indices"),
     "Derivatives are gradients of functions, found with powers and the shape of curves."),
    (("integral", "integrat", "antiderivative"),
     ("functions", "indices"),
     "Integration reverses differentiation, so it leans on functions and powers."),
    (("probability", "statistic", "distribution", "random variable"),
     ("fractions", "arithmetic"),
     "Probabilities are fractions, so fractions and arithmetic need to be solid."),
    (("logarithm", "exponential", "log "),
     ("indices", "exponentials"),
     "Logarithms and exponentials are the language of powers."),
    (("trigonometr", "sine", "cosine", "sinusoid"),
     ("functions", "transformations"),
     "Trigonometric graphs are functions that you stretch and shift."),
]


#the module text the keywords are matched against
def moduleText(db, moduleId):
    space = db.one("SELECT title, goal, profile_json FROM spaces WHERE id=?", (moduleId,))
    if space is None:
        return None
    parts = [space["title"], space["goal"], space["profile_json"]]
    for u in db.all("SELECT title, short FROM units WHERE space_id=?", (moduleId,)):
        parts += [u["title"], u["short"]]
    for c in db.all("SELECT name FROM concepts WHERE space_id=? AND status='active'", (moduleId,)):
        parts.append(c["name"])
    return " ".join(p for p in parts if p).lower() + " "


#the fundamentals a text points at, with the reason of the first group that names each one
def matchSkills(text):
    found = {}
    for words, skills, reason in groups:
        if any(w in text for w in words):
            for s in skills:
                found.setdefault(s, reason)
    return found


def recommend(db, moduleId, state):
    if moduleId == "fundamentals":
        return {"needed": [], "placementTaken": bool(state.get("mastery")), "moduleId": moduleId}
    text = moduleText(db, moduleId)
    taken = bool(state.get("mastery"))
    needed = []
    if text is not None:
        skills = diagnostic.skillsById()
        found = matchSkills(text)
        rank = {s: 0 for s in found}
        for s in list(found):
            for q, depth in bkt.ancestors(skills, s).items():
                found.setdefault(q, found[s])
                rank[q] = min(rank.get(q, depth), depth)
        mastery = state.get("mastery", {})
        for s in diagnostic.topoOrder(skills, set(found)):
            #never tested sits at the prior, which is below the bar, so only shown mastery is skipped
            if mastery.get(s, bkt.prior) >= needBelow:
                continue
            needed.append(s)
        #the skills the text names come first, then their closest prerequisites, shown in prerequisite order
        keep = set(sorted(needed, key=lambda s: rank[s])[:maxNeeded])
        needed = [{"skill": s, "title": skills[s]["title"]["en"], "reason": found[s]} for s in needed if s in keep]
    return {"needed": needed, "placementTaken": taken, "moduleId": moduleId}
