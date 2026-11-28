#uploaded documents, list, upload, delete, retry, the file itself, passages and search
from starlette.responses import FileResponse
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..core.ids import now
from ..ingest.pipeline import Ingestor
from ..ingest.units import UnsupportedFile
from .http import httpError
from .http import readQuery
from .http import validationError
from .shared import badPathNumber
from .shared import ctxOf
from .shared import findSpace
from .shared import missingSpace

maxFilesPerUpload = 20
imageTypes = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
              ".gif": "image/gif"}
searchSchema = {
    "type": "object",
    "properties": {"q": {"type": "string"}},
    "required": ["q"],
}
#a pdf is shown by the viewer of the browser, everything else is fully sandboxed
pdfPolicy = "default-src 'self'; object-src 'self'"
sandboxPolicy = "sandbox; default-src 'none'; img-src 'self'"


#a document as the interface sees it, with the state of its latest job
def docPublic(doc, job=None):
    data = {"id": doc["id"], "filename": doc["filename"], "kind": doc["kind"], "size": doc["size"],
            "status": doc["status"], "error": doc["error"], "pages": doc["pages"], "title": doc["title"],
            "summary": doc["summary"], "created_at": doc["created_at"], "job": None}
    if job:
        data["job"] = {"progress": job["progress"], "message": job["message"], "status": job["status"]}
    return data


#the documents of a space, the newest first
async def listDocuments(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    found = []
    sql = "SELECT * FROM documents WHERE space_id=? ORDER BY created_at DESC"
    for doc in ctx.db.all(sql, (spaceId,)):
        job = ctx.db.one("SELECT * FROM jobs WHERE ref_id=? ORDER BY created_at DESC LIMIT 1", (doc["id"],))
        found.append(docPublic(doc, job))
    return JSONResponse(found)


#upload up to twenty files, each file gets its own result
async def uploadDocuments(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    form = await request.form()
    files = []
    for item in form.getlist("files"):
        if hasattr(item, "filename"):
            files.append(item)
    if not files:
        item = {"loc": ["files"], "msg": "Field required"}
        return validationError([item])
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    ingestor = Ingestor(ctx)
    results = []
    limit = ctx.settings.maxUploadMb * 1024 * 1024
    for upload in files[:maxFilesPerUpload]:
        data = await upload.read(limit + 1)
        try:
            found = ingestor.accept(spaceId, upload.filename or "upload", data)
            result = {"filename": upload.filename, "ok": True}
            result.update(found)
            results.append(result)
        except UnsupportedFile as error:
            results.append({"filename": upload.filename, "ok": False, "error": str(error)})
    return JSONResponse(results)


#delete a document and its file, its jobs stop
async def deleteDocument(request):
    ctx = ctxOf(request)
    docId = request.path_params["docId"]
    doc = ctx.db.one("SELECT * FROM documents WHERE id=?", (docId,))
    if not doc:
        return httpError(404, "Document not found")
    sql = "UPDATE jobs SET status='cancelled', updated_at=? WHERE ref_id=? AND status IN ('queued','running')"
    ctx.db.execute(sql, (now(), docId))
    Ingestor(ctx).filePath(doc).unlink(missing_ok=True)
    ctx.db.execute("DELETE FROM documents WHERE id=?", (docId,))
    ctx.retriever.vectors.invalidate(doc["space_id"])
    return JSONResponse({"ok": True})


#read a document again
async def retryDocument(request):
    ctx = ctxOf(request)
    docId = request.path_params["docId"]
    if not ctx.db.one("SELECT 1 FROM documents WHERE id=?", (docId,)):
        return httpError(404, "Document not found")
    ctx.db.execute("UPDATE documents SET status='queued', error=NULL WHERE id=?", (docId,))
    Ingestor(ctx).submit(docId)
    return JSONResponse({"ok": True})


#the media type a stored file is served with, None means it is downloaded and never shown
def mediaTypeOf(doc, path):
    if doc["kind"] == "pdf":
        return "application/pdf"
    if doc["kind"] == "image":
        return imageTypes.get(path.suffix.lower())
    return None


#the uploaded file, shown only for a pdf or an image, anything else is a download
async def documentFile(request):
    ctx = ctxOf(request)
    doc = ctx.db.one("SELECT * FROM documents WHERE id=?", (request.path_params["docId"],))
    if not doc:
        return httpError(404, "Document not found")
    path = Ingestor(ctx).filePath(doc)
    if not path.exists():
        return httpError(404, "File missing")
    media = mediaTypeOf(doc, path)
    if media:
        response = FileResponse(path, media_type=media, headers={"Content-Disposition": "inline"})
    else:
        #uploaded html or text is never rendered as a page
        response = FileResponse(path, media_type="application/octet-stream", filename=doc["filename"])
    if doc["kind"] == "pdf":
        response.headers["Content-Security-Policy"] = pdfPolicy
    else:
        response.headers["Content-Security-Policy"] = sandboxPolicy
    #files open in their own tab, only this origin may load them, and they carry no embedder policy because
    #require-corp on a top level pdf can stop the pdf viewer of chrome (docs/ARCHITECTURE.md section 6)
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    response.headers["Cross-Origin-Embedder-Policy"] = "unsafe-none"
    return response


#one passage of a document, for the citations
async def getChunk(request):
    ctx = ctxOf(request)
    text = request.path_params["chunkId"]
    if not text.isdigit():
        return badPathNumber("chunkId")
    chunkId = int(text)
    if not 0 < chunkId < 2 ** 62:
        return httpError(404, "Passage not found")
    sql = ("SELECT c.id, c.document_id, c.heading, c.page, c.page_end, c.text, d.filename, d.kind "
           "FROM chunks c JOIN documents d ON d.id=c.document_id WHERE c.id=?")
    row = ctx.db.one(sql, (chunkId,))
    if not row:
        return httpError(404, "Passage not found")
    return JSONResponse(row)


#search the material of a space
async def searchSpace(request):
    ctx = ctxOf(request)
    spaceId = request.path_params["spaceId"]
    query, problem = readQuery(request, searchSchema)
    if problem is not None:
        return problem
    if findSpace(ctx, spaceId) is None:
        return missingSpace()
    hits = await ctx.retriever.search(spaceId, query["q"][:500], k=10)
    found = []
    for hit in hits:
        found.append({"chunk_id": hit.chunkId, "document_id": hit.documentId, "label": hit.citeLabel(),
                      "heading": hit.heading, "page": hit.page, "excerpt": hit.text[:400]})
    return JSONResponse(found)


routes = [
    Route("/api/spaces/{spaceId}/documents", listDocuments, methods=["GET"]),
    Route("/api/spaces/{spaceId}/documents", uploadDocuments, methods=["POST"]),
    Route("/api/documents/{docId}", deleteDocument, methods=["DELETE"]),
    Route("/api/documents/{docId}/retry", retryDocument, methods=["POST"]),
    Route("/api/documents/{docId}/file", documentFile, methods=["GET"]),
    Route("/api/chunks/{chunkId}", getChunk, methods=["GET"]),
    Route("/api/spaces/{spaceId}/search", searchSpace, methods=["GET"]),
]
