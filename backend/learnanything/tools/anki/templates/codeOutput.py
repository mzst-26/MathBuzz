#predict the output cards for programming, the code is shown in a monospace block


#the guid keys of the cards, the code
def keys(p):
    found = []
    for card in p["cards"]:
        found.append(card["code"])
    return found


#the notes of the template
def build(p, kit, media):
    notes = []
    names = keys(p)
    for i in range(len(p["cards"])):
        card = p["cards"][i]
        fields = [kit.esc(p["language"]), kit.codeHtml(card["code"]), kit.codeHtml(card["output"]),
                  kit.esc(card.get("explanation", ""))]
        notes.append(kit.note("codeOutput", fields, names[i]))
    return {"notes": notes, "media": []}
