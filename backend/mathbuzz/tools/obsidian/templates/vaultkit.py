#shared pieces of the obsidian templates, note names, links, front matter, callouts and the canvas layout
import json
import os
import re

#characters a file name may not have in obsidian or on disk, and the link marks that break a link
badNameChars = re.compile(r'[\\/:*?"<>|#^\[\]]')
#a tag may hold letters, digits, dash, underscore and slash, and needs a non digit
badTagChars = re.compile(r"[^A-Za-z0-9_/-]")
#the colour numbers obsidian canvas knows, one per group
canvasColours = ["1", "2", "3", "4", "5", "6"]
nodeWidth = 260
nodeHeight = 90
columnGap = 120
rowGap = 40


#text made safe for a note, no raw html and no line that could end the front matter
def clean(text):
    text = str(text).replace("\r", "")
    text = text.replace("<", "&lt;")
    lines = []
    for line in text.split("\n"):
        if line.strip() == "---" or line.startswith("```"):
            line = "\\" + line
        lines.append(line)
    return "\n".join(lines).strip()


#a note or folder name without the characters obsidian cannot use
def safeTitle(text, limit=80):
    name = badNameChars.sub("-", str(text)).strip(" .-")
    if not name:
        name = "Untitled"
    return name[:limit].strip(" .-") or "Untitled"


#a wikilink, with an optional heading and label
def link(name, label="", heading=""):
    target = safeTitle(name)
    if heading:
        target = target + "#" + str(heading).replace("[", "").replace("]", "").replace("|", "-")
    if label:
        return "[[" + target + "|" + str(label).replace("]", "").replace("|", "-") + "]]"
    return "[[" + target + "]]"


#a tag from any text, spaces become dashes and a number only tag gets a prefix
def tagOf(text):
    tag = badTagChars.sub("", str(text).strip().replace(" ", "-")).strip("-/")
    if not tag:
        tag = "note"
    if tag.isdigit():
        tag = "n" + tag
    return tag[:40]


#a front matter block from pairs of key and value, strings use json quoting which is valid yaml
def frontMatter(pairs):
    lines = ["---"]
    for key, value in pairs:
        if value is None or value == "" or value == []:
            continue
        lines.append(key + ": " + json.dumps(value, ensure_ascii=False))
    lines.append("---")
    return "\n".join(lines) + "\n\n"


#a callout block, fold is "-" for folded or "+" for open
def callout(kind, title, lines, fold=""):
    out = ["> [!" + kind + "]" + fold + " " + clean(title).replace("\n", " ")]
    for line in lines:
        text = clean(line)
        for part in text.split("\n"):
            out.append("> " + part)
    return "\n".join(out) + "\n"


#add one note file to the plan
def addNote(plan, path, pairs, body):
    plan["files"].append({"path": path, "text": frontMatter(pairs) + body.strip() + "\n"})


#the base pairs of a note, tags, module and created
def basePairs(tags, moduleTitle, date, extra=None):
    pairs = [("tags", tags)]
    if extra:
        pairs.extend(extra)
    pairs.append(("module", moduleTitle))
    pairs.append(("created", date))
    return pairs


#the lines of one section, key ideas as a callout, the text and the checks as folded questions
def sectionLines(section, level="##"):
    lines = [level + " " + clean(section["title"]).replace("\n", " "), ""]
    if section.get("body"):
        lines.append(clean(section["body"]))
        lines.append("")
    ideas = section.get("keyIdeas", [])
    if ideas:
        bullets = []
        for idea in ideas:
            bullets.append("- " + clean(idea))
        lines.append(callout("tip", "Key ideas", bullets))
    for check in section.get("checks", []):
        answer = ["**Answer:** " + clean(check["answer"])]
        if check.get("explanation"):
            answer.append(clean(check["explanation"]))
        lines.append(callout("question", check["question"], answer, "-"))
    return lines


#the unit note, summary, sections and links to its concepts
def unitNote(plan, moduleTitle, unit, date):
    root = safeTitle(moduleTitle)
    lines = ["# " + clean(unit["title"]).replace("\n", " "), "", clean(unit.get("summary", "")), ""]
    lines.append("Part of " + link(moduleTitle + " index", moduleTitle))
    lines.append("")
    for section in unit.get("sections", []):
        lines.extend(sectionLines(section))
    names = unit.get("concepts", [])
    if names:
        lines.append("## Concepts")
        lines.append("")
        for name in names:
            lines.append("- " + link(name))
    pairs = basePairs(["unit", tagOf(moduleTitle)], moduleTitle, date, [("aliases", unit.get("aliases", []))])
    pairs.append(("unit", unit["title"]))
    addNote(plan, root + "/Units/" + safeTitle(unit["title"]) + ".md", pairs, "\n".join(lines))


#the concept note, definition, example, related concepts and the unit it belongs to
def conceptNote(plan, moduleTitle, concept, date):
    root = safeTitle(moduleTitle)
    title = clean(concept["name"]).replace("\n", " ")
    lines = ["# " + title, "", "## Definition", "", clean(concept["definition"]), ""]
    if concept.get("example"):
        lines.extend(["## Example", "", clean(concept["example"]), ""])
    related = concept.get("related", [])
    if related:
        lines.extend(["## Related", ""])
        for name in related:
            lines.append("- " + link(name))
        lines.append("")
    if concept.get("unit"):
        lines.append("Unit: " + link(concept["unit"]))
    pairs = basePairs(["concept", tagOf(moduleTitle)], moduleTitle, date, [("aliases", concept.get("aliases", []))])
    pairs.append(("unit", concept.get("unit", "")))
    addNote(plan, root + "/Concepts/" + safeTitle(concept["name"]) + ".md", pairs, "\n".join(lines))


#the map of content, one line per unit with its sections
def indexNote(plan, moduleTitle, description, units, date):
    root = safeTitle(moduleTitle)
    lines = ["# " + clean(moduleTitle).replace("\n", " "), "", clean(description), "", "## Units", ""]
    for unit in units:
        line = "- " + link(unit["title"])
        if unit.get("summary"):
            line = line + " - " + clean(unit["summary"]).replace("\n", " ")
        lines.append(line)
        for title in unit.get("sectionTitles", []):
            lines.append("    - " + clean(title).replace("\n", " "))
    pairs = basePairs(["moc", tagOf(moduleTitle)], moduleTitle, date, [("aliases", [moduleTitle])])
    addNote(plan, root + "/" + safeTitle(moduleTitle + " index") + ".md", pairs, "\n".join(lines))


#the depth of each node from the nodes nothing points to, used for the columns of the canvas
def nodeLevels(nodes, edges):
    ids = []
    incoming = {}
    for node in nodes:
        ids.append(node["id"])
        incoming[node["id"]] = 0
    for edge in edges:
        incoming[edge["to"]] = incoming.get(edge["to"], 0) + 1
    levels = {}
    queue = []
    for nodeId in ids:
        if incoming[nodeId] == 0:
            levels[nodeId] = 0
            queue.append(nodeId)
    if not queue and ids:
        levels[ids[0]] = 0
        queue.append(ids[0])
    while queue:
        current = queue.pop(0)
        for edge in edges:
            if edge["from"] == current and edge["to"] not in levels:
                levels[edge["to"]] = levels[current] + 1
                queue.append(edge["to"])
    for nodeId in ids:
        if nodeId not in levels:
            levels[nodeId] = 0
    return levels


#a json canvas with the nodes in columns by depth, edges point from left to right
def canvasData(nodes, edges):
    levels = nodeLevels(nodes, edges)
    counts = {}
    items = []
    for node in nodes:
        level = levels[node["id"]]
        row = counts.get(level, 0)
        counts[level] = row + 1
        item = {"id": node["id"], "type": "text", "text": clean(node["label"]),
                "x": level * (nodeWidth + columnGap), "y": row * (nodeHeight + rowGap),
                "width": nodeWidth, "height": nodeHeight}
        group = node.get("group", 0)
        if group > 0:
            item["color"] = canvasColours[(group - 1) % len(canvasColours)]
        items.append(item)
    links = []
    for i in range(len(edges)):
        edge = edges[i]
        made = {"id": f"edge{i + 1}", "fromNode": edge["from"], "toNode": edge["to"], "fromSide": "right",
                "toSide": "left", "toEnd": "arrow"}
        if edge.get("label"):
            made["label"] = clean(edge["label"])
        links.append(made)
    return {"nodes": items, "edges": links}


#add a canvas file to the plan
def canvasFile(plan, moduleTitle, name, nodes, edges):
    root = safeTitle(moduleTitle)
    text = json.dumps(canvasData(nodes, edges), ensure_ascii=False, indent=1)
    plan["files"].append({"path": root + "/" + safeTitle(name) + ".canvas", "text": text + "\n"})


#a quiz note, every question is a folded callout so the answer stays hidden
def quizNote(plan, moduleTitle, unitTitle, questions, date):
    root = safeTitle(moduleTitle)
    lines = ["# Quiz: " + clean(unitTitle).replace("\n", " "), "", "Think of the answer first, then open the question.",
             ""]
    number = 0
    for item in questions:
        number += 1
        answer = ["**Answer:** " + clean(item["answer"])]
        if item.get("explanation"):
            answer.append(clean(item["explanation"]))
        lines.append(callout("question", f"{number}. " + item["question"], answer, "-"))
    lines.append("Back to " + link(unitTitle))
    pairs = basePairs(["quiz", tagOf(moduleTitle)], moduleTitle, date, [("unit", unitTitle)])
    addNote(plan, root + "/Quizzes/" + safeTitle("Quiz " + unitTitle) + ".md", pairs, "\n".join(lines))


#the glossary note, one heading per term so other notes can link to Glossary#Term
def glossaryNote(plan, moduleTitle, terms, date):
    root = safeTitle(moduleTitle)
    lines = ["# Glossary", ""]
    aliases = []
    for item in terms:
        lines.append("## " + clean(item["term"]).replace("\n", " "))
        lines.append("")
        lines.append(clean(item["definition"]))
        also = item.get("aliases", [])
        if also:
            lines.append("")
            lines.append("Also called: " + ", ".join(also))
            aliases.extend(also)
        lines.append("")
    pairs = basePairs(["glossary", tagOf(moduleTitle)], moduleTitle, date, [("aliases", aliases)])
    addNote(plan, root + "/Glossary.md", pairs, "\n".join(lines))


#the daily review note, every due item is a checkbox with a link to its note
def dailyNote(plan, moduleTitle, date, items):
    root = safeTitle(moduleTitle)
    lines = ["# Review " + date, "", "Tick each box when it is done. Say the answer aloud before you open a note.", ""]
    for kind in ("review", "practice", "quiz"):
        chosen = []
        for item in items:
            if item["kind"] == kind:
                chosen.append(item)
        if not chosen:
            continue
        lines.append("## " + kind.capitalize())
        lines.append("")
        for item in chosen:
            line = "- [ ] " + link(item["note"])
            if item.get("minutes"):
                line = line + f" ({item['minutes']} min)"
            lines.append(line)
        lines.append("")
    pairs = basePairs(["review", "daily"], moduleTitle, date)
    addNote(plan, root + "/Daily review/" + safeTitle(date) + ".md", pairs, "\n".join(lines))


#a note about one source, a citation and a few short quotes
def sourceNote(plan, moduleTitle, source, quotes, unitNames, date):
    root = safeTitle(moduleTitle)
    lines = ["# " + clean(source["title"]).replace("\n", " "), ""]
    cite = clean(source["author"]) + ", " + str(source["year"]) + ". " + clean(source["title"]) + "."
    lines.extend([cite, ""])
    if quotes:
        lines.extend(["## Quotes", ""])
        for quote in quotes:
            lines.append("> " + clean(quote).replace("\n", " "))
            lines.append("")
    if unitNames:
        lines.extend(["## Used in", ""])
        for name in unitNames:
            lines.append("- " + link(name))
    extra = [("source", source["title"]), ("author", source["author"]), ("year", source["year"]),
             ("url", source.get("url", ""))]
    pairs = basePairs(["source", tagOf(source.get("kind", "source"))], moduleTitle, date, extra)
    addNote(plan, root + "/Sources/" + safeTitle(source["title"]) + ".md", pairs, "\n".join(lines))


#the log of mistakes, each one a pair of callouts
def misconceptionNote(plan, moduleTitle, items, date):
    root = safeTitle(moduleTitle)
    lines = ["# Misconception log", "", "Read the right idea out loud before the next review.", ""]
    for item in items:
        lines.append(callout("failure", "I thought", [item["wrong"]]))
        lines.append(callout("success", "Actually", [item["correct"], "Why: " + item["why"]]))
        if item.get("unit"):
            lines.append("See " + link(item["unit"]))
            lines.append("")
    pairs = basePairs(["misconception", tagOf(moduleTitle)], moduleTitle, date)
    addNote(plan, root + "/Misconception log.md", pairs, "\n".join(lines))


#a note with embedded pictures, the files are copied by the worker into attachments
def figuresNote(plan, moduleTitle, unitTitle, figures, date):
    root = safeTitle(moduleTitle)
    lines = ["# Figures: " + clean(unitTitle).replace("\n", " "), ""]
    for figure in figures:
        lines.append("![[" + figure["attachment"] + "]]")
        lines.append("*" + clean(figure["caption"]).replace("\n", " ") + "*")
        lines.append("")
        plan["attachments"].append({"path": root + "/attachments/" + figure["attachment"], "source": figure["source"]})
    lines.append("Back to " + link(unitTitle))
    pairs = basePairs(["figures", tagOf(moduleTitle)], moduleTitle, date, [("unit", unitTitle)])
    addNote(plan, root + "/" + safeTitle("Figures " + unitTitle) + ".md", pairs, "\n".join(lines))


#the key of a media reference, the run file and the worker both use it
def refKey(ref):
    return json.dumps(ref, sort_keys=True)


#the media map written by the run file, reference key to a staged file
def loadMedia(workDir):
    path = os.path.join(workDir, "media.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


#a new empty plan
def newPlan():
    return {"files": [], "attachments": []}
