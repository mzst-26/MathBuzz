#cards from the key ideas of one section, the section title goes on the card as a tag and a source line


#the guid keys of the cards, the section and the question
def keys(p):
    found = []
    for idea in p["ideas"]:
        found.append(p["sectionTitle"] + "|" + idea["question"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["ideas"])):
        idea = p["ideas"][i]
        back = idea["answer"]
        if idea.get("example"):
            back = back + "\nExample: " + idea["example"]
        fields = [kit.esc(idea["question"]), kit.esc(back), kit.esc(p["sectionTitle"])]
        notes.append(kit.note("basic", fields, names[i]))
    return {"notes": notes, "media": []}
