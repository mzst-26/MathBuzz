#markdown, plain text and notebook files become units
import json
import re
from pathlib import Path

from .units import Extracted
from .units import Unit


#the heading path of a stack of headings keyed by level
def headingPath(stack):
    names = []
    for level in sorted(stack):
        if stack[level]:
            names.append(stack[level])
    return " > ".join(names)


#remove the headings below a level when a new heading of that level starts
def dropDeeper(stack, level):
    for deeper in list(stack):
        if deeper > level:
            del stack[deeper]


#the first level one heading of a markdown text
def markdownTitle(raw):
    match = re.search(r"^#\s+(.+)$", raw, re.M)
    if match:
        return match.group(1).strip()
    return ""


#split markdown at its headings, headings inside code fences are text
def markdownUnits(raw):
    units = []
    stack = {}
    buffer = []
    inCode = False
    for line in raw.splitlines():
        if line.strip().startswith("```"):
            inCode = not inCode
        match = None
        if not inCode:
            match = re.match(r"^(#{1,4})\s+(.+?)\s*#*$", line)
        if match:
            flushMarkdown(units, stack, buffer)
            level = len(match.group(1))
            stack[level] = match.group(2)
            dropDeeper(stack, level)
        else:
            buffer.append(line)
    flushMarkdown(units, stack, buffer)
    return units


#turn the collected lines into a unit
def flushMarkdown(units, stack, buffer):
    text = "\n".join(buffer).strip()
    if text:
        units.append(Unit(text, heading=headingPath(stack), extractor="markdown"))
    buffer.clear()


#a text file is one unit named after the file
def plainUnits(raw, heading):
    text = raw.replace("\r\n", "\n").strip()
    if not text:
        return []
    return [Unit(text, heading=heading, extractor="text")]


#a jupyter notebook as markdown with the code in fences
def readNotebook(raw, filename):
    notebook = json.loads(raw)
    parts = []
    for cell in notebook.get("cells", []):
        source = "".join(cell.get("source", []))
        if cell.get("cell_type") == "code":
            parts.append("```\n" + source + "\n```")
        else:
            parts.append(source)
    return Extracted("notebook", Path(filename).stem, 0, markdownUnits("\n\n".join(parts)))
