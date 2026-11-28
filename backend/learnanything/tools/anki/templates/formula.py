#formula cards, the name asks for the formula and the formula asks for its meaning


#the guid keys of the cards, the name
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["name"])
    return found


#the latex of every card, checked by the run file against the allow list
def formulas(p):
    found = []
    for card in p["cards"]:
        found.append(card["formula"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["name"]), kit.mathHtml(card["formula"]), kit.esc(card["meaning"]),
                  kit.esc(card.get("units", ""))]
        notes.append(kit.note("formula", fields, names[i]))
    return {"notes": notes, "media": []}
