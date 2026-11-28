#a note about one source with its citation, a few short quotes and the units that use it


#the title of the source
def names(p):
    return [p["source"]["title"]]


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.sourceNote(plan, p["moduleTitle"], p["source"], p["quotes"], p["units"], p["date"])
    return plan
