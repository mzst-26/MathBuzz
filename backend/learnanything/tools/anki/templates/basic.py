#basic cards, a question on the front and the answer on the back


#the guid keys of the cards, the question text
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["front"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["front"]), kit.esc(card["back"]), kit.esc(card.get("source", ""))]
        notes.append(kit.note("basic", fields, names[i]))
    return {"notes": notes, "media": []}
