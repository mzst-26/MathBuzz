#what is the next step cards from a worked solution, the reason shows on the back


#the guid keys of the cards, the problem and the steps so far
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["problem"] + "|" + card["previous"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["problem"]), kit.esc(card["previous"]), kit.esc(card["next"]), kit.esc(card["reason"])]
        notes.append(kit.note("workedStep", fields, names[i]))
    return {"notes": notes, "media": []}
