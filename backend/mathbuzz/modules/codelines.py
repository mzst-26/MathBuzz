#code shown on a page, escaped newlines undone, long lines split into one statement each, line references mapped
import re

#a line longer than this is split into its statements
longLine = 100
#the languages whose statements end with a semicolon, and whether the semicolon stays after a split
splitLanguages = {"matlab": True, "octave": True, "m": True, "javascript": True, "js": True, "typescript": True,
                  "ts": True, "java": True, "c": True, "cpp": True, "c++": True, "csharp": True, "python": False,
                  "py": False, "r": False}
commentMarks = {"matlab": "%", "octave": "%", "m": "%", "python": "#", "py": "#", "r": "#"}
#a python line that opens a block, its statements after a semicolon belong to that block
pythonBlock = re.compile(r"^\s*(if|elif|else|for|while|def|class|with|try|except|finally|async|match|case)\b")


#the string rules of each language, the same table as web/src/lib/codeformat.ts
stringRules = {
    "matlab": {"comment": "%", "quotes": "\"'", "escapes": False, "matlabQuote": True},
    "python": {"comment": "#", "quotes": "\"'", "escapes": True, "matlabQuote": False},
    "javascript": {"comment": "//", "quotes": "\"'`", "escapes": True, "matlabQuote": False},
    "r": {"comment": "#", "quotes": "\"'", "escapes": True, "matlabQuote": False},
}
ruleNames = {"matlab": "matlab", "octave": "matlab", "m": "matlab", "python": "python", "py": "python",
             "javascript": "javascript", "js": "javascript", "typescript": "javascript", "ts": "javascript",
             "r": "r"}


#the string rules of a language, python rules when the language is not known
def rulesFor(lang):
    return stringRules[ruleNames.get(lang, "python")]


#true when a quote at i starts a string, in matlab a quote after a name or bracket is the transpose
def startsString(code, i, rules):
    c = code[i]
    if c not in rules["quotes"]:
        return False
    if not rules["matlabQuote"] or c != "'":
        return True
    previous = " "
    if i > 0:
        previous = code[i - 1]
    return previous.isspace() or previous in "([{,;=:+-*/<>&|~!^"


#the index just after the string that starts at i, python triple quotes included
def skipString(code, i, rules):
    q = code[i]
    triple = q * 3
    if rules["escapes"] and q != "`" and code.startswith(triple, i):
        end = code.find(triple, i + 3)
        if end < 0:
            return len(code)
        return end + 3
    j = i + 1
    while j < len(code):
        if rules["escapes"] and code[j] == "\\":
            j += 2
            continue
        if code[j] == q:
            #matlab writes a quote inside a string as two quotes
            if rules["matlabQuote"] and code[j + 1:j + 2] == q:
                j += 2
                continue
            return j + 1
        j += 1
    return j


#code with no real line breaks but backslash n escapes outside its strings gets real line breaks and tabs, escapes
#inside string literals and comments stay as they are
def unescapeCode(code, lang=""):
    if "\n" in code or ("\\n" not in code and "\\t" not in code):
        return code
    rules = rulesFor(lang)
    out = []
    changed = False
    inComment = False
    i = 0
    while i < len(code):
        if code.startswith("\\r\\n", i):
            out.append("\n")
            changed = True
            inComment = False
            i += 4
        elif code.startswith("\\n", i):
            out.append("\n")
            changed = True
            inComment = False
            i += 2
        elif inComment:
            out.append(code[i])
            i += 1
        elif code.startswith("\\t", i):
            out.append("\t")
            changed = True
            i += 2
        elif code.startswith(rules["comment"], i):
            inComment = True
            out.append(code[i])
            i += 1
        elif startsString(code, i, rules):
            end = skipString(code, i, rules)
            out.append(code[i:end])
            i = end
        else:
            out.append(code[i])
            i += 1
    if not changed:
        return code
    return "".join(out)


#true when a quote at this place starts a matlab string and is not a transpose
def matlabQuote(line, i):
    j = i - 1
    while j >= 0 and line[j] == " ":
        j -= 1
    if j < 0:
        return True
    previous = line[j]
    if previous.isalnum() or previous in ")]}._'":
        return False
    return True


#the places of the semicolons of a line that end a statement, not inside strings, brackets or a comment
def statementEnds(line, lang):
    ends = []
    depth = 0
    quote = ""
    comment = commentMarks.get(lang, "//")
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\" and lang not in ("matlab", "octave", "m"):
                i += 2
                continue
            if c == quote:
                quote = ""
        elif line.startswith(comment, i):
            break
        elif c == '"':
            quote = c
        elif c == "'" and (lang not in ("matlab", "octave", "m") or matlabQuote(line, i)):
            quote = c
        elif c == "`" and lang in ("javascript", "js", "typescript", "ts"):
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth = max(0, depth - 1)
        elif c == ";" and depth == 0:
            ends.append(i)
        i += 1
    return ends


#one long line as its statements, each with the indent of the line
def splitLine(line, lang):
    keep = splitLanguages.get(lang)
    if keep is None or len(line) <= longLine:
        return [line]
    if lang in ("python", "py") and pythonBlock.match(line):
        return [line]
    ends = statementEnds(line, lang)
    if not ends:
        return [line]
    indent = line[:len(line) - len(line.lstrip())]
    pieces = []
    start = 0
    for end in ends:
        piece = line[start:end + 1] if keep else line[start:end]
        if piece.strip():
            pieces.append(indent + piece.strip())
        start = end + 1
    rest = line[start:].strip()
    if rest:
        #a trailing comment goes back on the last statement
        if pieces and rest.startswith(commentMarks.get(lang, "//")):
            pieces[-1] = pieces[-1] + " " + rest
        else:
            pieces.append(indent + rest)
    if len(pieces) < 2:
        return [line]
    return pieces


#tidy code for a page, returns the code and the new line numbers of every old line
def tidyCode(code, lang):
    lang = (lang or "").strip().lower()
    text = unescapeCode((code or "").rstrip(), lang)
    lines = text.split("\n")
    out = []
    lineMap = {}
    for k in range(len(lines)):
        numbers = []
        for piece in splitLine(lines[k], lang):
            out.append(piece)
            numbers.append(len(out))
        lineMap[k + 1] = numbers
    return "\n".join(out), lineMap


#old line references in the new numbering, numbers past the end keep their distance from the end
def remapLines(lines, lineMap):
    oldCount = len(lineMap)
    newCount = 0
    for k in lineMap:
        newCount = max(newCount, max(lineMap[k] or [0]))
    out = []
    for n in lines:
        if n in lineMap:
            for m in lineMap[n]:
                if m not in out:
                    out.append(m)
        elif isinstance(n, int) and n > oldCount:
            out.append(n - oldCount + newCount)
        else:
            out.append(n)
    return out


#true when a line map changed any line number
def mapChanged(lineMap):
    for k in lineMap:
        if lineMap[k] != [k]:
            return True
    return False


#the first line holding the match text, or a line whose text is inside the match, None when there is none
def matchLine(lines, match):
    for i in range(len(lines)):
        if match in lines[i]:
            return i + 1
    for i in range(len(lines)):
        stripped = lines[i].strip()
        if stripped and stripped in match:
            return i + 1
    return None


#true when shifting every unresolved reference down by one makes them all fit
def offByOne(unresolved, n):
    flat = []
    for lines in unresolved:
        flat.extend(lines)
    if not flat or max(flat) <= n or max(flat) - 1 > n:
        return False
    for lines in unresolved:
        if not lines:
            continue
        fits = False
        for ln in lines:
            if 1 <= ln - 1 <= n:
                fits = True
        if not fits:
            return False
    return True


#resolve line references, groups are (lines, match), a match wins, an off by one count is shifted
def mapCodeLines(code, groups, log):
    textLines = code.rstrip().splitlines()
    n = len(textLines)
    out = []
    for lines, match in groups:
        m = (match or "").strip()
        hit = None
        if m:
            hit = matchLine(textLines, m)
        if hit:
            count = 1
            if lines:
                count = max(1, len(set(lines)))
            out.append(list(range(hit, min(n, hit + count - 1) + 1)))
        else:
            out.append(None)
    unresolved = []
    for i in range(len(groups)):
        if out[i] is None:
            unresolved.append(groups[i][0])
    shift = 0
    if offByOne(unresolved, n):
        shift = -1
        log.append("code line numbers were off by one: shifted")
    result = []
    for i in range(len(groups)):
        found = out[i]
        if found is None:
            kept = set()
            for ln in groups[i][0]:
                if 1 <= ln + shift <= n:
                    kept.add(ln + shift)
            found = sorted(kept)
        result.append(found)
    return result
