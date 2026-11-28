#stores found text as a document of the space with its source details kept beside it
import hashlib
import json

from ..core.ids import newId
from ..core.ids import now
from ..ingest.chunking import chunkUnits
from ..ingest.pipeline import Ingestor
from ..ingest.units import Extracted
from ..ingest.units import Unit

sourceKey = "research.source."
maxStoredChars = 24000


#a stand in for the job handle, indexing needs one but nobody watches it
class QuietHandle:

    def cancelled(self):
        return False

    def progress(self, fraction, message):
        return None


#the text of units as markdown, the same text is written to the document file
def unitsText(units):
    parts = []
    for unit in units:
        if unit.heading:
            parts.append("## " + unit.heading)
        parts.append(unit.text)
    return "\n\n".join(parts)[:maxStoredChars]


#cut units so their text stays under the limit
def limitUnits(units):
    kept = []
    total = 0
    for unit in units:
        if total >= maxStoredChars:
            break
        total += len(unit.text)
        kept.append(unit)
    return kept


#the source details of a document or None
def sourceOf(db, docId):
    raw = db.getMeta(sourceKey + docId)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


#the chunk ids of a document
def chunkIdsOf(db, docId):
    ids = []
    for row in db.all("SELECT id FROM chunks WHERE document_id=? ORDER BY ordinal", (docId,)):
        ids.append(row["id"])
    return ids


#store units as a ready document, the same text in the same space gives back the old document
async def storeUnits(ctx, spaceId, title, units, details):
    units = limitUnits(units)
    text = unitsText(units)
    if not text.strip():
        return None
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    sql = "SELECT id FROM documents WHERE space_id=? AND sha256=? AND status != 'failed'"
    duplicate = ctx.db.one(sql, (spaceId, sha))
    if duplicate:
        return duplicate["id"]
    docId = newId()
    name = (title or "Source").strip()[:80] + ".md"
    folder = ctx.settings.uploadsDir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{docId}.md").write_text(text, encoding="utf-8")
    sql = ("INSERT INTO documents(id, space_id, filename, kind, size, sha256, status, summary, created_at) "
           "VALUES (?,?,?,?,?,?, 'ready', ?, ?)")
    ctx.db.execute(sql, (docId, spaceId, name, "markdown", len(text), sha, text[:300], now()))
    doc = {"id": docId, "space_id": spaceId, "filename": name}
    ingestor = Ingestor(ctx)
    chunks = chunkUnits(units)
    ingestor.storeChunks(doc, Extracted(details.get("kind", "web"), title, 0, units), chunks)
    rows = ctx.db.all("SELECT id, heading, text FROM chunks WHERE document_id=? ORDER BY ordinal", (docId,))
    try:
        await ingestor.indexChunks(doc, rows, QuietHandle(), [])
    except Exception:
        #keyword search still works when the embedder fails
        pass
    saved = dict(details)
    saved["title"] = title
    saved["fetchedAt"] = now()
    ctx.db.setMeta(sourceKey + docId, json.dumps(saved))
    ctx.retriever.vectors.invalidate(spaceId)
    return docId


#store plain text as one document
async def storeText(ctx, spaceId, title, text, details):
    return await storeUnits(ctx, spaceId, title, [Unit(text, extractor="text")], details)
