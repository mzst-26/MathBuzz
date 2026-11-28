#the interactive experiences a lesson step can hold, with the subjects they suit and how a spec is cleaned
import re

from .basics import noteName
from .basics import number
from .basics import short
from .basics import texts
from .consistency import reconcile
from .music_text import cleanSymbol
from .more import moreCleaners
from .more import moreKinds
from .more import moreShapes
from .work import workCleaners
from .work import workKinds
from .work import workShapes

noteNames = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
chordQualities = ["major", "minor", "diminished", "augmented", "sus2", "sus4", "dominant7", "major7", "minor7"]
intervalNames = ["unison", "minor 2nd", "major 2nd", "minor 3rd", "major 3rd", "perfect 4th", "tritone",
                 "perfect 5th", "minor 6th", "major 6th", "minor 7th", "major 7th", "octave"]
mathNames = ["sin", "cos", "tan", "exp", "log", "sqrt", "abs", "pi", "e", "x"]

#subjects each kind suits, the planner and the creator read these
kinds = {
    "instrument": {"subjects": ["music"], "use": "play notes on a keyboard, see the notes of a scale or chord"},
    "chord-explorer": {"subjects": ["music"], "use": "hear and see how chord qualities are built from a root"},
    "ear-trainer": {"subjects": ["music"], "use": "hear an interval or chord and name it"},
    "metronome": {"subjects": ["music"], "use": "feel tempo and beats per bar"},
    "labelled-image": {"subjects": ["biology", "medicine", "geography", "art", "engineering"],
                       "use": "explore or quiz the labelled parts of a picture"},
    "process-stepper": {"subjects": ["biology", "chemistry", "history", "computing", "engineering", "any"],
                        "use": "walk through the stages of a process one at a time"},
    "predict-reveal": {"subjects": ["any"], "use": "commit to a prediction, then see what really happens"},
    "sort": {"subjects": ["any"], "use": "put items into the right groups"},
    "order": {"subjects": ["any"], "use": "put steps or events in the right order"},
    "match": {"subjects": ["any"], "use": "match each term with its meaning"},
    "function-explorer": {"subjects": ["maths", "physics", "economics", "machine learning"],
                          "use": "move sliders and watch a graph change"},
}

#words that point a subject name at one of the subject groups above
subjectWords = {
    "music": ["music", "piano", "guitar", "harmony", "chord", "scale", "rhythm", "song", "melody"],
    "biology": ["biology", "anatomy", "cell", "organ", "physiology", "botany", "plant", "animal", "heart", "brain"],
    "medicine": ["medicine", "nursing", "clinical", "health"],
    "chemistry": ["chemistry", "molecule", "reaction", "atom"],
    "maths": ["math", "algebra", "calculus", "geometry", "statistics", "trigonometry", "function", "equation"],
    "physics": ["physics", "motion", "force", "wave", "energy"],
    "geography": ["geography", "map", "country", "climate"],
    "history": ["history", "war", "empire", "revolution"],
    "computing": ["programming", "computer", "algorithm", "software", "python", "code"],
    "machine learning": ["machine learning", "regression", "neural", "classifier", "clustering"],
    "economics": ["economics", "market", "price", "demand"],
}


#a maths expression made only of numbers, operators, brackets and known names
def safeExpr(expr, params):
    s = short(expr, 120)
    if not s:
        return ""
    if not re.fullmatch(r"[0-9a-z_.+\-*/^() ]+", s):
        return ""
    for w in re.findall(r"[a-z_]+", s):
        if w not in mathNames and w not in params:
            return ""
    return s


#a list of named note groups, a chord progression to play in order
def cleanSequence(v):
    out = []
    if not isinstance(v, list):
        return out
    for item in v[:8]:
        if not isinstance(item, dict):
            continue
        notes = []
        for n in texts(item.get("notes"), 6, 4):
            if noteName(n):
                notes.append(n)
        if notes:
            out.append({"label": short(item.get("label"), 12) or notes[0], "notes": notes})
    return out


#the keyboard range that holds every given note, from a C
def keyboardRange(names, start, octaves):
    midis = []
    for n in names:
        midis.append(midiOfName(n))
    if not midis:
        return start, octaves
    low = min(midis + [midiOfName(start)])
    high = max(midis)
    low = low - low % 12
    span = -(-(high - low) // 12)
    return "C" + str(low // 12 - 1), int(min(3, max(1, span)))


def midiOfName(n):
    return noteNames.index(n[:-1]) + (int(n[-1]) + 1) * 12


#a piano spec
def cleanInstrument(spec):
    octaves = int(number(spec.get("octaves"), 1, 3, 2))
    start = noteName(spec.get("start")) or "C4"
    marks = []
    for n in texts(spec.get("highlight"), 12, 4):
        if noteName(n):
            marks.append(n)
    sequence = cleanSequence(spec.get("sequence"))
    every = list(marks)
    for item in sequence:
        every.extend(item["notes"])
    start, octaves = keyboardRange(every, start, octaves)
    return {"instrument": "piano", "octaves": octaves, "start": start, "highlight": marks, "sequence": sequence}


#a chord explorer spec, chords named in the ask are listed by symbol
def cleanChords(spec):
    root = short(spec.get("root"), 2)
    if root not in noteNames:
        root = "C"
    qualities = []
    for q in texts(spec.get("qualities"), 9, 12):
        if q in chordQualities:
            qualities.append(q)
    if not qualities:
        qualities = ["major", "minor"]
    chords = []
    for c in texts(spec.get("chords"), 8, 6):
        if cleanSymbol(c):
            chords.append(cleanSymbol(c))
    return {"root": root, "qualities": qualities, "chords": chords}


#an ear trainer spec, intervals or chord qualities to name
def cleanEar(spec):
    mode = "interval"
    if spec.get("mode") == "chord":
        mode = "chord"
    allowed = intervalNames
    if mode == "chord":
        allowed = chordQualities
    items = []
    for x in texts(spec.get("items"), 8, 16):
        if x in allowed:
            items.append(x)
    #too few choices falls back to a small starter set
    if len(items) < 2 and mode == "interval":
        items = ["minor 3rd", "major 3rd", "perfect 5th"]
    if len(items) < 2 and mode == "chord":
        items = ["major", "minor"]
    return {"mode": mode, "items": items, "rounds": int(number(spec.get("rounds"), 3, 12, 5))}


#a metronome spec
def cleanMetronome(spec):
    return {"bpm": int(number(spec.get("bpm"), 30, 240, 90)), "beats": int(number(spec.get("beats"), 2, 7, 4))}


#a picture is only kept when it comes from the local media library or an allowed open-licence host
def cleanImage(spec):
    src = short(spec.get("src"), 400)
    #the page only shows pictures served by this computer, Commons pictures are saved there first
    if not re.fullmatch(r"/api/media/file/m_[a-z0-9]{6,40}", src):
        return None
    labels = []
    for x in (spec.get("labels") or [])[:20]:
        if not isinstance(x, dict):
            continue
        text = short(x.get("text"), 60)
        if not text:
            continue
        labels.append({"x": number(x.get("x"), 0, 100, 50), "y": number(x.get("y"), 0, 100, 50), "text": text,
                       "detail": short(x.get("detail"), 240)})
    if len(labels) < 2:
        return None
    credit = short(spec.get("credit"), 200)
    if not credit:
        return None
    mode = "explore"
    if spec.get("mode") == "quiz":
        mode = "quiz"
    return {"src": src, "alt": short(spec.get("alt"), 160) or "Labelled picture", "labels": labels,
            "credit": credit, "mode": mode}


#a process with at least two stages
def cleanStepper(spec):
    steps = []
    for x in (spec.get("steps") or [])[:12]:
        if isinstance(x, dict) and short(x.get("title"), 80):
            steps.append({"title": short(x.get("title"), 80), "text": short(x.get("text"), 400)})
    if len(steps) < 2:
        return None
    return {"steps": steps}


#a prediction with options and what really happens
def cleanPredict(spec):
    options = texts(spec.get("options"), 5, 120)
    question = short(spec.get("question"), 300)
    reveal = short(spec.get("reveal"), 600)
    if len(options) < 2 or not question or not reveal:
        return None
    correct = int(number(spec.get("correct"), 0, len(options) - 1, 0))
    return {"question": question, "options": options, "correct": correct, "reveal": reveal}


#items that go into named groups
def cleanSort(spec):
    buckets = texts(spec.get("buckets"), 4, 40)
    items = []
    for x in (spec.get("items") or [])[:12]:
        if isinstance(x, dict) and short(x.get("bucket"), 40) in buckets and short(x.get("text"), 80):
            items.append({"text": short(x.get("text"), 80), "bucket": short(x.get("bucket"), 40)})
    if len(buckets) < 2 or len(items) < 3:
        return None
    return {"buckets": buckets, "items": items}


#items listed in their right order
def cleanOrder(spec):
    items = texts(spec.get("items"), 8, 100)
    if len(items) < 3:
        return None
    return {"items": items}


#terms paired with their meanings
def cleanMatch(spec):
    pairs = []
    for x in (spec.get("pairs") or [])[:8]:
        if isinstance(x, dict) and short(x.get("left"), 60) and short(x.get("right"), 140):
            pairs.append({"left": short(x.get("left"), 60), "right": short(x.get("right"), 140)})
    if len(pairs) < 3:
        return None
    return {"pairs": pairs}


#a graph with up to four sliders
def cleanFunction(spec):
    params = []
    names = []
    for p in (spec.get("params") or [])[:4]:
        if not isinstance(p, dict):
            continue
        name = short(p.get("name"), 2)
        if not re.fullmatch(r"[a-d]|[k-n]|[p-w]", name) or name in names:
            continue
        low = number(p.get("min"), -100, 100, -5)
        high = number(p.get("max"), low + 0.1, 100.1, low + 10)
        value = number(p.get("value"), low, high, low)
        step = number(p.get("step"), 0.01, 10, 0.1)
        names.append(name)
        params.append({"name": name, "min": low, "max": high, "value": value, "step": step})
    expr = safeExpr(spec.get("expr"), names)
    if not expr:
        return None
    xmin = number(spec.get("xmin"), -1000, 999, -10)
    xmax = number(spec.get("xmax"), xmin + 1, 1000, xmin + 20)
    return {"expr": expr, "params": params, "xmin": xmin, "xmax": xmax}


cleaners = {
    "instrument": cleanInstrument, "chord-explorer": cleanChords, "ear-trainer": cleanEar,
    "metronome": cleanMetronome, "labelled-image": cleanImage, "process-stepper": cleanStepper,
    "predict-reveal": cleanPredict, "sort": cleanSort, "order": cleanOrder, "match": cleanMatch,
    "function-explorer": cleanFunction,
}


#an experience block from a draft, None when its kind is unknown or its spec cannot be used
def cleanExperience(e, log=None, context=""):
    if not isinstance(e, dict):
        return None
    kind = short(e.get("kind"), 30)
    spec = e.get("spec")
    if kind not in cleaners or not isinstance(spec, dict):
        if log is not None:
            log.append(f"dropped an experience of unknown kind {kind}")
        return None
    spec = reconcile(kind, spec, short(e.get("ask"), 160), context, log)
    clean = cleaners[kind](spec)
    if not clean:
        if log is not None:
            log.append(f"dropped a {kind} experience with an unusable spec")
        return None
    out = {"kind": kind, "spec": clean, "ask": short(e.get("ask"), 160)}
    return out


#the subject groups a subject name belongs to
def subjectGroups(subject):
    s = (subject or "").lower()
    groups = []
    for g in subjectWords:
        for w in subjectWords[g]:
            if w in s:
                groups.append(g)
                break
    return groups


#the experience kinds that suit a subject, the subject specific ones first
def pickExperience(subject, concept="", level="simple", budget=3):
    groups = subjectGroups(subject + " " + concept)
    picked = []
    for k in kinds:
        for g in groups:
            if g in kinds[k]["subjects"] and k not in picked:
                picked.append(k)
    for k in kinds:
        if "any" in kinds[k]["subjects"] and k not in picked:
            picked.append(k)
    #a harder step gets the deeper kinds first
    if level == "harder" and "predict-reveal" in picked:
        picked.remove("predict-reveal")
        picked.insert(0, "predict-reveal")
    return picked[:budget]


#one line per kind for a model prompt
def guideLines(kindsWanted):
    lines = []
    for k in kindsWanted:
        lines.append(f"{k}: {kinds[k]['use']}")
    return "\n".join(lines)


#the spec shape of each kind, told to the model
specShapes = {
    "instrument": ('{"octaves": 1-3, "start": "C4", "highlight": ["C4", "E4", "G4"], "sequence": [{"label": "C", '
                   '"notes": ["C4", "E4", "G4"]}]} (highlight for one set of notes, sequence for chords or notes '
                   'played in order; list the chords the ask names)'),
    "chord-explorer": ('{"root": "C", "qualities": ["major", "minor", "diminished"], "chords": ["C", "G", "Am", '
                       '"F"]} (chords, when the ask names chords)'),
    "ear-trainer": '{"mode": "interval" or "chord", "items": ["major 3rd", "perfect 5th"], "rounds": 5}',
    "metronome": '{"bpm": 90, "beats": 4}',
    "labelled-image": ('{"src": "/api/media/...", "credit": "...", '
                       '"labels": [{"x": 0-100, "y": 0-100, "text": "", "detail": ""}]}'),
    "process-stepper": '{"steps": [{"title": "", "text": ""}]}',
    "predict-reveal": '{"question": "", "options": ["", ""], "correct": 0, "reveal": "what really happens and why"}',
    "sort": '{"buckets": ["", ""], "items": [{"text": "", "bucket": ""}]}',
    "order": '{"items": ["first", "second", "third"]}',
    "match": '{"pairs": [{"left": "term", "right": "meaning"}]}',
    "function-explorer": ('{"expr": "a*sin(b*x)", "params": [{"name": "a", "min": 0, "max": 5, "value": 1, '
                          '"step": 0.1}], "xmin": -10, "xmax": 10}'),
}

kinds.update(moreKinds)
kinds.update(workKinds)
cleaners.update(moreCleaners)
cleaners.update(workCleaners)
specShapes.update(moreShapes)
specShapes.update(workShapes)


#the rule that offers the model a few widgets that suit this subject and section
def experienceRule(subject, heading, level="simple"):
    picked = pickExperience(subject, heading, level, 4)
    lines = []
    for k in picked[:3]:
        #a labelled picture needs a found picture first, the media library adds it
        if k == "labelled-image":
            continue
        lines.append(f"- {k}: {kinds[k]['use']}; spec {specShapes[k]}")
    return ("Interactive: when doing beats reading, add at most one experience block: type experience, "
            "experience {kind, spec, ask}, ask is one short line telling the student what to try. "
            "Kinds that suit this section:\n" + "\n".join(lines))
