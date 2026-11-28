#a one or two page revision sheet in columns, small text, key facts and formulas only


#the formulas of the call
def formulas(p):
    found = []
    for topic in p["topics"]:
        found.extend(topic.get("formulas", []))
    return found


#the job of the template
def build(p, kit):
    parts = []
    for topic in p["topics"]:
        parts.append(kit.heading(2, topic["name"]))
        parts.extend(kit.bullets(topic["facts"]))
        parts.extend(kit.formulas(topic.get("formulas", [])))
    return kit.job("revision", kit.esc(p["title"]), parts, "", kit.esc(p["date"]), columns=p["columns"], fontsize="9pt")
