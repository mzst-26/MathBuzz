#visual and sound first, what each subject reaches for before tables and text
first = {
    "music": ["play-back", "fretboard", "note-map", "instrument", "chord-explorer", "rhythm-grid", "sound-lab",
              "ear-trainer"],
    "biology": ["anatomy", "sketch-scene", "labelled-image", "process-stepper"],
    "health": ["anatomy", "labelled-image", "process-stepper"],
    "maths": ["shape-lab", "show-work", "projectile", "function-explorer", "dice-lab"],
    "coding": ["sort-visualiser", "pathfinder", "bit-flipper", "process-stepper"],
    "art": ["show-work", "sketch-scene", "paint-canvas", "colour-lab", "labelled-image"],
    "science": ["anatomy", "sound-lab", "projectile", "process-stepper"],
    "engineering": ["sound-lab", "projectile", "bit-flipper"],
    "geography": ["labelled-image", "sketch-scene"],
}
#plain ways of showing things that give way to a picture, a sound or a game in these subjects
plain = ["table", "cards", "compare", "text-diagram", "list", "timeline"]
firstBoost = 4.0
plainPenalty = 2.0


def firstFor(domains):
    out = []
    for d in domains:
        for a in first.get(d, []):
            if a not in out:
                out.append(a)
    return out


def adjust(itemId, domains, toolkit=None):
    #the score change for one item in these subjects, the assistant toolkit adds to the subject lists
    toolkit = toolkit or {}
    wanted = firstFor(domains) + list(toolkit.get("first", []))
    if itemId in toolkit.get("avoid", []):
        return -plainPenalty
    if itemId in wanted:
        return firstBoost
    if itemId in plain and wanted:
        return -plainPenalty
    return 0.0


def visualDomain(domains, toolkit=None):
    return len(firstFor(domains)) > 0 or bool((toolkit or {}).get("first"))
