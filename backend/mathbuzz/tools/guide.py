#splits a tool guide.md into its sections so a model only reads the parts it needs


#the sections of a guide by heading, the text before the first section is called Title
def guideSections(text):
    sections = {}
    name = "Title"
    lines = []
    for line in text.splitlines():
        if line.startswith("## "):
            sections[name] = "\n".join(lines).strip()
            name = line[3:].strip()
            lines = [line]
            continue
        lines.append(line)
    sections[name] = "\n".join(lines).strip()
    return sections


#the headings a complete guide must have for a tool
def requiredHeadings(manifest, cards):
    names = ["Overview", "Mistakes"]
    for action in manifest["actions"]:
        names.append("Action " + action["id"])
    for templateId in cards:
        names.append("Template " + templateId)
    return names
