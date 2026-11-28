#a chord progression in a major key with its roman numerals under the staff


#the score text
def build(p, kit):
    parts = []
    names = []
    for numeral in p["progression"]:
        parts.append(kit.chords[numeral] + "1")
        names.append(numeral)
    music = "{ " + " ".join(parts) + " }"
    if p["showNumerals"]:
        marks = []
        for name in names:
            marks.append('\\markup { "' + name.replace("o", "°") + '" }')
        music = "<< " + music + " \\new Voice { " + " ".join(marks) + " } >>"
    return kit.score(music, "treble", "c \\major", "4/4", p["tempo"], p["tonic"], p["title"])
