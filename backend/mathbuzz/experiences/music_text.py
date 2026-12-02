#chords and notes named in the words of an ask, so the settings can match what the learner is told to do
import re

pitchNames = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
flats = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E"}
symbolPattern = re.compile(r"^([A-G][#b]?)(maj7|m7|min7|maj|min|m|dim|aug|sus2|sus4|7)?$")
notePattern = re.compile(r"^([A-G][#b]?)([1-7])?$")
chordSteps = {"": [0, 4, 7], "maj": [0, 4, 7], "m": [0, 3, 7], "min": [0, 3, 7], "dim": [0, 3, 6],
              "aug": [0, 4, 8], "sus2": [0, 2, 7], "sus4": [0, 5, 7], "7": [0, 4, 7, 10], "maj7": [0, 4, 7, 11],
              "m7": [0, 3, 7, 10], "min7": [0, 3, 7, 10]}
qualityWords = {"major": "", "minor": "m", "diminished": "dim", "augmented": "aug", "sus2": "sus2", "sus4": "sus4",
                "dominant 7th": "7", "major 7th": "maj7", "minor 7th": "m7"}
fillers = ["and", "then", "the", "in", "order", "these", "to", "of", "with", "play", "on"]
splitter = re.compile(r"[\s,;/>\-–→]+")


def sharpOf(root):
    return flats.get(root, root)


#the symbol as it is spelled in settings, sharps only
def cleanSymbol(token):
    m = symbolPattern.match(token)
    if not m:
        return None
    return sharpOf(m.group(1)) + (m.group(2) or "")


def noteOfMidi(midi):
    return pitchNames[midi % 12] + str(midi // 12 - 1)


#the notes of a chord symbol, rising from the fourth octave
def chordNotes(symbol):
    m = symbolPattern.match(symbol)
    if not m:
        return []
    root = pitchNames.index(sharpOf(m.group(1)))
    steps = chordSteps[m.group(2) or ""]
    base = 60 + root
    out = []
    for s in steps:
        out.append(noteOfMidi(base + s))
    return out


def midiOfNote(name):
    m = notePattern.match(name)
    if not m:
        return None
    return pitchNames.index(sharpOf(m.group(1))) + (int(m.group(2) or 4) + 1) * 12


#the words that come after the first cue word, up to the end of the sentence
def afterCue(text, cues):
    low = text.lower()
    best = -1
    for cue in cues:
        i = low.find(cue)
        if i >= 0 and (best < 0 or i < best):
            best = i + len(cue)
    if best < 0:
        return []
    rest = text[best:]
    m = re.search(r"\.(\s|$)", rest)
    if m:
        rest = rest[:m.start()]
    out = []
    for t in splitter.split(rest):
        if t:
            out.append(t)
    return out


#the chord symbols listed in an ask, in order, like "Play the chords C, G, Am, F"
def chordsIn(ask):
    found = []
    for t in afterCue(ask, ["chords", "chord", "progression", "triads", "triad"]):
        sym = cleanSymbol(t.strip(":()\"'"))
        if sym:
            found.append(sym)
        elif found and t.lower() not in fillers:
            break
    low = ask.lower()
    if not found and re.search(r"chord|triad", low):
        for m in re.finditer(r"\b([A-G][#b]?) (major|minor|diminished|augmented|sus2|sus4)\b", ask):
            found.append(sharpOf(m.group(1)) + qualityWords[m.group(2)])
    if not found and re.search(r"chord|triad", low):
        #the symbols may come before the word chords, as in "try Bb and Eb chords"
        i = low.find("chord")
        for t in splitter.split(ask[:i]):
            sym = cleanSymbol(t)
            if sym and t != "A":
                found.append(sym)
    return found[:8]


#the notes of a named scale, like C major or A minor, one octave up
def scaleIn(ask):
    m = re.search(r"\b([A-G][#b]?) (major|minor) scale", ask)
    if not m:
        return []
    root = pitchNames.index(sharpOf(m.group(1)))
    steps = [0, 2, 4, 5, 7, 9, 11, 12]
    if m.group(2) == "minor":
        steps = [0, 2, 3, 5, 7, 8, 10, 12]
    out = []
    for x in steps:
        out.append(noteOfMidi(60 + root + x))
    return out


#the notes listed in an ask, like "Play the notes C4 E4 G4", a bare letter means the fourth octave
def notesIn(ask):
    found = []
    tokens = afterCue(ask, ["notes", "note", "scale", "arpeggio"])
    for t in tokens:
        t = t.strip(":()\"'")
        m = notePattern.match(t)
        if m and (m.group(2) or len(t) <= 2):
            found.append(sharpOf(m.group(1)) + (m.group(2) or "4"))
            continue
        if t.lower() in fillers or not found:
            continue
        break
    return found[:8]
