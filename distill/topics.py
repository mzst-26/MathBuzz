#reads the topic list file into module, unit and concept dicts shaped like the ones the app prompts expect
import re


#a short kebab case key of a name
def slug(name):
    key = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return key[:40] or "concept"


#one concept part, name colon summary with an optional tilde and a wrong belief
def readConcept(part):
    belief = ""
    if "~" in part:
        part, belief = part.split("~", 1)
    name = part.strip()
    summary = ""
    if ":" in part:
        name, summary = part.split(":", 1)
    concept = {"key": slug(name), "name": name.strip(), "summary": summary.strip(), "misconceptions": []}
    if belief.strip():
        concept["misconceptions"].append(belief.strip())
    return concept


#one topic line as a dict, None when the line is incomplete
def readLine(line, index):
    cells = line.split("|")
    if len(cells) < 4:
        print(f"Topic line {index} needs at least four cells, skipped")
        return None
    concepts = []
    for part in cells[3].split(";"):
        if part.strip():
            concepts.append(readConcept(part))
    if not concepts:
        print(f"Topic line {index} has no concepts, skipped")
        return None
    lang = ""
    if len(cells) > 4:
        lang = cells[4].strip().lower()
    unit = {"position": 1, "title": cells[2].strip(), "kind": "lesson", "summary": ""}
    names = []
    for c in concepts:
        names.append(c["name"])
    unit["summary"] = "Teaches " + ", ".join(names) + "."
    module = {"title": cells[1].strip(), "level": "beginner", "goal": f"I want to learn {cells[2].strip()}.",
              "goals": []}
    return {"index": index, "subject": cells[0].strip(), "module": module, "unit": unit, "concepts": concepts,
            "lang": lang}


#every topic of a file
def readTopics(path):
    topics = []
    if not path.exists():
        print(f"Topic file not found {path}")
        return topics
    lines = path.read_text().splitlines()
    for i in range(len(lines)):
        line = lines[i].strip()
        if not line or line.startswith("#"):
            continue
        topic = readLine(line, len(topics))
        if topic is not None:
            topics.append(topic)
    return topics
