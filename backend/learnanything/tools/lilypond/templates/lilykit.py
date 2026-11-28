#shared pieces of the lilypond templates, our code writes every line of the score, params only fill note names and enums
#the notes of each mode written from c, then moved to the chosen tonic with transpose
modes = {
    "major": "c d e f g a b c",
    "naturalMinor": "c d ees f g aes bes c",
    "harmonicMinor": "c d ees f g aes b c",
    "melodicMinor": "c d ees f g a b c",
    "dorian": "c d ees f g a bes c",
    "mixolydian": "c d e f g a bes c",
    "lydian": "c d e fis g a b c",
    "phrygian": "c des ees f g aes bes c",
}
keyWords = {"major": "\\major", "naturalMinor": "\\minor", "harmonicMinor": "\\minor", "melodicMinor": "\\minor",
            "dorian": "\\dorian", "mixolydian": "\\mixolydian", "lydian": "\\lydian", "phrygian": "\\phrygian"}
#triads and sevenths of a major key written in c
chords = {"I": "<c e g>", "ii": "<d f a>", "iii": "<e g b>", "IV": "<f a c'>", "V": "<g b d'>", "vi": "<a c' e'>",
          "viio": "<b d' f'>", "V7": "<g b d' f'>"}
#the pitch of the c in each clef so the notes sit on the staff
clefStart = {"treble": "c'", "bass": "c", "alto": "c'", "tenor": "c"}
notePattern = r"^[a-g](is|es|isis|eses)?[',]{0,3}(1|2|4|8|16|32)\.?(~)?$|^r(1|2|4|8|16|32)\.?$"


#the score text, a header with the version, a staff and a midi block
def score(music, clef="treble", key="", time="", tempo=0, transposeTo="", title=""):
    lines = ['\\version "2.24.0"', "\\paper { indent = 0\\mm }"]
    if title:
        lines.append('\\header { title = "' + safeTitle(title) + '" tagline = ##f }')
    else:
        lines.append("\\header { tagline = ##f }")
    body = []
    body.append("\\clef " + clef)
    if time:
        body.append("\\time " + time)
    if tempo:
        body.append("\\tempo 4 = " + str(int(tempo)))
    if key:
        body.append("\\key " + key)
    body.append(music)
    staff = "{ " + " ".join(body) + " }"
    if transposeTo:
        staff = "\\transpose c " + transposeTo + " " + staff
    lines.append("\\score { \\new Staff " + staff + " \\layout { } \\midi { } }")
    return "\n".join(lines) + "\n"


#a title with only letters, digits, spaces and a few marks, quotes and backslashes can never get in
def safeTitle(text):
    keep = []
    for char in str(text):
        if char.isalnum() or char in " .,-:'()":
            keep.append(char)
    return "".join(keep).strip()[:60]
