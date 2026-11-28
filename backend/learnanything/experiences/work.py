#experiences where the learner makes something and shows it, a played passage or a drawn or written piece of work
from .basics import noteName
from .basics import number
from .basics import short
from .basics import texts

workKinds = {
    "play-back": {"subjects": ["music"], "use": "the learner plays the passage on a real instrument or sings, the "
                                                "microphone listens and says whether it matches"},
    "show-work": {"subjects": ["art", "maths", "coding", "biology", "chemistry", "physics", "writing"],
                  "use": "the learner shows a sketch, a photo of handwork or a screenshot and gets feedback on it"},
}

workShapes = {
    "play-back": ('{"prompt": "play these chords", "expected": [{"label": "C", "notes": ["C4", "E4", "G4"]}], '
                  '"tempo": 80} (expected: the notes or chords of the ask, in order, one entry each)'),
    "show-work": ('{"brief": "what to make or show", "criteria": ["what a good piece has", "another"], '
                  '"mode": "photo or sketch or both", "subject": "art"}'),
}


#the passage a learner is to play, one entry per note or chord
def cleanPlayback(spec):
    expected = []
    items = spec.get("expected")
    if isinstance(items, list):
        for item in items[:12]:
            if not isinstance(item, dict):
                continue
            notes = []
            for n in texts(item.get("notes"), 6, 4):
                if noteName(n):
                    notes.append(n)
            if notes:
                expected.append({"label": short(item.get("label"), 12) or notes[0], "notes": notes})
    if not expected:
        return None
    return {"prompt": short(spec.get("prompt"), 160), "expected": expected,
            "tempo": int(number(spec.get("tempo"), 40, 200, 80))}


#a piece of work to show, a photo, a quick sketch or both, judged against a few criteria
def cleanShowWork(spec):
    criteria = texts(spec.get("criteria"), 6, 100)
    brief = short(spec.get("brief"), 240)
    if not brief and not criteria:
        return None
    if not criteria:
        criteria = ["It matches the brief", "It is clear and tidy"]
    mode = short(spec.get("mode"), 8)
    if mode not in ("photo", "sketch", "both"):
        mode = "both"
    return {"brief": brief, "criteria": criteria, "mode": mode, "subject": short(spec.get("subject"), 40)}


workCleaners = {"play-back": cleanPlayback, "show-work": cleanShowWork}
