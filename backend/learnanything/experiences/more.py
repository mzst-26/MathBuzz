#the visual and playable experiences added for music, biology, maths, programming and art
import re

from .basics import noteName
from .basics import number
from .basics import short
from .basics import texts

artIds = ["heart", "animal-cell", "plant-cell", "neuron", "dna", "lungs", "eye", "brain", "atom", "solar-system"]
guitarShapes = ["C", "G", "D", "A", "E", "Am", "Em", "Dm"]
pitchNames = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
hexPattern = re.compile(r"#[0-9a-fA-F]{6}")
defaultPalette = ["#c0392b", "#e6a817", "#3b78d8", "#2e8b57", "#6b4e9b", "#2b2b2b"]
shapeNames = ["circle", "ellipse", "rect", "triangle", "line", "text"]

moreKinds = {
    "fretboard": {"subjects": ["music"], "use": "pluck a guitar, bass or ukulele fretboard, see chord shapes"},
    "note-map": {"subjects": ["music"], "use": "the same notes on a staff, a piano and a fretboard, with sound"},
    "rhythm-grid": {"subjects": ["music"], "use": "build a drum pattern on a step grid and hear it loop"},
    "sound-lab": {"subjects": ["music", "physics"], "use": "mix harmonics, see the wave and hear the timbre change"},
    "anatomy": {"subjects": ["biology", "health", "chemistry", "physics"],
                "use": "an illustrated organ, cell, atom or planets with tappable parts"},
    "shape-lab": {"subjects": ["maths"], "use": "drag the corners of a shape and watch sides, angles and area"},
    "projectile": {"subjects": ["maths", "physics"], "use": "a game: set angle and speed to hit a target"},
    "dice-lab": {"subjects": ["maths", "coding"], "use": "roll dice or coins and watch the chances take shape"},
    "bit-flipper": {"subjects": ["coding", "maths"], "use": "flip bits and see decimal, hex and letters"},
    "sort-visualiser": {"subjects": ["coding"], "use": "watch a sorting algorithm move bars, counting steps"},
    "pathfinder": {"subjects": ["coding", "maths"], "use": "watch search algorithms find a path across a grid"},
    "colour-lab": {"subjects": ["art"], "use": "mix hue, saturation and lightness and see colour harmonies"},
    "paint-canvas": {"subjects": ["art"], "use": "paint with watercolour, ink or pencil over a composition guide"},
    "sketch-scene": {"subjects": ["art", "biology", "humanities"],
                     "use": "a hand-drawn pencil, watercolour or ink picture of a simple scene that draws itself"},
}

moreShapes = {
    "fretboard": ('{"instrument": "guitar", "frets": 12, "highlight": ["C", "E", "G"], "shape": "C", '
                  '"shapes": ["C", "G", "Am", "F"], "labels": true} (shapes: the chord shapes named in the ask)'),
    "note-map": '{"notes": ["C4", "E4", "G4"], "show": ["staff", "piano", "guitar"]}',
    "rhythm-grid": '{"steps": 16, "bpm": 100, "tracks": [{"name": "kick", "pattern": "x...x...x...x..."}]}',
    "sound-lab": '{"freq": 220, "harmonics": [1, 0, 0, 0, 0, 0]}',
    "anatomy": '{"art": "heart or animal-cell or plant-cell or neuron or dna or lungs or eye or brain or atom or '
               'solar-system", "mode": "explore", "animate": true}',
    "shape-lab": '{"sides": 3, "show": ["sides", "angles", "area"], "goal": {"measure": "area", "value": 12}}',
    "projectile": '{"gravity": 9.8, "targetX": 30, "targetR": 2, "maxSpeed": 30}',
    "dice-lab": '{"mode": "dice", "count": 2}',
    "bit-flipper": '{"bits": 8, "target": 13}',
    "sort-visualiser": '{"algorithms": ["bubble", "insertion", "quick"], "size": 14}',
    "pathfinder": '{"rows": 9, "cols": 14, "walls": [[3, 5], [4, 5]], "start": [4, 1], "goal": [4, 12], '
                  '"algorithms": ["bfs", "astar"]}',
    "colour-lab": '{"hue": 210, "sat": 70, "light": 50, "scheme": "complementary"}',
    "paint-canvas": '{"palette": ["#c0392b", "#e6a817", "#3b78d8"], "brush": "watercolour", "guide": "thirds", '
                    '"prompt": "paint a sky"}',
    "sketch-scene": '{"style": "watercolour", "paper": "#f6f0e2", "title": "...", "items": [{"shape": "circle", '
                    '"x": 50, "y": 40, "w": 20, "h": 20, "colour": "#e6a817", "label": ""}]}',
}


#a flag with a default
def flag(v, default):
    if isinstance(v, bool):
        return v
    return default


#the values of a list that are in an allowed list
def only(v, allowed, most=12):
    out = []
    for x in texts(v, most, 24):
        if x in allowed and x not in out:
            out.append(x)
    return out


def cleanFret(spec):
    instrument = short(spec.get("instrument"), 10)
    if instrument not in ("guitar", "bass", "ukulele"):
        instrument = "guitar"
    shape = short(spec.get("shape"), 3)
    if shape not in guitarShapes:
        shape = ""
    shapes = only(spec.get("shapes"), guitarShapes, 6)
    if shapes and not shape:
        shape = shapes[0]
    return {"instrument": instrument, "frets": int(number(spec.get("frets"), 5, 15, 12)),
            "highlight": only(spec.get("highlight"), pitchNames), "shape": shape, "shapes": shapes,
            "labels": flag(spec.get("labels"), True)}


def cleanMap(spec):
    notes = []
    for n in texts(spec.get("notes"), 6, 4):
        if noteName(n):
            notes.append(n)
    if not notes:
        return None
    show = only(spec.get("show"), ["staff", "piano", "guitar"], 3)
    if not show:
        show = ["staff", "piano", "guitar"]
    return {"notes": notes, "show": show}


def cleanDrums(spec):
    steps = 8 if spec.get("steps") == 8 else 16
    tracks = []
    for t in (spec.get("tracks") or [])[:3]:
        if not isinstance(t, dict) or short(t.get("name"), 6) not in ("kick", "snare", "hat"):
            continue
        pattern = re.sub(r"[^x.]", ".", short(t.get("pattern"), 16))[:steps]
        tracks.append({"name": short(t.get("name"), 6), "pattern": pattern.ljust(steps, ".")})
    if not tracks:
        tracks = [{"name": "kick", "pattern": "x...x...x...x...".ljust(steps, ".")[:steps]},
                  {"name": "snare", "pattern": "....x.......x...".ljust(steps, ".")[:steps]},
                  {"name": "hat", "pattern": "x.x.x.x.x.x.x.x.".ljust(steps, ".")[:steps]}]
    return {"steps": steps, "bpm": int(number(spec.get("bpm"), 50, 180, 100)), "tracks": tracks}


def cleanLab(spec):
    h = []
    for v in (spec.get("harmonics") or [])[:6]:
        h.append(number(v, 0, 1, 0))
    while len(h) < 6:
        h.append(0)
    if sum(h) == 0:
        h[0] = 1
    return {"freq": int(number(spec.get("freq"), 80, 880, 220)), "harmonics": h}


def cleanAnatomy(spec):
    art = short(spec.get("art"), 20)
    if art not in artIds:
        return None
    mode = "quiz" if spec.get("mode") == "quiz" else "explore"
    return {"art": art, "mode": mode, "animate": flag(spec.get("animate"), True)}


def cleanShapeLab(spec):
    show = only(spec.get("show"), ["sides", "angles", "area", "perimeter"], 4)
    if not show:
        show = ["sides", "angles", "area"]
    goal = None
    g = spec.get("goal")
    if isinstance(g, dict) and g.get("measure") in ("area", "perimeter"):
        goal = {"measure": g["measure"], "value": number(g.get("value"), 1, 200, 12)}
    return {"sides": int(number(spec.get("sides"), 3, 5, 3)), "show": show, "goal": goal}


def cleanProjectile(spec):
    return {"gravity": number(spec.get("gravity"), 1, 25, 9.8), "targetX": number(spec.get("targetX"), 10, 50, 30),
            "targetR": number(spec.get("targetR"), 1, 4, 2), "maxSpeed": number(spec.get("maxSpeed"), 15, 40, 30)}


def cleanDice(spec):
    mode = "coin" if spec.get("mode") == "coin" else "dice"
    return {"mode": mode, "count": int(number(spec.get("count"), 1, 3, 2 if mode == "dice" else 1))}


def cleanBits(spec):
    bits = int(number(spec.get("bits"), 3, 8, 8))
    target = spec.get("target")
    if isinstance(target, bool) or not isinstance(target, int) or target < 0 or target >= 2 ** bits:
        target = None
    return {"bits": bits, "target": target}


def cleanSort(spec):
    names = only(spec.get("algorithms"), ["bubble", "selection", "insertion", "quick"], 4)
    if not names:
        names = ["bubble"]
    return {"algorithms": names, "size": int(number(spec.get("size"), 6, 24, 14))}


#true for a whole number that is not a boolean
def isInt(v):
    return isinstance(v, int) and not isinstance(v, bool)


def cleanPath(spec):
    rows = int(number(spec.get("rows"), 6, 12, 9))
    cols = int(number(spec.get("cols"), 8, 16, 14))
    start = [rows // 2, 1]
    goal = [rows // 2, cols - 2]
    walls = []
    for w in (spec.get("walls") or [])[:60]:
        if isinstance(w, list) and len(w) == 2 and isInt(w[0]) and isInt(w[1]):
            if 0 <= w[0] < rows and 0 <= w[1] < cols and w != start and w != goal and w not in walls:
                walls.append(w)
    names = only(spec.get("algorithms"), ["bfs", "dfs", "astar"], 3)
    if not names:
        names = ["bfs", "astar"]
    return {"rows": rows, "cols": cols, "walls": walls, "start": start, "goal": goal, "algorithms": names}


def cleanColour(spec):
    scheme = short(spec.get("scheme"), 24)
    if scheme not in ("complementary", "analogous", "triadic", "split-complementary", "tetradic", "monochrome"):
        scheme = "complementary"
    return {"hue": int(number(spec.get("hue"), 0, 359, 210)), "sat": int(number(spec.get("sat"), 0, 100, 70)),
            "light": int(number(spec.get("light"), 5, 95, 50)), "scheme": scheme}


#a colour in hex, or the default
def colourOf(v, default):
    s = short(v, 7)
    if hexPattern.fullmatch(s):
        return s
    return default


def cleanPaint(spec):
    palette = []
    for c in (spec.get("palette") or [])[:8]:
        if hexPattern.fullmatch(short(c, 7)) and c not in palette:
            palette.append(c)
    if len(palette) < 3:
        palette = defaultPalette
    brush = short(spec.get("brush"), 12)
    if brush not in ("watercolour", "ink", "pencil"):
        brush = "watercolour"
    guide = short(spec.get("guide"), 12)
    if guide not in ("none", "thirds", "golden", "grid", "perspective"):
        guide = "thirds"
    return {"palette": palette, "brush": brush, "guide": guide, "prompt": short(spec.get("prompt"), 160)}


def cleanSketch(spec):
    items = []
    for it in (spec.get("items") or [])[:24]:
        if not isinstance(it, dict) or short(it.get("shape"), 10) not in shapeNames:
            continue
        items.append({"shape": short(it.get("shape"), 10), "x": number(it.get("x"), 0, 100, 50),
                      "y": number(it.get("y"), 0, 100, 50), "w": number(it.get("w"), 1, 100, 20),
                      "h": number(it.get("h"), 1, 100, 20), "colour": colourOf(it.get("colour"), "#c97b5a"),
                      "label": short(it.get("label"), 30)})
    if len(items) < 2:
        return None
    style = short(spec.get("style"), 12)
    if style not in ("sketch", "watercolour", "ink"):
        style = "sketch"
    return {"style": style, "paper": colourOf(spec.get("paper"), "#f6f0e2"), "title": short(spec.get("title"), 60),
            "items": items}


moreCleaners = {
    "fretboard": cleanFret, "note-map": cleanMap, "rhythm-grid": cleanDrums, "sound-lab": cleanLab,
    "anatomy": cleanAnatomy, "shape-lab": cleanShapeLab, "projectile": cleanProjectile, "dice-lab": cleanDice,
    "bit-flipper": cleanBits, "sort-visualiser": cleanSort, "pathfinder": cleanPath, "colour-lab": cleanColour,
    "paint-canvas": cleanPaint, "sketch-scene": cleanSketch,
}
