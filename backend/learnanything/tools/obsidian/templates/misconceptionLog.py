#the mistakes of the student as pairs of callouts, from the tutor memory of misconceptions


#the wrong beliefs of a call
def names(p):
    found = []
    for item in p["items"]:
        found.append(item["wrong"])
    return found


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.misconceptionNote(plan, p["moduleTitle"], p["items"], p["date"])
    return plan
