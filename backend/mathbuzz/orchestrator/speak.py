#spoken lines for scenes, the python twin of web/src/kit/speak.js, both sides run the same cases
import re
import unicodedata

#regexes run with re.ASCII so word characters and digits mean what they mean in javascript
asciiFlag = re.ASCII
greek = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ϵ": "epsilon", "ζ": "zeta",
         "η": "eta", "θ": "theta", "κ": "kappa", "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "π": "pi", "ρ": "rho",
         "σ": "sigma", "τ": "tau", "φ": "phi", "ϕ": "phi", "χ": "chi", "ψ": "psi", "ω": "omega", "Γ": "gamma",
         "Δ": "delta", "Θ": "theta", "Λ": "lambda", "Π": "pi", "Σ": "sigma", "Φ": "phi", "Ψ": "psi", "Ω": "omega"}
namedSets = {"A": "actions", "S": "states", "D": "data points", "X": "points", "K": "clusters", "C": "classes"}
operatorWords = [(r"≈", " is about "), (r"≤", " is at most "), (r"≥", " is at least "), (r"≠", " is not "),
                 (r"±", " plus or minus "), (r"×|·|∙", " times "), (r"÷", " divided by "),
                 (r"−|–(?=\s*\d)", " minus "), (r"←|⟵|:=", " becomes "), (r"→|⟶|⇒", " gives "), (r"∈", " in "),
                 (r"∉", " not in "), (r"∞", " infinity "), (r"∝", " is proportional to "),
                 (r"∑|∑", " the sum of "), (r"∏", " the product of "), (r"√", " the square root of "),
                 (r"∇", " the gradient of "), (r"∂", " partial "), (r"∀", " for every "), (r"∃", " there is "),
                 (r"≡", " is the same as "), (r"°", " degrees "), (r"…", ". ")]
superscripts = {"²": " squared", "³": " cubed", "ᵀ": " transpose", "⁻¹": " inverse", "ⁿ": " to the n",
                "⁰": " to the 0", "¹": ""}
allowedChars = re.compile(r"[A-Za-z0-9\s.,;:!?'’\"“”()%\-éèàâêîôûçñüöä]")
functionEnd = re.compile(r"\b(the|an|of|and|or|its|their|than|whose|very|into)\Z", asciiFlag)


#one regex substitution with the ascii flag
def sub(pattern, replacement, text, flags=0):
    return re.sub(pattern, replacement, text, flags=asciiFlag | flags)


#the word for one superscript character
def superText(match):
    return superscripts[match.group(0)]


#a lone function call such as f(x) is read as f of x, a longer word in brackets is left alone
def parenFunction(match):
    name = match.group(1)
    inner = match.group(2)
    whole = match.group(0)
    longWord = re.fullmatch(r"[a-z]{2,}", inner, asciiFlag) is not None and len(inner) > 2
    shortName = re.fullmatch(r"x|t|a|s|k|i|n", inner, asciiFlag) is not None
    spaced = re.match(r"\s", whole[1:2], asciiFlag) is not None
    if longWord and not shortName and spaced:
        return whole
    inner = re.sub(r",\s*", " and ", inner, flags=asciiFlag)
    return name + " of " + inner


#bars around one letter read as the number of things in a set
def setSize(match):
    return "the number of " + namedSets.get(match.group(1), match.group(1))


#bars around a longer text read as its size, unless it is a probability bar
def sizeOf(match):
    value = match.group(1)
    if re.search(r"[A-Za-z]\(", value, asciiFlag) or re.search(r"\s(given)\s", value, asciiFlag):
        return match.group(0)
    return "the size of " + value


#a fraction of two small things is read as one over the other
def fractionText(match):
    bottom = re.sub(r"[()]", "", match.group(2))
    return f"{match.group(1)} over {bottom}"


#a greek letter becomes its name
def greekText(match):
    return " " + greek.get(match.group(0), "") + " "


#turn any maths left in a text into the words a lecturer would say
def speakable(text, part=False):
    t = str(text or "")
    if not t.strip():
        return ""
    t = t.replace("⁻¹", superscripts["⁻¹"])
    t = re.sub(r"[²³ᵀⁿ⁰¹]", superText, t)
    t = unicodedata.normalize("NFKC", t)
    t = sub(r"^\s*(\(?\d{1,2}[.)]\)?|[•▪◦\-*])\s+(?=[A-Za-z])", "", t, re.M)
    t = sub(r"(^|[\s(])\d{1,2}\)\.?\s+(?=[A-Z])", r"\1", t)
    t = sub(r"\b(arg)\s*(max|min)\b", r"arg \2", t, re.I)
    t = sub(r"‖\s*([^‖]{1,40})\s*‖", r"the length of \1", t)
    t = sub(r"\b(the\s+)?\|\s*[A-Za-z]\s*\|\s+(?=[a-z])", "the ", t)
    t = sub(r"\|\s*([A-Za-z])\s*\|", setSize, t)
    t = sub(r"\|\s*([^|]{1,40}?)\s*\|", sizeOf, t)
    t = sub(r"([A-Za-z0-9)])([A-Z]\()", r"\1 \2", t)
    t = sub(r"([Ͱ-Ͽ])\s*\(", r"\1 times (", t)
    t = sub(r"\b([A-Za-z])\s*\(\s*([^()|]{1,24}?)\s*\|\s*([^()]{1,24}?)\s*\)", r"\1 of \2 given \3", t)
    t = sub(r"\b([A-Za-z])\s*\(\s*([^()]{1,24}?)\s*\)", parenFunction, t)
    t = sub(r"\b(\d+|[A-Za-z])\s*/\s*(\d+|[A-Za-z]|\([^)]{1,20}\))(?![\w/])", fractionText, t)
    t = sub(r"([A-Za-z0-9])_\{([^}]{1,20})\}", r"\1 \2", t)
    t = sub(r"([A-Za-z0-9])_\(([^)]{1,20})\)", r"\1 \2", t)
    t = sub(r"([A-Za-z])_([A-Za-z0-9]+)", r"\1 \2", t)
    t = sub(r"\^\{?2\}?", " squared", t)
    t = sub(r"\^\{?3\}?", " cubed", t)
    t = sub(r"\^\{?([^}\s]{1,12})\}?", r" to the power \1", t)
    t = re.sub(r"[Ͱ-Ͽ]", greekText, t)
    t = sub(r" -(?=[A-Za-z])", "-", t)
    for pattern, word in operatorWords:
        t = sub(pattern, word, t)
    t = sub(r"(\S)\s*=\s*(\S)", r"\1 equals \2", t)
    t = sub(r"\s=\s", " equals ", t)
    t = sub(r"(\w|\))\s*\+\s*(?=[\w(])", r"\1 plus ", t)
    t = sub(r"(\w|\))\s+-\s+(?=[\w(])", r"\1 minus ", t)
    t = sub(r"(\w)\s*\*\s*(?=\w)", r"\1 times ", t)
    t = sub(r"(^|[\s(,:])-(?=\d)", r"\1minus ", t)
    t = sub(r"(\d),(\d{3})\b", r"\1\2", t)
    t = sub(r"\s*/\s*", " over ", t)
    t = sub(r"[\[\]{}<>|_^~`#\\$@]", " ", t)
    t = sub(r"\(\s*\)", " ", t)
    t = sub(r"\(\s*([^()]*)\s*\)", r", \1,", t)
    t = sub(r",\s*,", ",", t)
    t = sub(r",\s*([.?!])", r"\1", t)
    t = sub(r"\s+([,.;:?!])", r"\1", t)
    t = sub(r"([,.;:?!])(?=[A-Za-z])", r"\1 ", t)
    t = sub(r"\s{2,}", " ", t).strip()
    t = sub(r"^[,.;:\s]+", "", t)
    t = sub(r"[,;:\s]+\Z", "", t)
    if part:
        return t
    if t and re.match(r"[a-z]", t[0]):
        t = t[0].upper() + t[1:]
    if t and not re.search(r"[.?!]\Z", t):
        t += "."
    return t


#the symbols of a text that the voice cannot read, each once in order
def unreadableChars(text):
    found = []
    for c in text:
        if c in found:
            continue
        if not allowedChars.fullmatch(c):
            found.append(c)
    return found


#problems with one spoken sentence, an empty list means it is fine
def speakIssues(say, where="a spoken line", part=False):
    s = str(say or "").strip()
    out = []
    if not s:
        return [f"{where} is empty"]
    bad = unreadableChars(s)
    if bad:
        shown = " ".join(bad[:5])
        out.append(f"{where} has symbols the voice cannot read ({shown}): write maths as spoken words, e.g. "
                   '"epsilon", "Q of a", "one over N", "the number of actions", "equals", "plus"')
    if re.search(r"\b[A-Za-z]\s*\(\s*\w+\s*\)", s, asciiFlag) and re.search(r"[A-Z]\(", s):
        out.append(f'{where}: write "Q of a", not "Q(a)"')
    if part:
        return out
    if not re.match(r"[\"“(]?[A-Z0-9]", s):
        out.append(f"{where} must start with a capital letter (a full sentence)")
    if not re.search(r"[.?!][\"”)]?\Z", s):
        out.append(f"{where} must end with a full stop or a question mark")
    for sentence in re.split(r"(?<=[.?!])\s+", s):
        w = re.sub(r"[.?!\"”)]+\Z", "", sentence).strip()
        if not w:
            continue
        if len(re.split(r"\s+", w)) < 3:
            out.append(f'{where}: "{w}" is not a sentence (write a full sentence)')
        elif functionEnd.search(w):
            out.append(f'{where}: "{w[-30:]}" breaks off (finish the sentence)')
    return out


#symbols a small model often writes in a spoken line, and the words a voice reads instead
sayWords = [(r"\s*≤\s*", " is at most "), (r"\s*≥\s*", " is at least "), (r"\s*<\s*", " is less than "),
            (r"\s*>\s*", " is more than "), (r"\s*=\s*", " equals "), (r"\s*\+\s*", " plus "),
            (r"\s*[×*·]\s*", " times "), (r"\s*÷\s*", " divided by "), (r"\^\s*2\b", " squared"),
            (r"\^\s*3\b", " cubed"), (r"\s*\^\s*", " to the power of "), (r"\s+[−–]\s+", " minus "),
            (r"(?<=\d)\s*/\s*(?=\d)", " over "), (r"\s*√\s*", " the square root of "), (r"π", "pi"), (r"\$", "")]


#a spoken line with the fixes code can make itself, so the one repair round is kept for real mistakes
def tidySay(say, part=False):
    s = str(say or "").strip()
    if not s:
        return s
    #placeholders like {mean} are kept as they are, only the text around them is tidied
    pieces = re.split(r"(\{[^{}]*\})", s)
    for i in range(0, len(pieces), 2):
        t = pieces[i]
        for pattern, words in sayWords:
            t = re.sub(pattern, words, t)
        pieces[i] = t
    s = re.sub(r"[ \t]{2,}", " ", "".join(pieces)).strip()
    if part or not s:
        return s
    if "a" <= s[0] <= "z":
        s = s[0].upper() + s[1:]
    if not re.search(r"[.?!][\"”)]?\Z", s):
        s = s.rstrip(",;:") + "."
    return s
