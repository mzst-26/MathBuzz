#structure aware chunks for teaching and citation, a chunk never crosses a heading, a slide or a document
import re


#aim for 300 to 700 tokens per chunk, never more than about 1000
chunkTarget = 550
chunkMax = 1000
minMerge = 120
wordPattern = re.compile(r"\w+|[^\w\s]")


#a rough token count, about three quarters of a token per word or symbol, good enough for budgets
def countTokens(text):
    return max(1, int(len(wordPattern.findall(text)) * 0.75))


#a piece of text with its heading, its page range and its size
class Chunk:

    def __init__(self, text, heading, page, pageEnd, tokens):
        self.text = text
        self.heading = heading
        self.page = page
        self.pageEnd = pageEnd
        self.tokens = tokens


#true when a block starts a code fence or a display formula
def isFenced(block):
    return block.lstrip().startswith(("```", "$$"))


#true when the line ends the fence that is open
def closesFence(fence, stripped):
    if fence == "```":
        return stripped.startswith("```")
    return stripped.endswith("$$")


#split text into paragraphs, code fences and display formulas stay in one piece
def paragraphs(text):
    found = []
    buffer = []
    fence = None
    for line in text.split("\n"):
        stripped = line.strip()
        if fence:
            buffer.append(line)
            if closesFence(fence, stripped):
                found.append("\n".join(buffer))
                buffer = []
                fence = None
            continue
        if stripped.startswith("```") or stripped.startswith("$$"):
            if buffer:
                found.append("\n".join(buffer))
                buffer = []
            buffer.append(line)
            if stripped.startswith("$$") and len(stripped) > 4 and stripped.endswith("$$"):
                found.append("\n".join(buffer))
                buffer = []
                continue
            if stripped.startswith("```"):
                fence = "```"
            else:
                fence = "$$"
            continue
        if not stripped:
            if buffer:
                found.append("\n".join(buffer))
                buffer = []
        else:
            buffer.append(line)
    if buffer:
        found.append("\n".join(buffer))
    return found


#pdf text often has no blank lines, so a very long paragraph is cut at line ends
def cutLongParagraphs(found):
    final = []
    for block in found:
        if countTokens(block) > chunkMax and not isFenced(block):
            current = []
            for line in block.split("\n"):
                current.append(line)
                if countTokens("\n".join(current)) >= chunkTarget:
                    final.append("\n".join(current))
                    current = []
            if current:
                final.append("\n".join(current))
        else:
            final.append(block)
    return final


#the blocks of a text
def blocks(text):
    return cutLongParagraphs(paragraphs(text))


#cut a text with no structure at word boundaries
def splitHard(text):
    out = []
    current = []
    for word in text.split(" "):
        current.append(word)
        if countTokens(" ".join(current)) >= chunkTarget:
            out.append(" ".join(current))
            current = []
    if current:
        out.append(" ".join(current))
    return out


#the smallest and biggest page of a list of pages, None when there are none
def pageRange(pages):
    known = []
    for page in pages:
        if page:
            known.append(page)
    if not known:
        return None, None
    return min(known), max(known)


#a chunk from (block, page) parts
def makeChunk(parts, heading):
    texts = []
    pages = []
    for text, page in parts:
        texts.append(text)
        pages.append(page)
    joined = "\n\n".join(texts).strip()
    first, last = pageRange(pages)
    return Chunk(joined, heading, first, last, countTokens(joined))


#group consecutive page units with the same heading into sections, a slide is a section of its own
def groupSections(units):
    sections = []
    for unit in units:
        if not unit.text.strip():
            continue
        if sections and not unit.slide and not sections[-1][0].slide and sections[-1][0].heading == unit.heading:
            sections[-1].append(unit)
        else:
            sections.append([unit])
    return sections


#the (block, page) stream of a section, blocks that are still too long are cut hard
def blockStream(section):
    stream = []
    for unit in section:
        for block in blocks(unit.text):
            if countTokens(block) > chunkMax and not isFenced(block):
                for piece in splitHard(block):
                    stream.append((piece, unit.page))
            else:
                stream.append((block, unit.page))
    return stream


#the tokens of a list of parts
def partTokens(parts):
    total = 0
    for text, page in parts:
        total += countTokens(text)
    return total


#a small last chunk is merged into the one before it when both share the heading
def mergeTail(chunks, current, currentTokens, heading):
    previous = chunks.pop()
    texts = [previous.text]
    pages = [previous.page, previous.pageEnd]
    for text, page in current:
        texts.append(text)
        pages.append(page)
    merged = "\n\n".join(texts)
    first, last = pageRange(pages)
    chunks.append(Chunk(merged, heading, first, last, countTokens(merged)))


#chunks of one text section
def chunkSection(section, chunks):
    heading = section[0].heading
    current = []
    currentTokens = 0
    for block, page in blockStream(section):
        size = countTokens(block)
        if current and currentTokens + size > chunkTarget and currentTokens >= minMerge:
            chunks.append(makeChunk(current, heading))
            lastText, lastPage = current[-1]
            #a short last block is repeated at the start of the next chunk as a small overlap
            if countTokens(lastText) < 80:
                current = [(lastText, lastPage)]
            else:
                current = []
            currentTokens = partTokens(current)
        current.append((block, page))
        currentTokens += size
    if not current:
        return
    small = currentTokens < minMerge
    if chunks and small and chunks[-1].heading == heading and chunks[-1].tokens + currentTokens <= chunkMax:
        mergeTail(chunks, current, currentTokens, heading)
    else:
        chunks.append(makeChunk(current, heading))


#cut units into chunks
def chunkUnits(units):
    chunks = []
    for section in groupSections(units):
        first = section[0]
        if first.slide:
            text = first.text.strip()
            pieces = [text]
            if countTokens(text) > chunkMax:
                pieces = splitHard(text)
            for piece in pieces:
                chunks.append(Chunk(piece, first.heading, first.page, first.page, countTokens(piece)))
            continue
        chunkSection(section, chunks)
    return chunks
