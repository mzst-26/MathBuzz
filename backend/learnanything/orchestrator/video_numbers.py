#checks on what a video says, numbers must come from the content, plus symbols, fluency and the note of the student
import math
import re

numberPattern = re.compile(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?%?")
symbolPattern = re.compile(r"[Ͱ-Ͽ∀-⋿←-⇿⨀-⫿√∞≈≤≥±×÷∂∇∑∏∫]")
#everyday words that need no support from the content
commonWords = set("""about above across after again against all almost also always among another answer any anything are
around away back based because become becomes been before begin being below best better between big both bottom bring
build built but call called can case change changes check choose clear close come comes common compare could count
data does doing done down each easy either else end enough even every example examples fact far fast few find first
follow following for from full gets give given gives goes going good great half happen happens hard have here high
higher how idea ideas important into just keep kind know large last later least left less let like line little look
looks lot low lower made main make makes many mean means meaning might more most move much must near need needs never
new next number numbers often once one only other others over part parts picture place plain point points put quite
rather really result results right same says second see seen shows side simple simply since small some something step
steps still such sure take takes tell than that their them then there these they thing things think third this those
three through time times today together too top true turn turns twice two under until used uses using value values
very want way ways well were what when where which while whole why will with within without word words work works
would write written your notice remember imagine suppose start starts read reads say said goal question questions recap
understand understanding explain explains shown slowly quick quickly short long equals plus minus over divided squared
power""".split())
stopWords = set("the and for with that this from are was were has have had not but its into than then them they their "
                "there these those you your our out who whom whose".split())


#the number tokens of a text, such as 4, 0.5, 95%, 1/3 and 10,000
def numberTokens(s):
    out = []
    for x in numberPattern.findall(str(s or "")):
        if re.search(r"\d", x):
            out.append(re.sub(r"\s+", "", x))
    return out


#the values one number token can stand for, a percentage is also its fraction and a fraction its parts
def numberValues(tok):
    t = str(tok).replace("−", "-")
    t = re.sub(r",(?=\d{3}\b)", "", t).replace(",", "")
    pct = t.endswith("%")
    if pct:
        t = t[:-1]
    vals = []
    fr = re.fullmatch(r"(-?\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)", t)
    if fr:
        a = float(fr.group(1))
        b = float(fr.group(2))
        if b:
            vals.append(a / b)
        vals.append(a)
        vals.append(b)
    else:
        try:
            vals.append(float(t))
        except ValueError:
            pass
    if pct:
        for v in list(vals):
            vals.append(v / 100)
    out = []
    for v in vals:
        if math.isfinite(v):
            out.append(v)
    return out


#how many decimals a number token is written with
def decimalsOf(tok):
    m = re.search(r"\.(\d+)$", str(tok).rstrip("%"))
    if m:
        return len(m.group(1))
    return 0


#the numbers a video may use, those of the content plus extras such as code computed results
class Allowed:

    def __init__(self, texts=(), extra=None):
        self.values = set()
        self.addText(texts)
        for v in extra or []:
            self.values.add(float(v))

    #add every number of a text or a list of texts
    def addText(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        for s in texts:
            for t in numberTokens(s):
                self.values.update(numberValues(t))

    #a copy with more numbers, values that are not numbers are skipped
    def plus(self, extra):
        a = Allowed()
        a.values = set(self.values)
        for v in extra:
            try:
                f = float(str(v).replace("−", "-"))
            except (TypeError, ValueError):
                continue
            if math.isfinite(f):
                a.values.add(f)
        return a



#true when two numbers are equal within rounding noise
def closeTo(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


#true when a number token is one of the allowed numbers, or a rounded form of one at the precision written
def numberAllowed(tok, allowed):
    vals = numberValues(tok)
    if not vals:
        return True
    d = decimalsOf(tok)
    pct = str(tok).endswith("%")
    main = vals[0]
    for v in allowed.values:
        for x in vals:
            if closeTo(x, v):
                return True
        if not float(v).is_integer():
            f = 10 ** d
            if closeTo(round(v * f) / f, main):
                return True
            if pct and closeTo(round(v * 100 * f) / f, main):
                return True
    return False


#the number tokens of a text that are not allowed
def badNumbers(text, allowed):
    out = []
    for t in numberTokens(text):
        if not numberAllowed(t, allowed):
            out.append(t)
    return out


#true when value would be accepted as, or is a rounded form of, the answer written as aTok
def answerClose(v, aTok):
    for a in numberValues(aTok)[:1]:
        if abs(v - a) <= max(abs(a) * 0.01, 1e-9):
            return True
        d = decimalsOf(aTok)
        if d >= 1 and closeTo(round(v, d), a):
            return True
    return False


#true when one stated number token gives away the answer a
def tokenGivesAway(t, a, av):
    vals = numberValues(t)
    if not vals:
        return False
    main = vals[0]
    d = decimalsOf(t)
    pct = str(t).endswith("%")
    cands = [main]
    if pct:
        cands.append(main / 100)
    #a rounded form counts when it keeps the answer precision, or at least two decimals
    rounded = d >= 1 and (d >= 2 or d >= decimalsOf(a))
    for c in cands:
        if abs(c - av[0]) <= max(abs(av[0]) * 0.01, 1e-9):
            return True
    if rounded and closeTo(round(av[0], d), main):
        return True
    return bool(pct and closeTo(round(av[0] * 100, d), main))


#the answer keys of the page that a scene gives away, by a number it states or a value its code computes
def answerHits(tokens, computed, answers):
    hits = []
    for a in answers:
        av = numberValues(a)[:1]
        if not av:
            continue
        found = False
        for t in tokens:
            if tokenGivesAway(t, a, av):
                found = True
                break
        if not found:
            for v in computed:
                if math.isfinite(v) and answerClose(v, a):
                    found = True
                    break
        if found:
            hits.append(a)
    return list(dict.fromkeys(hits))


#every run of n words of a text
def shingles(s, n=5):
    w = re.sub(r"[^a-z0-9\s]", " ", str(s or "").lower()).split()
    out = set()
    for i in range(0, max(0, len(w) - n + 1)):
        out.add(" ".join(w[i:i + n]))
    return out


#true when the text repeats any n word run of any of the other texts
def sharesRun(text, others, n=5):
    sh = shingles(text, n)
    if not sh:
        return False
    for o in others:
        if sh & shingles(o, n):
            return True
    return False


#a text as lower case words with single spaces
def normWords(s):
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", str(s or "").lower()).split())


#the maths symbols of a text
def symbolsOf(s):
    return set(symbolPattern.findall(str(s or "")))


#the first five letters of a word, used to compare words loosely
def stem(w):
    return re.sub(r"[^a-z]", "", w.lower())[:5]


#true when a word of the narration looks garbled
def isGarbled(t, srcRaw):
    if t in srcRaw:
        return False
    if re.search(r"[a-z][A-Z]", re.sub(r"^[^A-Za-z]+", "", t)):
        return True
    if re.search(r"[A-Za-z]{19,}", t):
        return True
    return bool(re.search(r"[A-Za-z]\d|\d[A-Za-z]{2,}", re.sub(r"^\d+(st|nd|rd|th)$", "", t)))


#how garbled and how grounded a narration is, as shares between 0 and 1
def fluency(narration, source):
    toks = []
    for t in str(narration or "").split():
        if t:
            toks.append(t)
    srcStems = set()
    for w in re.findall(r"[A-Za-z]+", source):
        srcStems.add(stem(w))
    srcRaw = set(source.split())
    garbled = 0
    for t in toks:
        if isGarbled(t, srcRaw):
            garbled += 1
    content = []
    for w in re.findall(r"[A-Za-z]{4,}", narration or ""):
        if w.lower() not in stopWords:
            content.append(w.lower())
    grounded = 0
    for w in content:
        if w in commonWords or stem(w) in srcStems:
            grounded += 1
    garbledShare = 0.0
    if toks:
        garbledShare = garbled / len(toks)
    groundedShare = 1.0
    if content:
        groundedShare = grounded / len(content)
    return {"garbled": garbledShare, "grounded": groundedShare}


#the rules of a note, a pattern and the instruction it gives
noteRules = [
    (r"draw|visual|picture|diagram|design|image|show|table|list|bullet",
     "Make the picture itself show how it works; every spoken line must change the picture."),
    (r"clear|confus|understand|lost|hard|complicated|unclear|get it",
     "Explain more slowly: one small step per line, everyday words first."),
    (r"fast|quick|rush", "Slow down: shorter sentences, one idea each."),
    (r"slow|long|boring|repeat", "Be shorter and more direct."),
    (r"wrong|incorrect|mistake|error|not true", "Check every fact and number against the content."),
    (r"context|why|relat|connect|bigger picture", "Say why this matters and how it connects to the scene before."),
    (r"example|number", "Use the content's own worked numbers."),
    (r"one (idea|step)|step by step|at a time", "One idea only, revealed one step at a time."),
]


#the note of the student turned into instructions, the note itself is never narration
def noteDirectives(note):
    n = (note or "").lower()
    if not n.strip():
        return []
    out = []
    for pattern, directive in noteRules:
        if re.search(pattern, n):
            out.append(directive)
    if not out:
        return ["Make it clearer and simpler than before."]
    return out


#true when the text repeats any five word run of the note of the student
def echoesNote(text, note):
    if not note:
        return False
    return bool(shingles(note) & shingles(text))


#the sentences of a text
def splitSentences(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    out = []
    for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])", s):
        if x.strip():
            out.append(x.strip())
    return out


#a text cut to n characters at a word boundary
def clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) <= n:
        return s
    cut = s[:n - 1]
    sp = cut.rfind(" ")
    if sp > n * 0.5:
        cut = cut[:sp]
    return cut.rstrip(",;:") + "…"
