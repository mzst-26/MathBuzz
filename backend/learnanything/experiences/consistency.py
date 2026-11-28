#makes the settings of an experience say what its ask says, so "play C, G, Am, F" never shows C, E, G
import re

from .music_text import chordNotes
from .music_text import chordsIn
from .music_text import notesIn
from .music_text import scaleIn

artWords = [("solar", "solar-system"), ("planet", "solar-system"), ("plant cell", "plant-cell"),
            ("animal cell", "animal-cell"), ("neuron", "neuron"), ("heart", "heart"), ("lung", "lungs"),
            ("brain", "brain"), ("eye", "eye"), ("dna", "dna"), ("atom", "atom"), ("cell", "animal-cell")]
sortWords = [("bubble", "bubble"), ("selection", "selection"), ("insertion", "insertion"), ("quick", "quick")]
pathWords = [("breadth", "bfs"), ("bfs", "bfs"), ("depth", "dfs"), ("dfs", "dfs"), ("a*", "astar"),
             ("a star", "astar"), ("astar", "astar")]
sideWords = [("triangle", 3), ("quadrilateral", 4), ("square", 4), ("rectangle", 4), ("pentagon", 5), ("hexagon", 6)]
schemeWords = ["complementary", "analogous", "triad", "split", "monochrome"]


#the words of the ask and the step it sits in, the ask first
def firstChords(ask, context):
    found = chordsIn(ask)
    if not found:
        found = chordsIn(context)
    return found


#a note group for each chord symbol
def chordGroups(chords):
    out = []
    for c in chords:
        out.append({"label": c, "notes": chordNotes(c)})
    return out


#true when the words of the ask name the drawing with this id
def mentions(low, art):
    for w, a in artWords:
        if a == art and w in low:
            return True
    return False


def fixInstrument(spec, ask, context):
    chords = firstChords(ask, context)
    if chords:
        spec["sequence"] = chordGroups(chords)
        spec["highlight"] = []
        return True
    notes = notesIn(ask) or scaleIn(ask)
    if notes:
        spec["highlight"] = notes
        spec["sequence"] = []
        return True
    return False


def fixChords(spec, ask, context):
    chords = firstChords(ask, context)
    if chords:
        spec["chords"] = chords
        return True
    return False


def fixFret(spec, ask, context):
    chords = firstChords(ask, context)
    shapes = []
    for c in chords:
        if c in ("C", "G", "D", "A", "E", "Am", "Em", "Dm"):
            shapes.append(c)
    if shapes:
        spec["shapes"] = shapes
        spec["shape"] = shapes[0]
        return True
    return False


def fixMap(spec, ask, context):
    notes = notesIn(ask) or scaleIn(ask)
    if notes:
        spec["notes"] = notes[:6]
        return True
    return False


def fixAnatomy(spec, ask, context):
    low = ask.lower()
    current = str(spec.get("art", ""))
    for word, art in artWords:
        if word in low:
            if art != current and not mentions(low, current):
                spec["art"] = art
                return True
            return False
    return False


def fixBits(spec, ask, context):
    m = re.search(r"\b(?:make|show|reach|set|write|get|enter|represent)\b[^0-9]{0,24}\b(\d{1,3})\b", ask.lower())
    if not m:
        return False
    target = int(m.group(1))
    if target != spec.get("target"):
        spec["target"] = target
        bits = int(spec.get("bits") or 8)
        while target >= 2 ** bits and bits < 8:
            bits += 1
        spec["bits"] = max(bits, 4)
        return True
    return False


def fixShape(spec, ask, context):
    low = ask.lower()
    changed = False
    sides = []
    for w, n in sideWords:
        if w in low:
            sides.append(n)
    if len(set(sides)) == 1 and spec.get("sides") != sides[0]:
        spec["sides"] = sides[0]
        changed = True
    m = re.search(r"\b(area|perimeter)\b[^0-9]{0,12}(\d+(?:\.\d+)?)", low)
    if m:
        goal = {"measure": m.group(1), "value": float(m.group(2))}
        if spec.get("goal") != goal:
            spec["goal"] = goal
            changed = True
    return changed


def fixColour(spec, ask, context):
    low = ask.lower()
    for w in schemeWords:
        if w in low and spec.get("scheme") != w:
            spec["scheme"] = w
            return True
    return False


def fixSort(spec, ask, context):
    low = ask.lower()
    found = []
    for w, name in sortWords:
        if w in low and name not in found:
            found.append(name)
    if found and set(found) - set(spec.get("algorithms") or []):
        spec["algorithms"] = found
        return True
    return False


def fixPath(spec, ask, context):
    low = ask.lower()
    found = []
    for w, name in pathWords:
        if w in low and name not in found:
            found.append(name)
    if found and set(found) - set(spec.get("algorithms") or []):
        spec["algorithms"] = found
        return True
    return False


def fixDice(spec, ask, context):
    low = ask.lower()
    if "coin" in low and "dice" not in low and spec.get("mode") != "coin":
        spec["mode"] = "coin"
        return True
    if re.search(r"\bdi(?:c)?e\b", low) and "coin" not in low and spec.get("mode") != "dice":
        spec["mode"] = "dice"
        return True
    return False


def fixMetronome(spec, ask, context):
    low = ask.lower()
    changed = False
    m = re.search(r"(\d{2,3})\s*bpm", low)
    if m and spec.get("bpm") != int(m.group(1)):
        spec["bpm"] = int(m.group(1))
        changed = True
    t = re.search(r"\b(\d)/(?:4|8)\b", low)
    if t and spec.get("beats") != int(t.group(1)):
        spec["beats"] = int(t.group(1))
        changed = True
    return changed


def fixLab(spec, ask, context):
    m = re.search(r"(\d{2,4})\s*hz", ask.lower())
    if m and spec.get("freq") != int(m.group(1)):
        spec["freq"] = int(m.group(1))
        return True
    return False


def fixPlayback(spec, ask, context):
    chords = firstChords(ask, context)
    if chords:
        spec["expected"] = chordGroups(chords)
        return True
    notes = notesIn(ask) or scaleIn(ask)
    if notes:
        spec["expected"] = []
        for n in notes:
            spec["expected"].append({"label": n, "notes": [n]})
        return True
    return False


fixers = {"instrument": fixInstrument, "chord-explorer": fixChords, "fretboard": fixFret, "note-map": fixMap,
          "anatomy": fixAnatomy, "bit-flipper": fixBits, "shape-lab": fixShape, "colour-lab": fixColour,
          "sort-visualiser": fixSort, "pathfinder": fixPath, "dice-lab": fixDice, "metronome": fixMetronome,
          "rhythm-grid": fixMetronome, "sound-lab": fixLab, "play-back": fixPlayback}


#a copy of the spec corrected to match the ask, and the kinds that were corrected are noted in the log
def reconcile(kind, spec, ask, context="", log=None):
    out = dict(spec)
    fix = fixers.get(kind)
    if fix is None or not ask:
        return out
    if fix(out, ask, context or ""):
        if log is not None:
            log.append(f"changed the {kind} settings to match its ask")
    return out
