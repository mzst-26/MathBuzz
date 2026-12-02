#the numbered sources in a prompt and the citation marks in a reply
import re

from ..ai.fence import fence
from ..ingest.chunking import countTokens

sourceTokens = 3500
citePattern = re.compile(r"(\s?)\[(\d+(?:\s*,\s*\d+)*)\]")
numberPattern = re.compile(r"\d+")


#the numbered sources text and the references for the interface, the text stays within the token budget
def formatSources(hits):
    if not hits:
        return "", []
    used = 0
    parts = []
    refs = []
    number = 0
    for hit in hits:
        number += 1
        text = hit.text
        tokens = countTokens(text)
        if used + tokens > sourceTokens:
            keep = int(len(text) * (sourceTokens - used) / max(tokens, 1))
            text = text[:max(200, keep)]
        heading = ""
        if hit.heading:
            heading = " — " + hit.heading
        parts.append(f"[{number}] {hit.citeLabel()}{heading}\n{text}")
        refs.append({"n": number, "chunk_id": hit.chunkId, "document_id": hit.documentId, "label": hit.citeLabel(),
                     "heading": hit.heading, "page": hit.page, "excerpt": hit.text[:280]})
        used += countTokens(text)
        if used >= sourceTokens:
            break
    wrapped, tag = fence("\n\n".join(parts), "SOURCES")
    return wrapped, refs


#the source numbers a reply cites, sorted
def citedNumbers(text):
    numbers = set()
    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text):
        for found in numberPattern.findall(group):
            numbers.add(int(found))
    return sorted(numbers)


#drop citation marks that point at sources that were not supplied
def cleanCitations(text, sourceCount):

    def replace(match):
        kept = []
        for found in numberPattern.findall(match.group(2)):
            number = int(found)
            if 1 <= number <= sourceCount:
                kept.append(str(number))
        if not kept:
            return ""
        return match.group(1) + "[" + ", ".join(kept) + "]"

    return citePattern.sub(replace, text)
