#a scale in one mode from a tonic, up, down or both


#the score text
def build(p, kit):
    notes = kit.modes[p["mode"]].split(" ")
    music = " ".join(notes)
    if p["direction"] == "down":
        notes.reverse()
        music = " ".join(notes)
    if p["direction"] == "both":
        back = list(notes)
        back.reverse()
        music = " ".join(notes) + " " + " ".join(back[1:])
    music = "\\relative c' { " + addLengths(music) + " }"
    return kit.score(music, p["clef"], "c " + kit.keyWords[p["mode"]], "4/4", p["tempo"], p["tonic"], p["title"])


#every note gets a quarter note length
def addLengths(music):
    found = []
    for note in music.split(" "):
        found.append(note + "4")
    return " ".join(found)
