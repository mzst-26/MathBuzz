#listening cards, the sound comes from a file the app made, for example with its text to speech


#the audio references of the cards
def refs(p):
    found = []
    for card in p["cards"]:
        found.append(card["audio"])
    return found


#the guid keys of the cards, the word
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["word"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    used = []
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(card["word"]), kit.soundTag(media, card["audio"]), kit.esc(card.get("ipa", "")),
                  kit.esc(card["meaning"]), kit.esc(card.get("example", ""))]
        notes.append(kit.note("audioVocab", fields, names[i]))
        used.append(kit.refKey(card["audio"]))
    return {"notes": notes, "media": used}
