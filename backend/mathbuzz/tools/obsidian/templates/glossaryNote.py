#a glossary note with one heading for each term, aliases help links to find it


#the terms of a call
def names(p):
    found = []
    for item in p["terms"]:
        found.append(item["term"])
    return found


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.glossaryNote(plan, p["moduleTitle"], p["terms"], p["date"])
    return plan
