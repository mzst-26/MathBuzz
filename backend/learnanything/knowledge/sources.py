#sources of a section, document chunks, web pages, kiwix articles and model knowledge with how far they can be trusted
import json

from ..db import newId
from ..db import now

sourceKinds = ("document", "web", "kiwix", "model")
trustLevels = ("established", "uncertain")


#the node id of a section in the knowledge tables
def nodeId(unitId, sectionId):
    return f"{unitId}:{sectionId}"


#the source cleaned up, with a problem text when it is not usable
def cleanSource(source):
    if not isinstance(source, dict):
        return None, "the source must be an object"
    kind = source.get("kind")
    if kind not in sourceKinds:
        return None, "kind must be document, web, kiwix or model"
    trust = source.get("trust") or "uncertain"
    if trust not in trustLevels:
        return None, "trust must be established or uncertain"
    #model knowledge is never established, only a document or a checked page can be
    if kind == "model":
        trust = "uncertain"
    chunks = []
    for item in source.get("chunkIds") or []:
        if isinstance(item, int) and not isinstance(item, bool):
            chunks.append(item)
    clean = {"kind": kind, "title": str(source.get("title") or "")[:200], "url": str(source.get("url") or "")[:500],
             "chunkIds": chunks[:50], "trust": trust}
    return clean, ""


#add a source to a section of a space, returns the stored source or None when the section is unknown
def addSource(db, spaceId, sectionId, source):
    clean, problem = cleanSource(source)
    if clean is None:
        print(f"Source not added: {problem}")
        return None
    #a section id may be given alone or as unit and section id joined by a colon
    node = db.one("SELECT id FROM knowledge_sections WHERE space_id=? AND (id=? OR section_id=?) ORDER BY position",
                  (spaceId, sectionId, sectionId))
    if node is None:
        print(f"Section not found {sectionId}")
        return None
    sql = ("SELECT id, trust, chunk_ids_json FROM knowledge_sources WHERE node_id=? AND kind=? AND title=? AND url=?")
    old = db.one(sql, (node["id"], clean["kind"], clean["title"], clean["url"]))
    if old is None:
        sourceId = newId()
        sql = ("INSERT INTO knowledge_sources(id, space_id, node_id, kind, title, url, chunk_ids_json, trust, "
               "created_at) VALUES (?,?,?,?,?,?,?,?,?)")
        db.execute(sql, (sourceId, spaceId, node["id"], clean["kind"], clean["title"], clean["url"],
                         json.dumps(clean["chunkIds"]), clean["trust"], now()))
    else:
        #the same source again keeps its chunks together and the stronger trust
        sourceId = old["id"]
        chunks = json.loads(old["chunk_ids_json"] or "[]")
        for chunk in clean["chunkIds"]:
            if chunk not in chunks:
                chunks.append(chunk)
        trust = clean["trust"]
        if old["trust"] == "established":
            trust = "established"
        db.execute("UPDATE knowledge_sources SET chunk_ids_json=?, trust=? WHERE id=?",
                   (json.dumps(chunks[:50]), trust, sourceId))
    clean["id"] = sourceId
    clean["sectionId"] = node["id"]
    return clean


#the sources of a section node, established first
def sourcesOf(db, nodeKey):
    rows = db.all("SELECT * FROM knowledge_sources WHERE node_id=? ORDER BY trust ASC, created_at", (nodeKey,))
    out = []
    for row in rows:
        out.append({"kind": row["kind"], "title": row["title"], "url": row["url"], "trust": row["trust"],
                    "chunkIds": json.loads(row["chunk_ids_json"] or "[]")})
    return out
