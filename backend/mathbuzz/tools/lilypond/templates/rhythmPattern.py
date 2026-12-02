#a rhythm on one line, for clapping or reading, every bar is checked to be full


#the length of one token in quarter beats
def beats(token):
    digits = token.replace("r", "").replace(".", "")
    value = 4.0 / int(digits)
    if token.endswith("."):
        value = value * 1.5
    return value


#problems the schema cannot see, bars must add up to the time signature
def problems(p):
    top, bottom = p["time"].split("/")
    barLength = int(top) * 4.0 / int(bottom)
    total = 0.0
    for token in p["durations"]:
        total += beats(token)
    if abs(total - barLength * p["bars"]) > 0.001:
        need = barLength * p["bars"]
        return [f"the durations add up to {total:g} beats but {p['bars']} bars of {p['time']} need {need:g}"]
    return []


#the score text
def build(p, kit):
    top, bottom = p["time"].split("/")
    barLength = int(top) * 4.0 / int(bottom)
    music = []
    filled = 0.0
    for token in p["durations"]:
        note = token
        if not token.startswith("r"):
            note = "c'" + token
        music.append(note)
        filled += beats(token)
        if abs(filled - barLength) < 0.001:
            music.append("|")
            filled = 0.0
    return kit.score(" ".join(music), "treble", "", p["time"], p["tempo"], "", p["title"])
