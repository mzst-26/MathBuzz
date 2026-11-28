#the lint functions, each judges one section draft dict against one checkable rule
import re

#units a worked line or answer may carry, a number must come right before one
unitWords = ["m", "cm", "mm", "km", "nm", "s", "ms", "min", "h", "kg", "g", "mg", "N", "kN", "J", "kJ", "MJ", "eV",
             "W", "kW", "V", "mV", "A", "mA", "ohm", "ohms", "C", "K", "Pa", "kPa", "atm", "Hz", "kHz", "mol",
             "M", "L", "mL", "ml", "dm3", "cm3", "m3", "T", "rad", "%"]
unitPattern = re.compile(r"\d\s*(°C|Ω|m/s\^?2?|m s\^?-[12]|(" + "|".join(unitWords) + r"))(?![A-Za-z])")
quotePattern = re.compile(r"[\"“]([^\"“”]{12,400})[\"”]")
#the most lines and characters a teaching code block may have
maxCodeLine = 80
maxCodeLines = 25
#visual kinds that show stages of a process
stageKinds = ("cycle", "process", "sequence")


#the verdict of one lint
def verdict(passed, detail, applies=True):
    return {"passed": passed, "applies": applies, "detail": detail}


#a lint that does not apply to this section counts as passed
def notApplicable(detail):
    return verdict(True, detail, False)


#every block of a section in reading order
def allBlocks(section):
    blocks = []
    for step in section.get("steps", []):
        for block in step.get("blocks", []):
            blocks.append(block)
    return blocks


#every visual of a section, the panel and the visuals inside blocks
def allVisuals(section):
    visuals = []
    panel = section.get("panel")
    if isinstance(panel, dict) and panel.get("kind", "none") != "none":
        visuals.append(panel)
    for block in allBlocks(section):
        visual = block.get("visual")
        if block.get("type") == "visual" and isinstance(visual, dict) and visual.get("kind", "none") != "none":
            visuals.append(visual)
    return visuals


#the position of the first block of a type, or -1
def firstIndex(blocks, blockType):
    for i in range(len(blocks)):
        if blocks[i].get("type") == blockType:
            return i
    return -1


#a worked example comes before the first equation, numbers before notation
def workedBeforeNotation(section, context):
    blocks = allBlocks(section)
    equation = firstIndex(blocks, "equation")
    if equation < 0:
        return notApplicable("no equation")
    worked = firstIndex(blocks, "worked")
    if worked < 0 or worked > equation:
        return verdict(False, "an equation appears before any worked example")
    return verdict(True, "worked example first")


#a worked example comes before the first check
def workedBeforeCheck(section, context):
    blocks = allBlocks(section)
    check = firstIndex(blocks, "check")
    if check < 0:
        return notApplicable("no check")
    if firstIndex(blocks, "worked") < 0 and firstIndex(blocks, "equation") < 0:
        return notApplicable("no calculation in this section")
    worked = firstIndex(blocks, "worked")
    if worked < 0 or worked > check:
        return verdict(False, "a check comes before any worked example")
    return verdict(True, "worked example before the first check")


#every equation has a spoken reading
def equationsSpoken(section, context):
    count = 0
    for block in allBlocks(section):
        if block.get("type") != "equation":
            continue
        count += 1
        if not str(block.get("say", "")).strip():
            return verdict(False, "an equation has no spoken reading")
    if count == 0:
        return notApplicable("no equation")
    return verdict(True, f"{count} equations read aloud")


#no two steps in a row without a check
def checkEveryTwoSteps(section, context):
    steps = section.get("steps", [])
    if len(steps) < 2:
        return notApplicable("one step")
    gap = 0
    for step in steps:
        hasCheck = False
        for block in step.get("blocks", []):
            if block.get("type") == "check":
                hasCheck = True
        if hasCheck:
            gap = 0
        else:
            gap += 1
        if gap >= 2:
            return verdict(False, "two steps in a row have no check")
    return verdict(True, "a check every one or two steps")


#every multiple choice option has feedback that names the misconception
def mcqFeedback(section, context):
    count = 0
    for block in allBlocks(section):
        if block.get("type") != "check" or block.get("check_type", "mcq") != "mcq":
            continue
        count += 1
        options = block.get("options", [])
        feedback = block.get("option_feedback", [])
        if len(feedback) < len(options):
            return verdict(False, "an mcq option has no feedback")
        for i in range(len(options)):
            if i != block.get("correct", 0) and not str(feedback[i]).strip():
                return verdict(False, "a wrong option has empty feedback")
    if count == 0:
        return notApplicable("no mcq")
    return verdict(True, f"{count} mcq with feedback")


#the code texts of a section, code blocks and staged code visuals
def codeTexts(section):
    texts = []
    for block in allBlocks(section):
        if block.get("type") == "code" and block.get("code"):
            texts.append(block["code"])
    for visual in allVisuals(section):
        if visual.get("kind") == "code" and visual.get("code"):
            texts.append(visual["code"])
    return texts


#teaching code has short lines and short blocks
def codeLinesShort(section, context):
    texts = codeTexts(section)
    if not texts:
        return notApplicable("no code")
    for code in texts:
        lines = code.split("\n")
        if len(lines) > maxCodeLines:
            return verdict(False, f"a code block has {len(lines)} lines, at most {maxCodeLines}")
        for line in lines:
            if len(line) > maxCodeLine:
                return verdict(False, f"a code line has {len(line)} characters, at most {maxCodeLine}")
    return verdict(True, f"{len(texts)} code blocks within limits")


#every coding exercise has hidden tests
def codeHasTests(section, context):
    count = 0
    for block in allBlocks(section):
        if block.get("type") != "exercise":
            continue
        count += 1
        tests = block.get("tests", [])
        if len(tests) == 0:
            return verdict(False, "an exercise has no tests")
    if count == 0:
        return notApplicable("no exercise")
    return verdict(True, f"{count} exercises with tests")


#a staged code panel has two to six stages
def codeStaged(section, context):
    count = 0
    for visual in allVisuals(section):
        if visual.get("kind") != "code":
            continue
        count += 1
        stages = len(visual.get("stages", []))
        if stages < 2 or stages > 6:
            return verdict(False, f"a code panel has {stages} stages, it needs 2 to 6")
    if count == 0:
        return notApplicable("no code panel")
    return verdict(True, "code taught in stages")


#the student predicts before writing code, a check comes before the first exercise
def predictBeforeWrite(section, context):
    blocks = allBlocks(section)
    if not codeTexts(section) and firstIndex(blocks, "exercise") < 0:
        return notApplicable("no code")
    check = firstIndex(blocks, "check")
    if check < 0:
        return verdict(False, "code without a predict question")
    exercise = firstIndex(blocks, "exercise")
    if exercise >= 0 and exercise < check:
        return verdict(False, "an exercise comes before any predict question")
    return verdict(True, "predict first")


#every worked line carries a unit after its numbers
def unitsPresent(section, context):
    count = 0
    for block in allBlocks(section):
        if block.get("type") != "worked":
            continue
        count += 1
        text = str(block.get("text", "")) + " " + str(block.get("result", "")) + " " + str(block.get("say", ""))
        if unitPattern.search(text) is None:
            return verdict(False, "a worked line has no unit")
    if count == 0:
        return notApplicable("no worked line")
    return verdict(True, f"{count} worked lines with units")


#predict observe explain, the first interactive thing of the section is a question
def predictFirst(section, context):
    for block in allBlocks(section):
        kind = block.get("type")
        if kind == "check":
            return verdict(True, "the section opens with a prediction")
        if kind in ("visual", "worked", "equation"):
            return verdict(False, "a result is shown before the student predicts")
    return verdict(False, "no prediction question")


#the items of a stage visual
def stageCount(visual):
    kind = visual.get("kind")
    if kind == "cycle":
        return len(visual.get("nodes", []))
    if kind == "process":
        return len(visual.get("steps", []))
    return len(visual.get("items", []))


#process and cycle visuals have at most seven stages
def stagesMax7(section, context):
    count = 0
    for visual in allVisuals(section):
        if visual.get("kind") not in stageKinds:
            continue
        count += 1
        if stageCount(visual) > 7:
            return verdict(False, "a process visual has more than 7 stages")
    if count == 0:
        return notApplicable("no process visual")
    return verdict(True, "stages within 7")


#timelines have at most ten events
def timelineMax10(section, context):
    count = 0
    for visual in allVisuals(section):
        if visual.get("kind") != "sequence":
            continue
        count += 1
        if len(visual.get("items", [])) > 10:
            return verdict(False, "a timeline has more than 10 events")
    if count == 0:
        return notApplicable("no timeline")
    return verdict(True, "timelines within 10 events")


#the new words of a section, from vocab blocks and the terms of any block
def newWords(section):
    words = []
    for block in allBlocks(section):
        for item in block.get("words", []):
            if isinstance(item, dict):
                words.append({"word": item.get("word", ""), "audio": item.get("audio", "") or item.get("say", "")})
        for item in block.get("terms", []):
            if isinstance(item, dict):
                words.append({"word": item.get("term", ""), "audio": item.get("audio", "") or item.get("say", "")})
    return words


#a language section gives every new word a reading for the voice
def newWordsHaveAudio(section, context):
    words = newWords(section)
    if not words:
        return notApplicable("no new words")
    for item in words:
        if not str(item["audio"]).strip():
            return verdict(False, f"the new word {item['word']} has no audio")
    return verdict(True, f"{len(words)} new words with audio")


#count the new terms against a limit
def termLimit(section, limit):
    words = newWords(section)
    if not words:
        return notApplicable("no new terms")
    if len(words) > limit:
        return verdict(False, f"{len(words)} new terms, at most {limit}")
    return verdict(True, f"{len(words)} new terms")


#at most six new terms in a section, the rest go to flashcards
def newTermsMax6(section, context):
    return termLimit(section, 6)


#at most eight new words in a language section
def newWordsMax8(section, context):
    return termLimit(section, 8)


#the text of a block a reader sees as prose
def proseOf(block):
    parts = []
    for key in ("text", "prompt", "why_right"):
        value = block.get(key)
        if isinstance(value, str):
            parts.append(value)
    return " ".join(parts)


#squash spacing and case so a quote can be found in a source
def squash(text):
    return " ".join(text.lower().replace("’", "'").split())


#every quotation in the section occurs in one of the source chunks
def quotesInSources(section, context):
    quotes = []
    for block in allBlocks(section):
        for match in quotePattern.finditer(proseOf(block)):
            quotes.append(match.group(1))
    if not quotes:
        return notApplicable("no quotations")
    sources = []
    for text in context.get("sources", []):
        sources.append(squash(text))
    for quote in quotes:
        found = False
        for source in sources:
            if squash(quote) in source:
                found = True
        if not found:
            return verdict(False, f"a quotation is not in the sources: {quote[:60]}")
    return verdict(True, f"{len(quotes)} quotations found in the sources")


#a humanities section is framed by a question
def questionHeading(section, context):
    heading = str(context.get("heading", "")).strip()
    if not heading:
        return notApplicable("no heading given")
    if heading.endswith("?"):
        return verdict(True, "the heading is a question")
    return verdict(False, "the heading is a topic, not a question")


#abc notation blocks have the headers a renderer needs
def abcParses(section, context):
    count = 0
    for block in allBlocks(section):
        if block.get("type") != "code" or str(block.get("lang", "")).lower() != "abc":
            continue
        count += 1
        heads = []
        for line in str(block.get("code", "")).split("\n"):
            if len(line) >= 2 and line[1] == ":":
                heads.append(line[0])
        if "X" not in heads or "K" not in heads:
            return verdict(False, "an ABC block has no X or K header")
    if count == 0:
        return notApplicable("no ABC notation")
    return verdict(True, f"{count} ABC blocks look valid")


#a writing task states its product goals in a goal block
def hasGoalBlock(section, context):
    if firstIndex(allBlocks(section), "goal") < 0:
        return verdict(False, "no goal block with the product goals")
    return verdict(True, "product goals stated")


#an economic model is shown as a graph and with numbers
def wordsGraphNumbers(section, context):
    hasPlot = False
    for visual in allVisuals(section):
        if visual.get("kind") in ("plot", "bars"):
            hasPlot = True
    hasNumbers = firstIndex(allBlocks(section), "worked") >= 0
    if hasPlot and hasNumbers:
        return verdict(True, "graph and numeric example present")
    return verdict(False, "the model needs a graph and a worked numeric example")


#a business section opens with a case that ends in a decision question
def caseOpener(section, context):
    blocks = allBlocks(section)
    if not blocks:
        return verdict(False, "empty section")
    first = blocks[0]
    text = proseOf(first)
    if first.get("type") in ("md", "note") and len(text.split()) >= 30 and "?" in text:
        return verdict(True, "opens with a case and a question")
    return verdict(False, "the section does not open with a case and a decision question")
