#helpers for the section writer, steps carry source references and an uncertainty flag
#a marked step gets sources (a list of references, each with id, kind, title, url and trust) and uncertain (a bool)
#and uncertainNote (a short text, only when uncertain)
import importlib
import re

markPattern = re.compile(r"\[(\d{1,2})\]")


#the short reference of a source, this is what a step stores
def sourceRef(source):
    return {"id": str(source.get("id", "")), "kind": source.get("kind", "document"), "title": source.get("title", ""),
            "url": source.get("url", ""), "trust": source.get("trust", "uncertain")}


#true when a source stands behind a statement, the model alone does not
def isEstablished(source):
    return source.get("kind") != "model" and source.get("trust") == "established"


#one line of text with no line breaks, cut to a length
def oneLine(text, limit):
    words = str(text).split()
    return " ".join(words)[:limit]


#the numbered list of sources a writer prompt shows, the number is what the writer cites as [n]
def catalogText(sources, limit=8):
    lines = []
    n = 1
    for source in sources[:limit]:
        if source.get("kind") == "model":
            continue
        #a web title or address can be any length and hold line breaks, both are cut so the prompt stays small
        where = oneLine(source.get("url") or source.get("label") or "", 200)
        title = oneLine(source.get("title", ""), 120)
        lines.append(f"[{n}] {title} {where}".strip())
        n += 1
    if not lines:
        return "No sources. Mark every factual statement as uncertain."
    rule = "Cite a source as [n] after the statement it supports. A statement without a citation is uncertain."
    return "Sources\n" + "\n".join(lines) + "\n" + rule


#the sources a catalog numbers, in the same order as catalogText
def numbered(sources, limit=8):
    found = []
    for source in sources[:limit]:
        if source.get("kind") != "model":
            found.append(source)
    return found


#the references that the [n] marks of a text point to, each once
def refsInText(text, sources, limit=8):
    listed = numbered(sources, limit)
    refs = []
    seen = {}
    for match in markPattern.finditer(text or ""):
        n = int(match.group(1))
        if n < 1 or n > len(listed):
            continue
        ref = sourceRef(listed[n - 1])
        if ref["id"] not in seen:
            seen[ref["id"]] = True
            refs.append(ref)
    return refs


#the text without its [n] marks, for showing the step
def stripMarks(text):
    return markPattern.sub("", text or "").replace("  ", " ").strip()


#mark a step from its text, the step is changed and also returned, factual false leaves a step unmarked as certain
def markStep(step, sources, factual=True):
    text = ""
    for block in step.get("blocks", []):
        if isinstance(block, dict) and block.get("type") == "md":
            text += " " + str(block.get("text", ""))
    refs = refsInText(text, sources)
    established = False
    for ref in refs:
        for source in sources:
            if str(source.get("id")) == ref["id"] and isEstablished(source):
                established = True
    step["sources"] = refs
    step["uncertain"] = False
    step.pop("uncertainNote", None)
    if factual and not established:
        step["uncertain"] = True
        step["uncertainNote"] = "No source stands behind this step. Check it before relying on it."
    return step


#flag a step as uncertain with a reason
def markUncertain(step, note):
    step["uncertain"] = True
    step["uncertainNote"] = str(note)[:200]
    return step


#how many steps of a section are established, uncertain or not marked
def sectionTrust(section):
    counts = {"established": 0, "uncertain": 0, "unmarked": 0}
    for step in section.get("steps", []):
        if "uncertain" not in step:
            counts["unmarked"] += 1
        elif step["uncertain"]:
            counts["uncertain"] += 1
        else:
            counts["established"] += 1
    return counts


#register sources of a section with the knowledge graph when it exists, returns how many were registered
def registerSources(db, spaceId, sectionId, sources):
    try:
        knowledge = importlib.import_module("learnanything.knowledge")
    except ImportError:
        return 0
    adder = getattr(knowledge, "addSource", None)
    if adder is None:
        return 0
    count = 0
    for source in sources:
        item = {"kind": source.get("kind", "document"), "title": source.get("title", ""),
                "url": source.get("url", ""), "chunkIds": source.get("chunkIds", []),
                "trust": source.get("trust", "uncertain")}
        try:
            adder(db, spaceId, sectionId, item)
            count += 1
        except Exception:
            continue
    return count
