#section nodes of the course knowledge structure, kept current after section writes by syncModule
import json

from ..core.coord import sectionHash
from ..db import newId
from ..db import now
from .sources import addSource
from .sources import nodeId
from .text import fullText
from .text import conceptsOf
from .text import shorten
from .text import spacePages
from .text import summaryOf
from .text import termsOf

#a section must have a name of this many letters before another section can point at it by name
minNameLength = 6


#the revision row of the section that holds this content, None when it was not written by the improver
def revisionFor(db, unitId, sectionId, contentHash):
    sql = ("SELECT id FROM section_revisions WHERE unit_id=? AND section_id=? AND content_hash=? AND rev IS NOT NULL "
           "ORDER BY created_at DESC LIMIT 1")
    row = db.one(sql, (unitId, sectionId, contentHash))
    if row:
        return row["id"]
    return None


#the line that says why a version was made
def changeSummary(section, version):
    revision = section.get("revision") or {}
    if revision.get("summary"):
        return shorten(revision["summary"], 200)
    if version == 1:
        return "section written"
    return "section changed"


#write or update the node of one section, returns True when its content is new
def upsertNode(db, spaceId, unit, section, position):
    key = nodeId(unit["id"], section["id"])
    contentHash = sectionHash(section)
    concepts = json.dumps(conceptsOf(section))
    title = shorten(section.get("heading", ""), 160)
    summary = summaryOf(section)
    status = section.get("status") or "ready"
    old = db.one("SELECT content_hash, version FROM knowledge_sections WHERE id=?", (key,))
    if old is None:
        version = 1
        sql = ("INSERT INTO knowledge_sections(id, space_id, unit_id, section_id, position, title, summary, "
               "concepts_json, content_hash, version, status, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)")
        db.execute(sql, (key, spaceId, unit["id"], section["id"], position, title, summary, concepts, contentHash,
                         version, status, now()))
        changed = True
    elif old["content_hash"] != contentHash:
        version = old["version"] + 1
        sql = ("UPDATE knowledge_sections SET position=?, title=?, summary=?, concepts_json=?, content_hash=?, "
               "version=?, status=?, updated_at=? WHERE id=?")
        db.execute(sql, (position, title, summary, concepts, contentHash, version, status, now(), key))
        changed = True
    else:
        db.execute("UPDATE knowledge_sections SET position=?, status=? WHERE id=?", (position, status, key))
        changed = False
    if changed:
        sql = ("INSERT INTO knowledge_changes(id, space_id, node_id, version, content_hash, revision_id, summary, "
               "created_at) VALUES (?,?,?,?,?,?,?,?)")
        db.execute(sql, (newId(), spaceId, key, version, contentHash,
                         revisionFor(db, unit["id"], section["id"], contentHash), changeSummary(section, version),
                         now()))
    return changed


#replace the defined terms of a node
def writeTerms(db, spaceId, key, section):
    db.execute("DELETE FROM knowledge_terms WHERE node_id=?", (key,))
    terms = termsOf(section)
    for tkey in terms:
        term, meaning = terms[tkey]
        db.execute("INSERT INTO knowledge_terms(node_id, space_id, term_key, term, meaning) VALUES (?,?,?,?,?)",
                   (key, spaceId, tkey, term, meaning))


#the document sources a ready section stands on, from its source label and the chunks of its concepts
def autoSources(db, spaceId, section):
    source = section.get("source") or {}
    chunks = []
    for cid in conceptsOf(section):
        for row in db.all("SELECT chunk_id FROM concept_sources WHERE concept_id=? LIMIT 6", (cid,)):
            chunks.append(row["chunk_id"])
    out = []
    if source.get("label") or chunks:
        title = source.get("label") or ""
        if not title and chunks:
            row = db.one("SELECT d.title, d.filename FROM chunks c JOIN documents d ON d.id=c.document_id "
                         "WHERE c.id=?", (chunks[0],))
            if row:
                title = row["title"] or row["filename"]
        out.append({"kind": "document", "title": title or "course materials", "url": "", "chunkIds": chunks[:12],
                    "trust": "established"})
    return out


#sections that came from the learner documents are established, written only from the model they have no source
def writeAutoSources(db, spaceId, key, section):
    if section.get("status") != "ready":
        return
    for source in autoSources(db, spaceId, section):
        addSource(db, spaceId, key, source)


#next, prerequisite and reference links of every node of the space, rebuilt after a sync
def rebuildLinks(db, spaceId, texts):
    db.execute("DELETE FROM knowledge_links WHERE space_id=?", (spaceId,))
    nodes = db.all("SELECT id, title, concepts_json FROM knowledge_sections WHERE space_id=? ORDER BY position",
                   (spaceId,))
    rows = []
    taughtIn = {}
    for node in nodes:
        for cid in json.loads(node["concepts_json"]):
            taughtIn.setdefault(cid, node["id"])
    for i in range(len(nodes) - 1):
        rows.append((spaceId, nodes[i]["id"], nodes[i + 1]["id"], "next"))
    sql = "SELECT src, dst FROM concept_edges WHERE space_id=? AND kind='prereq'"
    needs = {}
    for edge in db.all(sql, (spaceId,)):
        needs.setdefault(edge["dst"], []).append(edge["src"])
    for node in nodes:
        for cid in json.loads(node["concepts_json"]):
            for pre in needs.get(cid, []):
                target = taughtIn.get(pre)
                if target and target != node["id"]:
                    rows.append((spaceId, node["id"], target, "prerequisite"))
    for node in nodes:
        text = texts.get(node["id"], "")
        for other in nodes:
            name = other["title"].lower()
            if other["id"] != node["id"] and len(name) >= minNameLength and name in text:
                rows.append((spaceId, node["id"], other["id"], "references"))
    for row in rows:
        db.execute("INSERT OR IGNORE INTO knowledge_links(space_id, src, dst, kind) VALUES (?,?,?,?)", row)


#keep the section nodes of a space current, call it after every write of a section page
def syncModule(db, spaceId):
    pages = spacePages(db, spaceId)
    seen = set()
    changed = 0
    texts = {}
    for unit, page in pages:
        index = 0
        for section in page.get("sections") or []:
            if not isinstance(section, dict) or not section.get("id"):
                continue
            index += 1
            key = nodeId(unit["id"], section["id"])
            seen.add(key)
            if upsertNode(db, spaceId, unit, section, unit["position"] * 1000 + index):
                changed += 1
            writeTerms(db, spaceId, key, section)
            writeAutoSources(db, spaceId, key, section)
            texts[key] = fullText(section)
    for row in db.all("SELECT id FROM knowledge_sections WHERE space_id=?", (spaceId,)):
        if row["id"] not in seen:
            db.execute("DELETE FROM knowledge_sections WHERE id=?", (row["id"],))
    rebuildLinks(db, spaceId, texts)
    return {"sections": len(seen), "changed": changed}


#true when the stored node of a section is the current content, so no sync is needed
def isCurrent(db, unitId, section):
    row = db.one("SELECT content_hash FROM knowledge_sections WHERE id=?", (nodeId(unitId, section["id"]),))
    return row is not None and row["content_hash"] == sectionHash(section)
