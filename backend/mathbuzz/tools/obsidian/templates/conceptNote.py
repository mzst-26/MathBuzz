#one note for one concept with its definition, an example and links to related concepts


#the concept names of a call
def names(p):
    return [p["concept"]["name"]]


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.conceptNote(plan, p["moduleTitle"], p["concept"], p["date"])
    return plan
