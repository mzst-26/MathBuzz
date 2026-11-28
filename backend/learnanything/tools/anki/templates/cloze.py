#fill in the gap cards, the answers are written as [[answer]] or [[answer::hint]]


#the guid keys of the cards, the text with its markers
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["text"])
    return found


#a card needs at least one marker and the markers must close
def problems(p):
    found = []
    for card in p["cards"]:
        text = card["text"]
        if "[[" not in text or "]]" not in text:
            found.append("every cloze text needs at least one [[answer]] marker: " + text[:40])
        if text.count("[[") != text.count("]]"):
            found.append("the [[ and ]] markers do not match in: " + text[:40])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        text, count = kit.clozeText(card["text"])
        notes.append(kit.note("cloze", [text, kit.esc(card.get("extra", ""))], names[i]))
    return {"notes": notes, "media": []}
