#two way cards, term to meaning and meaning to term, good for vocabulary


#the guid keys of the cards, the term
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["term"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["term"]), kit.esc(card["meaning"]), kit.esc(card.get("source", ""))]
        notes.append(kit.note("basicReversed", fields, names[i]))
    return {"notes": notes, "media": []}
