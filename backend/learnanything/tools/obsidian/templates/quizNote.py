#a quiz note, each question is a folded callout so the answer stays hidden until it is opened


#the question texts of a call
def names(p):
    found = []
    for item in p["questions"]:
        found.append(item["question"])
    return found


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.quizNote(plan, p["moduleTitle"], p["unitTitle"], p["questions"], p["date"])
    return plan
