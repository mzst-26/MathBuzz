#the evolving curriculum, build and extend the concept graph, keep it a clean dag and edit it
import re

from ..ai.errors import AIUnavailable
from ..ai.roles import checkPlan
from ..ai.roles import conceptPlanSchema
from ..ai.roles import planFromGoalMessages
from ..ai.roles import planFromSectionsMessages
from ..core.ids import newId
from ..core.ids import now
from ..learning import graph
from ..retrieval.search import fromBlob
from ..retrieval.search import toBlob
from . import policy
from .learner import Learner

mergeSimilarity = 0.88
maxActiveConcepts = 60
difficultyOrder = {"intro": 0, "core": 1, "advanced": 2}
maxSections = 60
maxBatches = 10
batchChars = 6000
urlPattern = re.compile(r"https?://\S+|www\.\S+", re.I)
markerPattern = re.compile(r"<<<|>>>")


#concept fields come from documents that may be hostile and are used in later prompts, so links, delimiters and
#control characters are removed, spaces are collapsed and the length is capped
def cleanField(text, limit):
    text = markerPattern.sub("", urlPattern.sub("", text or ""))
    chars = []
    for char in text:
        if char.isprintable():
            chars.append(char)
        else:
            chars.append(" ")
    return re.sub(r"\s+", " ", "".join(chars)).strip()[:limit]


#checks a plan against the keys that already exist in the space
class PlanCheck:

    def __init__(self, keys):
        self.keys = keys

    def __call__(self, plan):
        return checkPlan(plan, self.keys)


#one digest per heading of a document, all chunk ids are kept for traceability
def sectionDigests(chunks):
    sections = []
    for chunk in chunks:
        last = sections[-1] if sections else None
        if last and last["heading"] == chunk["heading"] and len(last["text"]) < 1500:
            last["ids"].append(chunk["id"])
            last["text"] += "\n" + chunk["text"][:600]
        else:
            heading = chunk["heading"] or f"Page {chunk['page'] or ''}".strip()
            sections.append({"heading": heading, "ids": [chunk["id"]], "text": chunk["text"][:900]})
    #a big book is sampled evenly so the extraction stays bounded
    if len(sections) > maxSections:
        step = len(sections) / maxSections
        sampled = []
        for i in range(maxSections):
            sampled.append(sections[int(i * step)])
        sections = sampled
    return sections


#sections grouped into batches of about batchChars characters as (number, heading, digest)
def sectionBatches(sections):
    batches = []
    current = []
    size = 0
    i = 0
    for section in sections:
        digest = section["text"][:900]
        if current and size + len(digest) > batchChars:
            batches.append(current)
            current = []
            size = 0
        current.append((i, section["heading"], digest))
        size += len(digest)
        i += 1
    if current:
        batches.append(current)
    return batches


#the concept most like a vector among the existing ones, or None
def closestConcept(existingVectors, vector):
    query = fromBlob(toBlob(vector))
    best = None
    bestScore = -1.0
    for concept, known in existingVectors:
        if known.shape != query.shape:
            continue
        score = float(known @ query)
        if score > bestScore:
            best = concept
            bestScore = score
    if best is not None and bestScore >= mergeSimilarity:
        return best
    return None


#builds and edits the concept graph of a space
class Curriculum:

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.learner = Learner(ctx.db)
        #planned key to concept id of the last merge, modules read it
        self.lastKeyMap = {}

    #the active concepts of a space
    def existing(self, spaceId):
        sql = "SELECT id, key, name, embedding FROM concepts WHERE space_id=? AND status='active'"
        return self.db.all(sql, (spaceId,))

    #the keys of the active concepts
    def existingKeys(self, spaceId):
        keys = set()
        for row in self.existing(spaceId):
            keys.add(row["key"])
        return keys

    #plan concepts for a goal and merge them into the map
    async def planFromGoal(self, spaceId, goal, level="unknown"):
        keys = self.existingKeys(spaceId)
        hints = await self.sourceHints(spaceId, goal)
        messages = planFromGoalMessages(goal, level, sorted(keys), hints)
        plan = await self.ctx.router.askJson("plan", conceptPlanSchema, messages, check=PlanCheck(keys),
                                             maxTokens=4096)
        return await self.merge(spaceId, plan, origin="goal")

    #a hint for the planner on what the uploaded material covers
    async def sourceHints(self, spaceId, goal):
        hits = await self.ctx.retriever.search(spaceId, goal, k=4)
        if not hits:
            return ""
        headings = set()
        for hit in hits:
            if hit.heading:
                headings.add(hit.heading)
        if not headings:
            return ""
        return "The student's materials include sections on: " + "; ".join(sorted(headings)[:8])

    #concept extraction over section digests in batches, later batches see the keys of earlier ones
    async def planFromDocument(self, spaceId, documentId, goal, progress=None):
        sql = "SELECT id, heading, text, page FROM chunks WHERE document_id=? ORDER BY ordinal"
        chunks = self.db.all(sql, (documentId,))
        if not chunks:
            return []
        sections = sectionDigests(chunks)
        batches = sectionBatches(sections)[:maxBatches]
        created = []
        failures = 0
        i = 0
        for batch in batches:
            if progress:
                progress(i / max(1, len(batches)), f"Mapping concepts ({i + 1}/{len(batches)})")
            i += 1
            keys = self.existingKeys(spaceId)
            messages = planFromSectionsMessages(goal, batch, sorted(keys))
            try:
                plan = await self.ctx.router.askJson("plan", conceptPlanSchema, messages, check=PlanCheck(keys),
                                                     maxTokens=4096)
            except AIUnavailable as error:
                if not self.ctx.router.has("tutor") or self.ctx.router.status == "offline":
                    #the runtime is gone, so this is reported instead of silently mapping nothing
                    raise
                failures += 1
                if failures >= 3:
                    raise AIUnavailable(f"Concept mapping kept failing: {error}") from error
                #one bad batch must not lose the whole document
                continue
            sectionIds = {}
            for number, heading, digest in batch:
                sectionIds[number] = sections[number]["ids"]
            created += await self.merge(spaceId, plan, origin="document", sectionChunks=sectionIds)
        return created

    #embeddings of the planned concepts, None for each when there is no embedder
    async def planVectors(self, concepts):
        vectors = [None] * len(concepts)
        if not self.ctx.router.has("embed"):
            return vectors
        texts = []
        for concept in concepts:
            texts.append(f"{concept['name']}: {concept['summary']}")
        try:
            return await self.ctx.router.embed(texts)
        except Exception:
            return vectors

    #insert one new concept, returns its id
    def insertConcept(self, spaceId, concept, key, origin, position, vector):
        conceptId = newId()
        concept["name"] = cleanField(concept["name"], 120)
        concept["summary"] = cleanField(concept["summary"], 600)
        cleaned = []
        for text in concept["misconceptions"]:
            cleaned.append(cleanField(text, 200))
        concept["misconceptions"] = cleaned
        blob = None
        if vector is not None:
            blob = toBlob(vector)
        sql = ("INSERT INTO concepts(id, space_id, name, key, summary, difficulty, importance, bloom, origin, "
               "position, embedding, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)")
        self.db.execute(sql, (conceptId, spaceId, concept["name"].strip()[:120], key, concept["summary"].strip()[:600],
                              difficultyOrder[concept["difficulty"]], concept["importance"], concept["bloom"], origin,
                              position, blob, now()))
        self.learner.seedMisconceptions(spaceId, conceptId, concept["misconceptions"])
        return conceptId

    #insert or merge the planned concepts, returns the ids of the concepts that were created
    async def merge(self, spaceId, plan, origin, sectionChunks=None):
        existing = self.existing(spaceId)
        byKey = {}
        keyToId = {}
        known = []
        for row in existing:
            byKey[row["key"]] = row
            keyToId[row["key"]] = row["id"]
            if row["embedding"]:
                known.append((row, fromBlob(row["embedding"])))
        concepts = plan["concepts"]
        vectors = await self.planVectors(concepts)
        created = []
        count = len(existing)
        row = self.db.one("SELECT COALESCE(MAX(position), 0) AS p FROM concepts WHERE space_id=?", (spaceId,))
        base = row["p"]
        i = 0
        for concept in concepts:
            key = graph.conceptKey(concept["key"] or concept["name"])
            match = byKey.get(key)
            if match is None and vectors[i] is not None and known:
                match = closestConcept(known, vectors[i])
            if match is not None:
                conceptId = match["id"]
            else:
                if count >= maxActiveConcepts:
                    i += 1
                    continue
                count += 1
                conceptId = self.insertConcept(spaceId, concept, key, origin, base + i + 1, vectors[i])
                byKey[key] = {"id": conceptId, "key": key, "name": concept["name"], "embedding": None}
                created.append(conceptId)
            keyToId[key] = conceptId
            keyToId[concept["key"]] = conceptId
            if sectionChunks:
                self.linkSources(conceptId, concept, sectionChunks)
            i += 1
        self.rebuildEdges(spaceId, self.plannedEdges(concepts, keyToId))
        self.lastKeyMap = keyToId
        self.db.logEvent(spaceId, "plan_merged", {"origin": origin, "created": len(created), "planned": len(concepts)})
        return created

    #the chunks of the source sections a concept comes from
    def linkSources(self, conceptId, concept, sectionChunks):
        for number in concept["sections"]:
            for chunkId in sectionChunks.get(number, [])[:6]:
                self.db.execute("INSERT OR IGNORE INTO concept_sources(concept_id, chunk_id) VALUES (?,?)",
                                (conceptId, chunkId))

    #the prerequisite edges of a plan as (src, dst, weight)
    def plannedEdges(self, concepts, keyToId):
        edges = []
        for concept in concepts:
            dst = keyToId.get(concept["key"]) or keyToId.get(graph.conceptKey(concept["key"] or concept["name"]))
            for prereq in concept["prerequisites"]:
                src = keyToId.get(prereq) or keyToId.get(graph.conceptKey(prereq))
                if src and dst and src != dst:
                    edges.append((src, dst, 1.0))
        return edges

    #rebuild the prerequisite edges as a dag without redundant edges and put the concepts in order
    def rebuildEdges(self, spaceId, add):
        sql = "SELECT id, difficulty, position FROM concepts WHERE space_id=? AND status='active'"
        rows = self.db.all(sql, (spaceId,))
        nodes = []
        for row in rows:
            nodes.append(row["id"])
        sql = "SELECT src, dst, weight FROM concept_edges WHERE space_id=? AND kind='prereq'"
        old = []
        oldKeys = set()
        for row in self.db.all(sql, (spaceId,)):
            old.append((row["src"], row["dst"], row["weight"]))
            oldKeys.add((row["src"], row["dst"]))
        #old edges keep their weight from the evidence and win ties, new edges follow
        ordered = list(old)
        for src, dst, weight in add:
            if (src, dst) not in oldKeys:
                ordered.append((src, dst, weight))
        edges = graph.transitiveReduction(graph.breakCycles(nodes, ordered))
        edgeRows = []
        for src, dst, weight in edges:
            edgeRows.append((spaceId, src, dst, weight))
        with self.db.tx() as conn:
            conn.execute("DELETE FROM concept_edges WHERE space_id=? AND kind='prereq'", (spaceId,))
            conn.executemany("INSERT INTO concept_edges(space_id, src, dst, kind, weight) VALUES (?,?,?, 'prereq', ?)",
                             edgeRows)
        #positions follow a topological order, difficulty then planning order breaks ties
        priority = {}
        for row in rows:
            priority[row["id"]] = row["difficulty"] * 1000 + row["position"]
        ranked = sorted(nodes, key=PriorityKey(priority))
        pairs = []
        for src, dst, weight in edges:
            pairs.append((src, dst))
        order = graph.topoOrder(ranked, pairs, priority)
        updates = []
        for i in range(len(order)):
            updates.append((i + 1, order[i]))
        with self.db.tx() as conn:
            conn.executemany("UPDATE concepts SET position=? WHERE id=?", updates)

    #remove a concept, its prerequisites become prerequisites of its dependents
    def removeConcept(self, conceptId):
        row = self.db.one("SELECT space_id FROM concepts WHERE id=?", (conceptId,))
        if not row:
            return
        pre = []
        for edge in self.db.all("SELECT src FROM concept_edges WHERE dst=? AND kind='prereq'", (conceptId,)):
            pre.append(edge["src"])
        dep = []
        for edge in self.db.all("SELECT dst FROM concept_edges WHERE src=? AND kind='prereq'", (conceptId,)):
            dep.append(edge["dst"])
        self.db.execute("UPDATE concepts SET status='archived' WHERE id=?", (conceptId,))
        self.db.execute("DELETE FROM concept_edges WHERE src=? OR dst=?", (conceptId, conceptId))
        joined = []
        for src in pre:
            for dst in dep:
                joined.append((src, dst, 0.8))
        self.rebuildEdges(row["space_id"], joined)

    #fold one concept into another, the answers, questions and edges move to the kept one
    def mergeConcepts(self, keepId, dropId):
        keep = self.db.one("SELECT space_id FROM concepts WHERE id=?", (keepId,))
        if not keep or keepId == dropId:
            return
        with self.db.tx() as conn:
            conn.execute("INSERT OR IGNORE INTO concept_sources(concept_id, chunk_id) SELECT ?, chunk_id "
                         "FROM concept_sources WHERE concept_id=?", (keepId, dropId))
            for table in ("questions", "attempts", "misconceptions", "lessons"):
                conn.execute(f"UPDATE {table} SET concept_id=? WHERE concept_id=?", (keepId, dropId))
        joined = []
        sql = "SELECT src, weight FROM concept_edges WHERE dst=? AND kind='prereq'"
        for edge in self.db.all(sql, (dropId,)):
            joined.append((edge["src"], keepId, edge["weight"]))
        sql = "SELECT dst, weight FROM concept_edges WHERE src=? AND kind='prereq'"
        for edge in self.db.all(sql, (dropId,)):
            joined.append((keepId, edge["dst"], edge["weight"]))
        self.db.execute("UPDATE concepts SET status='archived' WHERE id=?", (dropId,))
        self.db.execute("DELETE FROM concept_edges WHERE src=? OR dst=?", (dropId, dropId))
        self.rebuildEdges(keep["space_id"], joined)

    #the student adds or removes a prerequisite
    def setPrerequisite(self, src, dst, present):
        row = self.db.one("SELECT space_id FROM concepts WHERE id=?", (dst,))
        if not row:
            return
        if present:
            self.rebuildEdges(row["space_id"], [(src, dst, 1.0)])
        else:
            self.db.execute("DELETE FROM concept_edges WHERE src=? AND dst=? AND kind='prereq'", (src, dst))

    #a probe showed the prerequisite is solid, so the failure is not explained by it and the edge is trusted less
    def weakenEdge(self, src, dst, factor=0.5):
        edge = self.db.one("SELECT weight FROM concept_edges WHERE src=? AND dst=? AND kind='prereq'", (src, dst))
        if not edge:
            return
        weight = edge["weight"] * factor
        if weight < 0.3:
            self.db.execute("DELETE FROM concept_edges WHERE src=? AND dst=? AND kind='prereq'", (src, dst))
        else:
            self.db.execute("UPDATE concept_edges SET weight=? WHERE src=? AND dst=? AND kind='prereq'",
                            (weight, src, dst))

    #what the student should do next
    def nextStep(self, spaceId, rng=None):
        return policy.nextStep(self.db, self.learner, spaceId, rng)



#the priority of a node, used to sort
class PriorityKey:

    def __init__(self, priority):
        self.priority = priority

    def __call__(self, node):
        return self.priority[node]
