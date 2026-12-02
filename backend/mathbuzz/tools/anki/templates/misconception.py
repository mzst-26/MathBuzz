#is this right cards made from a mistake the student made, so the confident error is corrected


#the guid keys of the cards, the wrong belief
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["wrong"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["wrong"]), kit.esc(card["whyWrong"]), kit.esc(card["correct"])]
        notes.append(kit.note("misconception", fields, names[i]))
    return {"notes": notes, "media": []}
