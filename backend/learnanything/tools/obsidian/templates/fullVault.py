#a whole module as a vault, index, unit notes, concept notes, a concept canvas, a glossary and a review note


#the unit and concept names of a call
def names(p):
    found = []
    for unit in p["units"]:
        found.append(unit["title"])
    for concept in p["concepts"]:
        found.append(concept["name"])
    return found


#names must be different because obsidian finds a note by its name, and related concepts must exist
def problems(p):
    found = []
    conceptNames = []
    for concept in p["concepts"]:
        conceptNames.append(concept["name"].lower())
    for concept in p["concepts"]:
        for name in concept.get("related", []):
            if name.lower() not in conceptNames:
                found.append(concept["name"] + " is related to " + name + ", which is not a concept")
    if not p["date"]:
        found.append("a full vault needs a date written YYYY-MM-DD for its review note")
    return found


#the canvas nodes and edges of the concepts
def canvasParts(p):
    ids = {}
    nodes = []
    for i in range(len(p["concepts"])):
        concept = p["concepts"][i]
        ids[concept["name"].lower()] = f"c{i + 1}"
        nodes.append({"id": f"c{i + 1}", "label": concept["name"], "group": 0})
    edges = []
    for concept in p["concepts"]:
        for name in concept.get("related", []):
            edges.append({"from": ids[concept["name"].lower()], "to": ids[name.lower()], "label": ""})
    return nodes, edges


#the notes of the template
def build(p, kit, media):
    plan = kit.newPlan()
    title = p["moduleTitle"]
    outline = []
    items = []
    for unit in p["units"]:
        sectionTitles = []
        for section in unit.get("sections", []):
            sectionTitles.append(section["title"])
        outline.append({"title": unit["title"], "summary": unit.get("summary", ""), "sectionTitles": sectionTitles})
        kit.unitNote(plan, title, unit, p["date"])
        items.append({"note": unit["title"], "kind": "review", "minutes": 10})
    kit.indexNote(plan, title, p["description"], outline, p["date"])
    terms = []
    for concept in p["concepts"]:
        kit.conceptNote(plan, title, concept, p["date"])
        terms.append({"term": concept["name"], "definition": concept["definition"],
                      "aliases": concept.get("aliases", [])})
    if p["concepts"]:
        nodes, edges = canvasParts(p)
        kit.canvasFile(plan, title, "Concept map", nodes, edges)
        kit.glossaryNote(plan, title, terms, p["date"])
    kit.dailyNote(plan, title, p["date"], items)
    return plan
