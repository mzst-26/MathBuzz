#the spaced repetition list for one day as checkboxes with links to the notes to read


#the note names of a call
def names(p):
    found = []
    for item in p["items"]:
        found.append(item["note"])
    return found


#a review note needs a date for its file name
def problems(p):
    if not p["date"]:
        return ["a daily review needs a date written YYYY-MM-DD"]
    return []


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    kit.dailyNote(plan, p["moduleTitle"], p["date"], p["items"])
    return plan
