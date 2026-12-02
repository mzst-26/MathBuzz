#a practice exam paper with marks, plus a separate marking scheme part after a page break when asked


#the job of the template
def build(p, kit):
    parts = ["Time allowed: " + str(p["minutes"]) + " minutes. Total marks: " + str(totalMarks(p)) + ".\n"]
    parts.extend(kit.paragraphs(p.get("instructions", [])))
    for i in range(len(p["questions"])):
        item = p["questions"][i]
        parts.append(kit.heading(2, f"Question {i + 1} ({item['marks']} marks)"))
        parts.extend(kit.paragraphs([item["text"]]))
        parts.append("\\\n" * item["space"])
    if p["markScheme"]:
        parts.append(kit.pageBreak())
        parts.append(kit.heading(1, "Marking scheme"))
        for i in range(len(p["questions"])):
            parts.append(kit.heading(3, f"Question {i + 1}"))
            parts.extend(kit.paragraphs([p["questions"][i]["answer"]]))
    return kit.job("exam", kit.esc(p["title"]), parts, "", kit.esc(p["date"]))


#the total marks
def totalMarks(p):
    total = 0
    for item in p["questions"]:
        total += item["marks"]
    return total
