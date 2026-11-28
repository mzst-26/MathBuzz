#one note for each section of a unit, with links up to the unit and to the next and previous section


#the section titles of a call
def names(p):
    found = []
    for section in p["sections"]:
        found.append(p["unitTitle"] + " - " + section["title"])
    return found


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    root = kit.safeTitle(p["moduleTitle"])
    titles = names(p)
    for i in range(len(p["sections"])):
        section = p["sections"][i]
        lines = ["Part of " + kit.link(p["unitTitle"]), ""]
        lines.extend(kit.sectionLines(section, "#"))
        if i > 0:
            lines.append("Previous: " + kit.link(titles[i - 1]))
        if i + 1 < len(titles):
            lines.append("Next: " + kit.link(titles[i + 1]))
        pairs = kit.basePairs(["section", kit.tagOf(p["moduleTitle"])], p["moduleTitle"], p["date"])
        pairs.append(("unit", p["unitTitle"]))
        kit.addNote(plan, root + "/Sections/" + kit.safeTitle(titles[i]) + ".md", pairs, "\n".join(lines))
    return plan
