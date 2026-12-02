#a handout, sections with headings, key points, formulas and a short glossary


#the formulas of the call
def formulas(p):
    found = []
    for section in p["sections"]:
        found.extend(section.get("formulas", []))
    return found


#the job of the template
def build(p, kit):
    parts = []
    for section in p["sections"]:
        parts.append(kit.heading(2, section["heading"]))
        parts.extend(kit.paragraphs(section.get("text", "").split("\n\n") if section.get("text") else []))
        if section.get("points"):
            parts.extend(kit.bullets(section["points"]))
        parts.extend(kit.formulas(section.get("formulas", [])))
    if p.get("glossary"):
        parts.append(kit.heading(2, "Glossary"))
        pairs = []
        for item in p["glossary"]:
            pairs.append((item["term"], item["meaning"]))
        parts.extend(kit.definitions(pairs))
    return kit.job("handout", kit.esc(p["title"]), parts, kit.esc(p["author"]), kit.esc(p["date"]))
