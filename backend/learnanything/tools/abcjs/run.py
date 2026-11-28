#abcjs run file, the browser writes the notation, here we check bars and spell out cadences as numerals
import re

#the length of each duration token in eighth notes
durationEighths = {"w": 8.0, "h": 4.0, "q": 2.0, "e": 1.0, "s": 0.5, "dh": 6.0, "dq": 3.0, "de": 1.5}
#the length of one bar in eighth notes for each time signature
barEighths = {"2/4": 4.0, "3/4": 6.0, "4/4": 8.0, "6/8": 6.0, "3/8": 3.0, "12/8": 12.0}
#the four chord phrase that ends in each cadence, for major and minor keys
cadencePhrases = {
    "major": {"perfect": ["I", "IV", "V", "I"], "plagal": ["I", "V", "IV", "I"], "imperfect": ["I", "IV", "ii", "V"],
              "interrupted": ["I", "IV", "V", "vi"]},
    "minor": {"perfect": ["i", "iv", "V", "i"], "plagal": ["i", "V", "iv", "i"], "imperfect": ["i", "iv", "ii°", "V"],
              "interrupted": ["i", "iv", "V", "VI"]},
}
cadenceNames = {"perfect": "Perfect cadence, V to I", "plagal": "Plagal cadence, IV to I",
                "imperfect": "Imperfect cadence, ending on V", "interrupted": "Interrupted cadence, V to vi"}
octavePattern = re.compile(r"([0-9])$")
#the highest octave a root may have so every interval stays on the keyboard
highestRoot = 6


#the duration part of a note or beat token
def durationOf(token):
    if "/" in token:
        token = token.split("/")[1]
    if token.startswith("r"):
        token = token[1:]
    return durationEighths[token]


#problems of notes that cross a bar line, a student should see whole notes inside each bar
def barProblems(tokens, timeSignature):
    problems = []
    bar = barEighths[timeSignature]
    used = 0.0
    for i in range(len(tokens)):
        length = durationOf(tokens[i])
        if used + length > bar + 0.001:
            problems.append(f"note {i + 1} ({tokens[i]}) crosses the bar line in {timeSignature}, split it or move it")
            used = 0.0
        used += length
        if used >= bar - 0.001:
            used = 0.0
    return problems


#problems of a root that is too high for its intervals or chords
def rootProblems(root):
    match = octavePattern.search(root)
    if match and int(match.group(1)) > highestRoot:
        return [f"the root {root} is too high, use octave {highestRoot} or lower"]
    return []


#the problems the schema cannot see
def check(call, params):
    template = call["template"]
    if template in ("melody", "dictation"):
        return barProblems(params["notes"], params["time"])
    if template == "rhythmDrill":
        return barProblems(params["beats"], params["time"])
    if template in ("intervals", "intervalEarTraining", "arpeggio", "chordQualities"):
        return rootProblems(params["root"])
    return []


#a cadence becomes a progression with its numerals and caption
def buildSpec(call, params, spec):
    if call["template"] != "cadence":
        return spec
    cadence = spec.pop("cadence")
    spec["numerals"] = list(cadencePhrases[spec["mode"]][cadence])
    spec["caption"] = cadenceNames[cadence]
    return spec
