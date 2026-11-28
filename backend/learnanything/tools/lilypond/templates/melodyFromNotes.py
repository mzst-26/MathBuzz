#a short melody from note tokens, each token is checked by the run file


#the score text
def build(p, kit):
    key = p["tonic"] + " \\" + p["mode"]
    return kit.score(" ".join(p["notes"]), p["clef"], key, p["time"], p["tempo"], "", p["title"])
