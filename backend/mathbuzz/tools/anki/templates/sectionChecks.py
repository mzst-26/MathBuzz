#cards from the checks of one section, a multiple choice question shows its options on the front


#the guid keys of the cards, the section and the question
def keys(p):
    found = []
    for check in p["checks"]:
        found.append(p["sectionTitle"] + "|" + check["question"])
    return found


#a multiple choice check needs its options and the answer must be one of them
def problems(p):
    found = []
    for check in p["checks"]:
        if check["kind"] == "choice":
            if len(check.get("options", [])) < 2:
                found.append("a choice check needs at least two options: " + check["question"][:40])
            elif check["answer"] not in check["options"]:
                found.append("the answer must be one of the options: " + check["question"][:40])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["checks"])):
        check = p["checks"][i]
        front = check["question"]
        for option in check.get("options", []):
            front = front + "\n- " + option
        back = check["answer"]
        if check.get("explanation"):
            back = back + "\n" + check["explanation"]
        fields = [kit.esc(front), kit.esc(back), kit.esc(p["sectionTitle"])]
        notes.append(kit.note("basic", fields, names[i]))
    return {"notes": notes, "media": []}
