#the map of content of a module, one line for each unit with its sections


#the unit titles of a call
def names(p):
    found = []
    for unit in p["units"]:
        found.append(unit["title"])
    return found


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.indexNote(plan, p["moduleTitle"], p["description"], p["units"], p["date"])
    return plan
