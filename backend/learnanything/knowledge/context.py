#the small neighbourhood of one section for a prompt, never the whole course
import json

from .sources import nodeId
from .sources import sourcesOf
from .text import shorten

defaultBudget = 2400
#the most of each list before the budget trims it
caps = {"prerequisites": 3, "concepts": 6, "sources": 4, "glossary": 6}
#the order the parts are cut in when the context is too long, the least useful first
trimOrder = ("sources", "glossary", "concepts", "prerequisites")


#a short line for a neighbouring section
def briefOf(node):
    if node is None:
        return ""
    line = node["title"]
    if node["summary"]:
        line += ": " + node["summary"]
    return line


#the node on the other end of a link of this kind
def linked(db, key, kind, outgoing):
    if outgoing:
        sql = ("SELECT s.* FROM knowledge_links l JOIN knowledge_sections s ON s.id=l.dst WHERE l.src=? AND l.kind=? "
               "ORDER BY s.position")
    else:
        sql = ("SELECT s.* FROM knowledge_links l JOIN knowledge_sections s ON s.id=l.src WHERE l.dst=? AND l.kind=? "
               "ORDER BY s.position")
    return db.all(sql, (key, kind))


#the size of the context as text
def sizeOf(context):
    return len(json.dumps(context, ensure_ascii=False))


#cut the text parts so the whole fits the budget, lists are cut from the end, texts are shortened last
def fitBudget(context, budget):
    for name in trimOrder:
        while sizeOf(context) > budget and context[name]:
            context[name].pop()
    for field in ("previous", "next"):
        if sizeOf(context) > budget:
            context[field] = shorten(context[field], 80)
    for step in (160, 100, 60, 30):
        for item in context["prerequisites"]:
            if sizeOf(context) > budget:
                item["summary"] = shorten(item["summary"], step)
        if sizeOf(context) > budget:
            context["section"]["summary"] = shorten(context["section"]["summary"], step)
    while sizeOf(context) > budget and context["prerequisites"]:
        context["prerequisites"].pop()
    for field in ("previous", "next"):
        if sizeOf(context) > budget:
            context[field] = ""
    return context


#the section, its neighbours, prerequisites, concepts, sources and glossary within a budget of characters
def contextFor(db, unitId, sectionId, budgetChars=defaultBudget):
    empty = {"section": None, "previous": "", "next": "", "prerequisites": [], "concepts": [], "sources": [],
             "glossary": []}
    key = nodeId(unitId, sectionId)
    node = db.one("SELECT * FROM knowledge_sections WHERE id=?", (key,))
    if node is None:
        return empty
    previous = linked(db, key, "next", False)
    following = linked(db, key, "next", True)
    context = {"section": {"id": node["section_id"], "unitId": node["unit_id"], "title": node["title"],
                           "summary": node["summary"], "version": node["version"]},
               "previous": "", "next": "", "prerequisites": [], "concepts": [], "sources": [], "glossary": []}
    if previous:
        context["previous"] = briefOf(previous[0])
    if following:
        context["next"] = briefOf(following[0])
    prereqNodes = linked(db, key, "prerequisite", True)
    for row in prereqNodes[:caps["prerequisites"]]:
        context["prerequisites"].append({"id": row["section_id"], "unitId": row["unit_id"], "title": row["title"],
                                         "summary": shorten(row["summary"], 200)})
    for cid in json.loads(node["concepts_json"])[:caps["concepts"]]:
        row = db.one("SELECT id, name, summary FROM concepts WHERE id=?", (cid,))
        if row:
            context["concepts"].append({"id": row["id"], "name": row["name"], "summary": shorten(row["summary"], 120)})
    for source in sourcesOf(db, key)[:caps["sources"]]:
        context["sources"].append({"kind": source["kind"], "title": shorten(source["title"], 80),
                                   "trust": source["trust"]})
    keys = [key]
    for row in prereqNodes[:caps["prerequisites"]]:
        keys.append(row["id"])
    marks = ",".join("?" * len(keys))
    terms = db.all(f"SELECT term, meaning FROM knowledge_terms WHERE node_id IN ({marks}) ORDER BY "
                   f"CASE WHEN node_id=? THEN 0 ELSE 1 END, term", keys + [key])
    for row in terms[:caps["glossary"]]:
        context["glossary"].append({"term": row["term"], "meaning": shorten(row["meaning"], 100)})
    return fitBudget(context, int(budgetChars))
