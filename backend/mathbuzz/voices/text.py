#text for the server voices, cleaning, length caps and sentence chunks cut the same way as web/src/lib/voice.ts
import re
import unicodedata

#the most text one /api/tts request may carry
maxChars = 1200
#the longest chunk spoken at once, as in voice.ts
maxSentence = 220
abbreviationPattern = re.compile(r"\b(?:e\.g|i\.e|vs|etc|Dr|Mr|Mrs|Ms|Fig|Eq|Eqs|cf|No|approx)\.$", re.IGNORECASE)
#split after . ! ? or … and any closing quotes or brackets when a capital, digit, quote or bracket follows
splitPattern = re.compile(r"(?<=[.!?…])([\"”’)\]]*)\s+(?=[A-Z0-9\"“(«])")
onlyPunctuation = re.compile(r"^[.!?…\s]+$")
spacePattern = re.compile(r"\s+")
#unicode categories that are never spoken, control, format, surrogate, private and unassigned
droppedCategories = ("Cc", "Cf", "Cs", "Co", "Cn")
#places a long first sentence may be cut so speech starts sooner
clauseMarks = (", ", "; ", ": ", " – ", " — ")


#drop control and format characters, keep ordinary spaces collapsed, normalise to NFC
def cleanText(text):
    if text is None:
        text = ""
    text = unicodedata.normalize("NFC", str(text))
    out = []
    for ch in text:
        if ch in "\t\n\r":
            out.append(" ")
            continue
        if unicodedata.category(ch) in droppedCategories:
            continue
        out.append(ch)
    joined = "".join(out)
    return spacePattern.sub(" ", joined).strip()


#the text between sentence ends, before abbreviations are joined back
def rawPieces(text):
    pieces = []
    last = 0
    for match in splitPattern.finditer(text):
        pieces.append(text[last:match.start()] + match.group(1))
        last = match.end()
    pieces.append(text[last:])
    return pieces


#where to cut a piece that is too long, a clause boundary first, else a space, else the limit
def cutPoint(piece, maxLen):
    cut = max(piece.rfind(", ", 0, maxLen + 2), piece.rfind("; ", 0, maxLen + 2), piece.rfind(": ", 0, maxLen + 2))
    if cut < maxLen / 3:
        cut = piece.rfind(" ", 0, maxLen + 1)
    if cut < 1:
        cut = maxLen
    return cut


#split into sentences, abbreviations and decimals kept together, no chunk longer than maxLen
def splitSentences(text, maxLen=maxSentence):
    if text is None:
        text = ""
    flat = spacePattern.sub(" ", str(text)).strip()
    if not flat:
        return []
    out = []
    for piece in rawPieces(flat):
        piece = piece.strip()
        if not piece or onlyPunctuation.match(piece):
            continue
        #e.g. and Dr. end a piece but not a sentence
        if out and abbreviationPattern.search(out[-1]):
            out[-1] = out[-1] + " " + piece
            continue
        while len(piece) > maxLen:
            cut = cutPoint(piece, maxLen)
            out.append(piece[:cut + 1].strip())
            piece = piece[cut + 1:].strip()
        if piece:
            out.append(piece)
    return out


#cut a long first sentence at a clause boundary near maxLen so speech starts sooner
def firstShort(chunks, maxLen=90):
    if not chunks or len(chunks[0]) <= maxLen:
        return chunks
    first = chunks[0]
    cut = -1
    for mark in clauseMarks:
        cut = max(cut, first.rfind(mark, 0, maxLen + len(mark)))
    if cut < 25:
        return chunks
    out = [first[:cut + 1].strip(), first[cut + 1:].strip()]
    out.extend(chunks[1:])
    return out


#the chunks one request is spoken in
def chunksForSpeech(text):
    return firstShort(splitSentences(cleanText(text)))
