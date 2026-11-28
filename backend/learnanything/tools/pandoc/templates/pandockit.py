#shared pieces of the pandoc templates, text escaping, markdown blocks and the job list
import re

#characters that mean something in pandoc markdown, every one is written with a backslash in plain text
specials = set("\\`*_{}[]<>#|$~^@&")
listStart = re.compile(r"^(\s*)(\d+)([.)])(\s)")
ruleLine = re.compile(r"^\s*([-=*_])\1{1,}\s*$")


#plain text made safe for pandoc markdown, nothing the model writes can become markup, a link or a command
def esc(text):
    out = []
    for char in str(text).replace("\r", ""):
        if char in specials:
            out.append("\\" + char)
        else:
            out.append(char)
    lines = []
    for line in "".join(out).split("\n"):
        stripped = line.lstrip()
        if ruleLine.match(line):
            line = line.replace(stripped[:1], "\\" + stripped[:1], 1)
        elif stripped[:1] in ("-", "+", ":", "!"):
            line = line[:len(line) - len(stripped)] + "\\" + stripped
        else:
            line = listStart.sub(r"\1\2\\\3\4", line)
        lines.append(line)
    return "\n".join(lines).strip()


#one line of plain text, new lines become spaces
def oneLine(text):
    return esc(" ".join(str(text).split()))


#a heading of a level
def heading(level, text):
    return "#" * level + " " + oneLine(text) + "\n"


#plain text paragraphs, a blank line starts a new one
def paragraphs(texts):
    out = []
    for text in texts:
        out.append(esc(text) + "\n")
    return out


#a bullet list
def bullets(items):
    lines = []
    for item in items:
        lines.append("- " + oneLine(item))
    return ["\n".join(lines) + "\n"]


#a numbered list
def numbered(items):
    lines = []
    for i in range(len(items)):
        lines.append(f"{i + 1}. " + oneLine(items[i]))
    return ["\n".join(lines) + "\n"]


#display maths, the latex was checked against the allow list by the run file
def formulas(latexList):
    out = []
    for latex in latexList:
        out.append("$$" + str(latex).strip() + "$$\n")
    return out


#a definition list, pandoc draws it as bold terms with indented meanings
def definitions(pairs):
    out = []
    for term, meaning in pairs:
        out.append(oneLine(term) + "\n:   " + oneLine(meaning) + "\n")
    return out


#a pipe table, the first row is the header
def table(rows):
    width = len(rows[0])
    lines = ["| " + " | ".join(cellsOf(rows[0])) + " |", "|" + "---|" * width]
    for row in rows[1:]:
        lines.append("| " + " | ".join(cellsOf(row)) + " |")
    return "\n".join(lines) + "\n"


#the cells of a row as one line of plain text each
def cellsOf(row):
    found = []
    for cell in row:
        text = oneLine(cell)
        if text == "":
            text = "&nbsp;"
        found.append(text)
    return found


#a page break, the vetted lua filter turns it into the right thing for the output format
def pageBreak():
    return "::: {.pagebreak}\n:::\n"


#one job, a name for the file, the markdown text and options for the writer
def job(name, title, parts, author="", date="", **options):
    meta = {"title": title}
    if author:
        meta["author"] = author
    if date:
        meta["date"] = date
    return {"name": name, "markdown": "\n".join(parts), "meta": meta, "options": options}


#the tex of every formula field of a list of items, used by the run file for its check
def collectFormulas(items, key="formulas"):
    found = []
    for item in items:
        found.extend(item.get(key, []))
    return found
