#history cards, an event asks for its date and the date asks for its event


#the guid keys of the cards, the event
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["event"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["event"]), kit.esc(card["date"]), kit.esc(card.get("significance", ""))]
        notes.append(kit.note("dateEvent", fields, names[i]))
    return {"notes": notes, "media": []}
