#ingestion accepts an upload, then a background job reads it, transcribes scans, chunks, indexes and summarises
import asyncio
import hashlib
import json
import logging
from pathlib import Path

from ..ai.errors import AIUnavailable
from ..ai.roles import docSummarySchema
from ..ai.roles import summaryMessages
from ..ai.roles import visionPrompt
from ..core.ids import newId
from ..core.ids import now
from ..orchestrator.curriculum import Curriculum
from ..retrieval.search import toBlob
from .chunking import chunkUnits
from .isolate import guardVisionText
from .isolate import runIsolated
from .units import UnsupportedFile
from .units import allowedExt
from .units import sniff

log = logging.getLogger("learnanything.ingest")
embedBatch = 24


#the text sent to the embedder for a chunk
def embedText(row):
    if row["heading"]:
        return row["heading"] + "\n" + row["text"]
    return row["text"]


#the first part of the chunks, used for the summary
def excerptOf(rows):
    parts = []
    for row in rows[:8]:
        prefix = ""
        if row["heading"]:
            prefix = row["heading"] + "\n"
        parts.append(prefix + row["text"][:700])
    return "\n\n".join(parts)[:6000]


#reads uploaded files into chunks, an index, a summary and concepts
class Ingestor:

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.curriculum = Curriculum(ctx)

    #check and store an upload, a duplicate in the same space gives back the old document
    def accept(self, spaceId, filename, data):
        settings = self.ctx.settings
        name = Path(filename or "upload").name[:200] or "upload"
        if len(data) == 0:
            raise UnsupportedFile("The file is empty.")
        if len(data) > settings.maxUploadMb * 1024 * 1024:
            raise UnsupportedFile(f"Files must be under {settings.maxUploadMb} MB.")
        kind = sniff(name, data[:8192])
        sha = hashlib.sha256(data).hexdigest()
        sql = "SELECT id, status FROM documents WHERE space_id=? AND sha256=? AND status != 'failed'"
        duplicate = self.db.one(sql, (spaceId, sha))
        if duplicate:
            return {"id": duplicate["id"], "duplicate": True}
        docId = newId()
        ext = Path(name).suffix.lower()
        if ext not in allowedExt:
            ext = ""
        folder = settings.uploadsDir()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{docId}{ext}").write_bytes(data)
        sql = ("INSERT INTO documents(id, space_id, filename, kind, size, sha256, status, created_at) "
               "VALUES (?,?,?,?,?,?, 'queued', ?)")
        self.db.execute(sql, (docId, spaceId, name, kind, len(data), sha, now()))
        self.submit(docId)
        return {"id": docId, "duplicate": False}

    #queue the background job of a document
    def submit(self, docId):
        doc = self.db.one("SELECT space_id, filename FROM documents WHERE id=?", (docId,))

        async def run(handle):
            await self.process(docId, handle)

        return self.ctx.jobs.addJob("ingest", run, spaceId=doc["space_id"], refId=docId,
                                    message=f"Waiting to read {doc['filename']}")

    #where the uploaded file of a document is stored
    def filePath(self, doc):
        ext = Path(doc["filename"]).suffix.lower()
        if ext not in allowedExt:
            ext = ""
        return self.ctx.settings.uploadsDir() / f"{doc['id']}{ext}"

    #the job, a failed document keeps its error text for the student
    async def process(self, docId, handle):
        doc = self.db.one("SELECT * FROM documents WHERE id=?", (docId,))
        if not doc:
            return
        spaceId = doc["space_id"]
        self.db.execute("UPDATE documents SET status='processing', error=NULL WHERE id=?", (docId,))
        try:
            await self.readDocument(doc, handle)
            self.db.execute("UPDATE documents SET status='ready' WHERE id=?", (docId,))
        except Exception as error:
            self.db.execute("UPDATE documents SET status='failed', error=? WHERE id=?", (str(error)[:500], docId))
            raise
        finally:
            self.ctx.retriever.vectors.invalidate(spaceId)

    #the steps of reading one document
    async def readDocument(self, doc, handle):
        settings = self.ctx.settings
        if handle.cancelled() or not self.filePath(doc).exists():
            return
        handle.progress(0.03, f"Reading {doc['filename']}")
        args = (str(self.filePath(doc)), doc["kind"], doc["filename"], settings.maxPages, settings.extractor)
        loop = asyncio.get_running_loop()
        extracted = await loop.run_in_executor(None, runIsolated, args, float(settings.extractTimeoutS))
        warnings = list(extracted.warnings)
        done = await self.transcribeScans(extracted, handle, warnings)
        if not done:
            return
        chunks = chunkUnits(extracted.units)
        if not chunks:
            reason = "No readable text was found in this file."
            if warnings:
                reason += " " + warnings[-1]
            raise UnsupportedFile(reason)
        self.storeChunks(doc, extracted, chunks)
        rows = self.db.all("SELECT id, heading, text FROM chunks WHERE document_id=? ORDER BY ordinal", (doc["id"],))
        done = await self.indexChunks(doc, rows, handle, warnings)
        if not done:
            return
        await self.summarise(doc, extracted, rows, handle, warnings)
        await self.mapConcepts(doc, rows, handle, warnings)

    #pages and images without a text layer are transcribed by the vision model, false when cancelled
    async def transcribeScans(self, extracted, handle, warnings):
        scans = []
        for unit in extracted.units:
            if unit.needsVision and unit.image:
                scans.append(unit)
        if not scans:
            return True
        if not self.ctx.router.has("vision"):
            warnings.append(f"{len(scans)} page(s) are images or scans; install a vision model to read them.")
            return True
        i = 0
        for unit in scans:
            if handle.cancelled():
                return False
            handle.progress(0.05 + 0.35 * i / len(scans),
                            f"Reading page images with the vision model ({i + 1}/{len(scans)})")
            i += 1
            try:
                text = guardVisionText(await self.ctx.router.vision(visionPrompt, unit.image))
                unit.text = text or unit.text
            except AIUnavailable as error:
                warnings.append(f"Vision failed on page {unit.page}: {error}")
            unit.image = None
        return True

    #replace the chunks of a document, the full text index follows by triggers
    def storeChunks(self, doc, extracted, chunks):
        rows = []
        i = 0
        for chunk in chunks:
            rows.append((doc["space_id"], doc["id"], i, chunk.heading, chunk.page, chunk.pageEnd, chunk.text,
                         chunk.tokens))
            i += 1
        sql = ("INSERT INTO chunks(space_id, document_id, ordinal, heading, page, page_end, text, tokens) "
               "VALUES (?,?,?,?,?,?,?,?)")
        with self.db.tx() as conn:
            conn.execute("DELETE FROM chunks WHERE document_id=?", (doc["id"],))
            conn.executemany(sql, rows)
            conn.execute("UPDATE documents SET pages=?, title=?, extractor=? WHERE id=?",
                         (extracted.pages, extracted.title[:200], extracted.kind, doc["id"]))

    #embeddings for the chunks in batches, false when cancelled
    async def indexChunks(self, doc, rows, handle, warnings):
        router = self.ctx.router
        if not router.has("embed"):
            warnings.append("No embedding model: search uses keywords only.")
            return True
        for start in range(0, len(rows), embedBatch):
            if handle.cancelled():
                return False
            handle.progress(0.4 + 0.3 * start / len(rows), f"Indexing {doc['filename']} ({start}/{len(rows)} passages)")
            part = rows[start:start + embedBatch]
            texts = []
            for row in part:
                texts.append(embedText(row))
            vectors = await router.embed(texts)
            updates = []
            for i in range(len(part)):
                updates.append((toBlob(vectors[i]), part[i]["id"]))
            with self.db.tx() as conn:
                conn.executemany("UPDATE chunks SET embedding=? WHERE id=?", updates)
        self.db.setMeta("embed_model", router.modelFor("embed") or "")
        return True

    #a short summary and a better title when the file has none
    async def summarise(self, doc, extracted, rows, handle, warnings):
        handle.progress(0.72, "Summarising")
        messages = summaryMessages(doc["filename"], excerptOf(rows))
        try:
            summary = await self.ctx.router.askJson("summarise", docSummarySchema, messages, maxTokens=600)
        except AIUnavailable as error:
            warnings.append(f"Summary unavailable: {error}")
            return
        title = summary["title"]
        if extracted.title and extracted.title != Path(doc["filename"]).stem:
            title = extracted.title
        sql = "UPDATE documents SET summary=?, title=? WHERE id=?"
        self.db.execute(sql, (summary["summary"], title[:200], doc["id"]))

    #the concepts of the document go into the curriculum, a module plans its own concepts instead
    async def mapConcepts(self, doc, rows, handle, warnings):
        space = self.db.one("SELECT goal, profile_json FROM spaces WHERE id=?", (doc["space_id"],))
        isModule = False
        if space:
            isModule = bool(json.loads(space["profile_json"] or "{}").get("module"))
        if not isModule:
            handle.progress(0.78, "Mapping the concepts in this material")
            goal = ""
            if space:
                goal = space["goal"]

            def report(fraction, message):
                handle.progress(0.78 + 0.2 * fraction, message)

            try:
                created = await self.curriculum.planFromDocument(doc["space_id"], doc["id"], goal, progress=report)
                handle.progress(0.99, f"Added {len(created)} new concepts")
            except AIUnavailable as error:
                warnings.append(f"Concept mapping unavailable: {error}")
        if warnings:
            self.db.execute("UPDATE documents SET error=? WHERE id=?", ("; ".join(warnings)[:500], doc["id"]))
        event = {"document": doc["id"], "chunks": len(rows), "warnings": warnings}
        self.db.logEvent(doc["space_id"], "document_ready", event)
