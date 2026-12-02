#a glossary as cards, each term can be asked one way or both ways


#the guid keys of the cards, the term
def keys(p):
    found = []
    for item in p["terms"]:
        found.append(item["term"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    model = "basic"
    if p["direction"] == "both":
        model = "basicReversed"
    for i in range(len(p["terms"])):
        item = p["terms"][i]
        fields = [kit.esc(item["term"]), kit.esc(item["definition"]), kit.esc(p.get("source", ""))]
        notes.append(kit.note(model, fields, names[i]))
    return {"notes": notes, "media": []}
