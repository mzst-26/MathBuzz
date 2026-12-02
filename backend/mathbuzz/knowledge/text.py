#plain text views of a stored section for the knowledge nodes, cheap and deterministic
import re

from ..core.text import loadJson

textBlocks = ("md", "note", "warn", "worked", "goal")
boldDefinition = re.compile(r"\*\*([^*\n]{2,60})\*\*\s*(?:is|are|means|refers to|=|:|-)\s+([^.\n]{10,220})")
numberPattern = re.compile(r"-?\d+(?:\.\d+)?")
wordPattern = re.compile(r"[a-z][a-z0-9]{2,}")
stopWords = {"the", "and", "for", "that", "this", "with", "from", "are", "was", "has", "have", "its", "into", "than",
             "then", "which", "when", "where", "each", "every", "one", "can", "not", "but", "any", "all", "you"}


#a short plain text without markdown marks cut to a length
def shorten(text, limit):
    plain = re.sub(r"[*_`#>]", "", str(text or ""))
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) <= limit:
        return plain
    return plain[:limit - 1].rstrip() + "…"


#the key of a term, lower case words only
def termKey(term):
    return " ".join(wordPattern.findall(str(term).lower()) or [str(term).lower().strip()])


#every text of a section in reading order
def sectionTexts(section):
    out = []
    for step in section.get("steps") or []:
        for block in step.get("blocks") or []:
            if block.get("type") in textBlocks and block.get("text"):
                out.append(str(block["text"]))
    return out


#the summary of a section, its own summary, its lead or the start of its first text
def summaryOf(section):
    for key in ("summary", "lead"):
        if section.get(key):
            return shorten(section[key], 240)
    texts = sectionTexts(section)
    if texts:
        return shorten(texts[0], 240)
    return ""


#the concept ids the steps of a section teach, in order
def conceptsOf(section):
    out = []
    for step in section.get("steps") or []:
        cid = step.get("concept_id")
        if cid and cid not in out:
            out.append(cid)
    return out


#the terms a section defines, from term lists of blocks and from bold definitions, as (term, meaning) pairs
def termsOf(section):
    found = {}
    for step in section.get("steps") or []:
        for block in step.get("blocks") or []:
            for item in block.get("terms") or []:
                if item.get("term") and item.get("meaning"):
                    found.setdefault(termKey(item["term"]), (str(item["term"]), shorten(item["meaning"], 220)))
    for text in sectionTexts(section):
        for match in boldDefinition.finditer(text):
            found.setdefault(termKey(match.group(1)), (shorten(match.group(1), 60), shorten(match.group(2), 220)))
    return found


#the numbers in a text as a set of texts
def numbersIn(text):
    return set(numberPattern.findall(str(text)))


#the content words of a text without very common ones
def contentWords(text):
    words = set()
    for word in wordPattern.findall(str(text).lower()):
        if word not in stopWords:
            words.add(word)
    return words


#all text of a section in one lower case string, for finding mentions of other sections
def fullText(section):
    return " ".join(sectionTexts(section)).lower()


#the pages of the units of a space, ordered, as (unit row, page dict) pairs
def spacePages(db, spaceId):
    out = []
    for unit in db.all("SELECT * FROM units WHERE space_id=? ORDER BY position", (spaceId,)):
        page = loadJson(unit["page_json"], None)
        if isinstance(page, dict):
            out.append((unit, page))
    return out
