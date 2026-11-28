#aural cards, the sound of an interval comes from a midi or audio file made by the app


#the references of the cards, the sound and an optional picture of the notes
def refs(p):
    found = []
    for card in p["cards"]:
        found.append(card["audio"])
        if card.get("notation"):
            found.append(card["notation"])
    return found


#the guid keys of the cards, the interval and the sound file
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["interval"] + "|" + str(card["audio"]))
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    used = []
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        picture = ""
        if card.get("notation"):
            picture = kit.imageTag(media, card["notation"])
            used.append(kit.refKey(card["notation"]))
        fields = [kit.soundTag(media, card["audio"]), picture, kit.esc(card["interval"])]
        notes.append(kit.note("musicInterval", fields, names[i]))
        used.append(kit.refKey(card["audio"]))
    return {"notes": notes, "media": used}
