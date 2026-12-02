#a report skeleton, title, abstract, numbered sections with prompts the student fills in, and a reference list


#the job of the template
def build(p, kit):
    parts = []
    if p.get("abstract"):
        parts.append(kit.heading(2, "Abstract"))
        parts.extend(kit.paragraphs([p["abstract"]]))
    for section in p["sections"]:
        parts.append(kit.heading(2, section["heading"]))
        parts.extend(kit.bullets(section.get("prompts", [])))
    if p.get("references"):
        parts.append(kit.heading(2, "References"))
        parts.extend(kit.numbered(p["references"]))
    return kit.job("report", kit.esc(p["title"]), parts, kit.esc(p["author"]), kit.esc(p["date"]))
