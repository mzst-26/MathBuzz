#gathers what a course needs, in order the space documents, offline references, the models own knowledge, then
#the web only when the learner allowed it, it never invents so too little knowledge becomes questions
import json

from ..core.ids import now
from .allow import loadSites
from .check import askCheck
from .check import fallbackQuestions
from .offline import searchOffline
from .settings import webAllowed
from .store import chunkIdsOf
from .store import sourceOf
from .store import storeText
from .webfind import researchWeb

lastKey = "research.last."
enoughPassages = 3
enoughChars = 1200
modelSource = {"id": "model", "kind": "model", "title": "The model's own knowledge", "url": "", "chunkIds": [],
               "trust": "uncertain", "label": "Not checked against a source", "documentId": None}


#the source record of a stored document
def sourceRecord(db, docId):
    doc = db.one("SELECT filename, title FROM documents WHERE id=?", (docId,))
    if not doc:
        return None
    details = sourceOf(db, docId) or {}
    title = details.get("title") or doc["title"] or doc["filename"]
    return {"id": docId, "kind": details.get("kind", "document"), "title": title, "url": details.get("url", ""),
            "chunkIds": chunkIdsOf(db, docId), "trust": details.get("trust", "established"),
            "label": details.get("label", "Your material"), "documentId": docId}


#the passages of the space that match the words of the request, not only near in meaning
async def relevantHits(ctx, spaceId, request):
    hits = await ctx.retriever.search(spaceId, request, k=6)
    keywordIds = {}
    for chunkId, score in ctx.retriever.keyword(spaceId, request, k=24):
        keywordIds[chunkId] = True
    found = []
    for hit in hits:
        if hit.chunkId in keywordIds:
            found.append(hit)
    return found


#the document ids of hits, each once and in order
def documentsOf(hits):
    ids = []
    for hit in hits:
        if hit.documentId not in ids:
            ids.append(hit.documentId)
    return ids


#true when the passages are many or long enough to write from without asking the model
def plentiful(hits):
    total = 0
    for hit in hits:
        total += len(hit.text)
    return len(hits) >= enoughPassages or total >= enoughChars


#the evidence lines the check reads
def evidenceOf(hits, articles):
    lines = []
    for hit in hits:
        lines.append({"title": hit.filename, "excerpt": hit.text})
    for article in articles:
        lines.append({"title": article["title"], "excerpt": article["text"]})
    return lines


#store the offline articles as documents, returns the new document ids
async def storeArticles(ctx, spaceId, articles):
    ids = []
    for article in articles:
        details = {"kind": "kiwix", "url": "", "trust": "established", "label": "Offline encyclopedia",
                   "site": article.get("book", "")}
        docId = await storeText(ctx, spaceId, article["title"] or "Article", article["text"], details)
        if docId:
            ids.append(docId)
    return ids


#the sources of document ids, plus the model when no source stands behind the answer
def sourcesOf(db, docIds, addModel):
    found = []
    for docId in docIds:
        record = sourceRecord(db, docId)
        if record:
            found.append(record)
    if addModel:
        found.append(dict(modelSource))
    return found


#remember the last result of a space so the interface can show it again
def saveLast(db, spaceId, request, result):
    saved = dict(result)
    saved["request"] = request
    saved["at"] = now()
    db.setMeta(lastKey + spaceId, json.dumps(saved))


#the last result of a space or None
def lastResult(db, spaceId):
    raw = db.getMeta(lastKey + spaceId)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


#the answer shape every caller reads
def answer(docIds, sufficient, questions, sources, basis):
    return {"documents": docIds, "sufficient": sufficient, "questions": questions, "sources": sources,
            "basis": basis, "needsSources": [], "confident": [], "webUsed": False}


#gather what the request needs, prefs may hold level and similar
async def gather(ctx, spaceId, request, prefs=None):
    prefs = prefs or {}
    request = (request or "").strip()
    db = ctx.db
    hits = await relevantHits(ctx, spaceId, request)
    docIds = documentsOf(hits)
    if plentiful(hits):
        result = answer(docIds, True, [], sourcesOf(db, docIds, False), "documents")
        saveLast(db, spaceId, request, result)
        return result
    articles = await searchOffline(ctx, request)
    docIds = docIds + await storeArticles(ctx, spaceId, articles)
    check = await askCheck(ctx, request, evidenceOf(hits, articles), prefs)
    basis = "documents"
    if not hits and docIds:
        basis = "offline"
    webUsed = False
    sufficient = bool(check["enough"])
    if not sufficient and webAllowed(db):
        webUsed = True
        webIds = await researchWeb(ctx, spaceId, request, check.get("suggestUrls", []), loadSites())
        if webIds:
            docIds = docIds + webIds
            sufficient = True
            basis = "web"
    if sufficient and not docIds:
        basis = "knowledge"
    questions = []
    if not sufficient:
        basis = "none"
        questions = check.get("questions") or fallbackQuestions(request)
    result = answer(docIds, sufficient, questions, sourcesOf(db, docIds, bool(check["enough"])), basis)
    result["needsSources"] = check.get("needsSources", [])
    result["confident"] = check.get("confident", [])
    result["webUsed"] = webUsed
    saveLast(db, spaceId, request, result)
    return result
