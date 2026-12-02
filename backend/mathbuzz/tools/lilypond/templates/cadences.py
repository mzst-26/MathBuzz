#the four cadences in a major key, two chords each, with the chord names under them

#the chords of each cadence
pairs = {"perfect": ["V", "I"], "plagal": ["IV", "I"], "imperfect": ["I", "V"], "interrupted": ["V", "vi"]}


#the score text
def build(p, kit):
    parts = []
    marks = []
    for name in pairs[p["cadence"]]:
        parts.append(kit.chords[name] + "2")
        marks.append('\\markup { "' + name + '" }')
    music = "<< { " + " ".join(parts) + " } \\new Voice { " + " ".join(marks) + " } >>"
    return kit.score(music, "treble", "c \\major", "4/4", p["tempo"], p["tonic"], p["title"])
