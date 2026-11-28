#one note for a unit with its sections, key ideas, checks and links to its concepts


#the unit titles of a call, used to check names
def names(p):
    return [p["unit"]["title"]]


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.unitNote(plan, p["moduleTitle"], p["unit"], p["date"])
    return plan
