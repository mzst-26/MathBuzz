#issue records of the course, cheap rule checks first, a small model may add a check on top (modelcheck.py)
import hashlib
import json

from ..db import newId
from ..db import now
from .text import contentWords
from .text import numbersIn

#the most pairs of sections compared for one term
maxPairs = 6
#two meanings of a term with less overlap than this are called conflicting
minOverlap = 0.12
#a meaning needs this many content words before words can be compared
minWords = 5


#the rules that need no model
cheapRules = ("conflicting-numbers", "conflicting-definitions", "prerequisite-order", "no-source")


#the stable id of one finding, so it is recorded once
def fingerprint(rule, nodeKey, otherKey, term):
    text = f"{rule}|{nodeKey}|{otherKey}|{term}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


#a finding as a dict
def finding(kind, rule, nodeKey, otherKey, term, detail):
    return {"kind": kind, "rule": rule, "sectionId": nodeKey, "otherSectionId": otherKey, "term": term,
            "detail": detail[:300], "fingerprint": fingerprint(rule, nodeKey, otherKey, term)}


#the share of words two meanings have in common
def overlap(a, b):
    wordsA = contentWords(a)
    wordsB = contentWords(b)
    if len(wordsA) < minWords or len(wordsB) < minWords:
        return 1.0
    return len(wordsA & wordsB) / len(wordsA | wordsB)


#terms defined in two sections with numbers that disagree or meanings that share almost nothing
def termConflicts(db, spaceId):
    out = []
    rows = db.all("SELECT t.term_key, t.term, t.meaning, t.node_id, s.position, s.title FROM knowledge_terms t "
                  "JOIN knowledge_sections s ON s.id=t.node_id WHERE t.space_id=? ORDER BY t.term_key, s.position",
                  (spaceId,))
    byTerm = {}
    for row in rows:
        byTerm.setdefault(row["term_key"], []).append(row)
    for tkey in byTerm:
        group = byTerm[tkey]
        compared = 0
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                if compared >= maxPairs:
                    break
                compared += 1
                first = group[i]
                second = group[j]
                numA = numbersIn(first["meaning"])
                numB = numbersIn(second["meaning"])
                if numA and numB and not (numA & numB):
                    detail = (f"“{first['term']}” has different numbers in “{first['title']}” "
                              f"({', '.join(sorted(numA))}) and “{second['title']}” ({', '.join(sorted(numB))})")
                    out.append(finding("inconsistency", "conflicting-numbers", first["node_id"], second["node_id"],
                                       tkey, detail))
                elif overlap(first["meaning"], second["meaning"]) < minOverlap:
                    detail = (f"“{first['term']}” is defined very differently in “{first['title']}” and "
                              f"“{second['title']}”")
                    out.append(finding("inconsistency", "conflicting-definitions", first["node_id"],
                                       second["node_id"], tkey, detail))
    return out


#sections that use a concept before the section that teaches its prerequisite
def orderGaps(db, spaceId):
    out = []
    firstTaught = {}
    for node in db.all("SELECT id, title, concepts_json FROM knowledge_sections WHERE space_id=? ORDER BY position",
                       (spaceId,)):
        for cid in json.loads(node["concepts_json"]):
            if cid not in firstTaught:
                firstTaught[cid] = (node["id"], node["title"])
    names = {}
    for row in db.all("SELECT id, name FROM concepts WHERE space_id=?", (spaceId,)):
        names[row["id"]] = row["name"]
    sql = "SELECT src, dst FROM concept_edges WHERE space_id=? AND kind='prereq'"
    positions = {}
    for row in db.all("SELECT id, position FROM knowledge_sections WHERE space_id=?", (spaceId,)):
        positions[row["id"]] = row["position"]
    for edge in db.all(sql, (spaceId,)):
        pre = firstTaught.get(edge["src"])
        use = firstTaught.get(edge["dst"])
        if pre is None or use is None or positions[pre[0]] <= positions[use[0]]:
            continue
        detail = (f"“{names.get(edge['dst'], 'a concept')}” is taught in “{use[1]}” before its prerequisite "
                  f"“{names.get(edge['src'], 'a concept')}” in “{pre[1]}”")
        out.append(finding("gap", "prerequisite-order", use[0], pre[0], edge["dst"], detail))
    return out


#ready sections that stand on no source at all
def missingSources(db, spaceId):
    out = []
    sql = ("SELECT s.id, s.title FROM knowledge_sections s WHERE s.space_id=? AND s.status='ready' AND NOT EXISTS "
           "(SELECT 1 FROM knowledge_sources k WHERE k.node_id=s.id) ORDER BY s.position")
    for row in db.all(sql, (spaceId,)):
        out.append(finding("gap", "no-source", row["id"], "", "", f"“{row['title']}” has no source yet"))
    return out


#store new findings, mark the ones that no longer hold as resolved and reopen the ones that came back
def record(db, spaceId, found, ruleNames):
    current = set()
    for item in found:
        current.add(item["fingerprint"])
        old = db.one("SELECT id, status FROM knowledge_issues WHERE space_id=? AND fingerprint=?",
                     (spaceId, item["fingerprint"]))
        if old is None:
            sql = ("INSERT INTO knowledge_issues(id, space_id, kind, rule, node_id, other_id, term, detail, status, "
                   "fingerprint, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)")
            db.execute(sql, (newId(), spaceId, item["kind"], item["rule"], item["sectionId"],
                             item["otherSectionId"], item["term"], item["detail"], "open", item["fingerprint"],
                             now()))
        elif old["status"] == "resolved":
            db.execute("UPDATE knowledge_issues SET status='open', detail=? WHERE id=?", (item["detail"], old["id"]))
    marks = ",".join("?" * len(ruleNames))
    for row in db.all(f"SELECT id, fingerprint FROM knowledge_issues WHERE space_id=? AND status='open' AND rule IN "
                      f"({marks})", [spaceId] + list(ruleNames)):
        if row["fingerprint"] not in current:
            db.execute("UPDATE knowledge_issues SET status='resolved' WHERE id=?", (row["id"],))


#the open inconsistency and gap records of a space, runs the cheap rules first
def findIssues(db, spaceId, limit=50):
    found = termConflicts(db, spaceId) + orderGaps(db, spaceId) + missingSources(db, spaceId)
    record(db, spaceId, found, cheapRules)
    rows = db.all("SELECT * FROM knowledge_issues WHERE space_id=? AND status='open' ORDER BY kind DESC, created_at "
                  "LIMIT ?", (spaceId, max(1, int(limit))))
    out = []
    for row in rows:
        out.append({"id": row["id"], "kind": row["kind"], "rule": row["rule"], "sectionId": row["node_id"],
                    "otherSectionId": row["other_id"] or "", "term": row["term"], "detail": row["detail"],
                    "status": row["status"]})
    return out
