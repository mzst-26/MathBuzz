#hybrid retrieval, full text search (bm25) and cosine similarity over stored embeddings joined by rank fusion
import re
import threading

import numpy as np


rrfK = 60
tokenPattern = re.compile(r"[\w]+", re.UNICODE)
stopWords = {"the", "a", "an", "of", "to", "and", "or", "is", "are", "what", "how", "why", "in", "on", "for",
             "do", "does", "i", "me", "my", "it", "this", "that", "with", "be", "can", "you", "explain"}
chunkColumns = "c.id, c.document_id, c.heading, c.page, c.page_end, c.text, d.filename"


#a float32 vector scaled to length one, stored as bytes
def toBlob(vector):
    array = np.asarray(vector, dtype=np.float32)
    length = np.linalg.norm(array)
    if length > 0:
        array = array / length
    return array.tobytes()


#the vector of a stored blob
def fromBlob(blob):
    return np.frombuffer(blob, dtype=np.float32)


#a passage of the material with where it came from
class Hit:

    def __init__(self, chunkId, documentId, filename, heading, page, pageEnd, text, score):
        self.chunkId = chunkId
        self.documentId = documentId
        self.filename = filename
        self.heading = heading
        self.page = page
        self.pageEnd = pageEnd
        self.text = text
        self.score = score

    #the short source name shown next to a citation
    def citeLabel(self):
        if self.page:
            if self.pageEnd and self.pageEnd != self.page:
                return f"{self.filename}, pp. {self.page}–{self.pageEnd}"
            return f"{self.filename}, p. {self.page}"
        return self.filename


#the hit of a chunk row
def hitOf(row, score):
    return Hit(row["id"], row["document_id"], row["filename"], row["heading"], row["page"], row["page_end"],
               row["text"], score)


#the most common vector length, vectors of another length (an old model) are ignored
def commonLength(rows):
    counts = {}
    for row in rows:
        size = len(row["embedding"])
        counts[size] = counts.get(size, 0) + 1
    best = 0
    bestCount = -1
    for size in counts:
        if counts[size] > bestCount:
            best = size
            bestCount = counts[size]
    return best


#an in memory matrix per space, rebuilt when the number of chunks changes
class VectorIndex:

    def __init__(self, db):
        self.db = db
        self.cache = {}
        self.lock = threading.Lock()

    #forget the matrix of a space, call it when its chunks change
    def invalidate(self, spaceId):
        with self.lock:
            self.cache.pop(spaceId, None)

    #the chunk ids and the matrix of a space
    def matrix(self, spaceId):
        sql = "SELECT COUNT(*) AS n, COALESCE(MAX(id),0) AS m FROM chunks WHERE space_id=? AND embedding IS NOT NULL"
        count = self.db.one(sql, (spaceId,))
        stamp = count["n"] * 1000003 + count["m"]
        with self.lock:
            cached = self.cache.get(spaceId)
            if cached and cached[0] == stamp:
                return cached[1], cached[2]
        rows = self.db.all("SELECT id, embedding FROM chunks WHERE space_id=? AND embedding IS NOT NULL", (spaceId,))
        if not rows:
            ids = np.zeros(0, dtype=np.int64)
            matrix = np.zeros((0, 1), dtype=np.float32)
        else:
            size = commonLength(rows)
            idList = []
            vectors = []
            for row in rows:
                if len(row["embedding"]) == size:
                    idList.append(row["id"])
                    vectors.append(fromBlob(row["embedding"]))
            ids = np.array(idList, dtype=np.int64)
            matrix = np.vstack(vectors)
        with self.lock:
            self.cache[spaceId] = (stamp, ids, matrix)
        return ids, matrix

    #the k chunk ids closest to a query vector as (chunk id, similarity)
    def search(self, spaceId, queryVector, k):
        ids, matrix = self.matrix(spaceId)
        if len(ids) == 0:
            return []
        query = fromBlob(toBlob(queryVector))
        if query.shape[0] != matrix.shape[1]:
            return []
        sims = matrix @ query
        k = min(k, len(ids))
        top = np.argpartition(-sims, k - 1)[:k]
        top = top[np.argsort(-sims[top])]
        found = []
        for i in top:
            found.append((int(ids[i]), float(sims[i])))
        return found


#the query for the full text index, stop words are dropped and the terms are joined with OR
def ftsQuery(text):
    terms = []
    for term in tokenPattern.findall(text.lower()):
        if term not in stopWords and len(term) > 1:
            terms.append(f'"{term}"')
    return " OR ".join(terms[:24])


#the score of a fused id, used to sort best first
class FusedScore:

    def __init__(self, fused):
        self.fused = fused

    def __call__(self, chunkId):
        return -self.fused[chunkId]


#finds passages of the student material, keywords and meaning together
class Retriever:

    def __init__(self, db, router=None):
        self.db = db
        self.router = router
        self.vectors = VectorIndex(db)

    #bm25 matches as (chunk id, score)
    def keyword(self, spaceId, query, k=20):
        text = ftsQuery(query)
        if not text:
            return []
        sql = ("SELECT c.id AS id, bm25(chunks_fts) AS s FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
               "WHERE chunks_fts MATCH ? AND c.space_id = ? ORDER BY s LIMIT ?")
        found = []
        for row in self.db.all(sql, (text, spaceId, k)):
            found.append((row["id"], -row["s"]))
        return found

    #the best passages for a query, optionally only from some documents
    async def search(self, spaceId, query, k=6, documentIds=None):
        lists = [self.keyword(spaceId, query, k=4 * k)]
        if self.router is not None and self.router.has("embed"):
            try:
                vectors = await self.router.embed([query])
                lists.append(self.vectors.search(spaceId, vectors[0], 4 * k))
            except Exception:
                #retrieval falls back to keywords when the embedder fails
                pass
        fused = {}
        for found in lists:
            rank = 0
            for chunkId, score in found:
                fused[chunkId] = fused.get(chunkId, 0.0) + 1.0 / (rrfK + rank + 1)
                rank += 1
        if not fused:
            return []
        ids = sorted(fused, key=FusedScore(fused))
        marks = ",".join("?" * len(ids))
        sql = f"SELECT {chunkColumns} FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id IN ({marks})"
        byId = {}
        for row in self.db.all(sql, tuple(ids)):
            byId[row["id"]] = row
        hits = []
        for chunkId in ids:
            row = byId.get(chunkId)
            if not row:
                continue
            if documentIds and row["document_id"] not in documentIds:
                continue
            hits.append(hitOf(row, fused[chunkId]))
            if len(hits) >= k:
                break
        return hits

    #the passages a concept was taken from
    def chunksForConcept(self, conceptId, limit=4):
        sql = (f"SELECT {chunkColumns} FROM concept_sources s JOIN chunks c ON c.id = s.chunk_id "
               "JOIN documents d ON d.id = c.document_id WHERE s.concept_id = ? "
               "ORDER BY c.document_id, c.ordinal LIMIT ?")
        hits = []
        for row in self.db.all(sql, (conceptId, limit)):
            hits.append(hitOf(row, 1.0))
        return hits
