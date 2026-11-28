#the tutor memory in the tutor_memory table, preferences and facts are shared by every module, the rest per module
import json
import time

from .memory import memAdd
from .memory import memEvict
from .memory import memItem
from .memory import memMax
from .memory import memRetrieve
from .memory import memSanitize
from .memory import memText

#kinds that describe the student, not one module
globalKinds = ("preference", "fact-about-me")
#the most answer keys read from the questions of a module
maxSecretRows = 400
#the most items the Memory view lists
listLimit = 200


#an item dict from a row
def rowItem(row):
    return {"id": row["id"], "space_id": row["space_id"], "kind": row["kind"], "text": row["text"],
            "source": row["source"], "page": row["page"], "step": row["step"], "used": row["used"],
            "last": row["last"], "pinned": bool(row["pinned"]), "created": row["created"]}


#sort key for the list, pinned first then the newest
def listKey(item):
    pinned = 1
    if item["pinned"]:
        pinned = 0
    stamp = item["last"] or item["created"]
    return (pinned, -stamp)


#the answer keys of one question, the correct option, the answer and the feedback texts
def questionSecrets(data):
    found = []
    options = data.get("options")
    if not isinstance(options, list):
        options = []
    for option in options:
        if not isinstance(option, dict):
            continue
        text = option.get("text")
        if option.get("correct") and isinstance(text, str) and len(text) >= 12:
            found.append(text)
        for key in ("why", "feedback"):
            if isinstance(option.get(key), str):
                found.append(option[key])
    for key in ("answer", "explanation", "why_right"):
        if isinstance(data.get(key), str):
            found.append(data[key])
    return found


#reads and writes the memory of the tutor
class MemoryStore:

    def __init__(self, db):
        self.db = db

    #the items a module sees, the shared ones and its own
    def items(self, spaceId):
        sql = "SELECT * FROM tutor_memory WHERE space_id IS NULL OR space_id=?"
        found = []
        for row in self.db.all(sql, (spaceId,)):
            found.append(rowItem(row))
        return found

    #the Memory view list, pinned first then the newest
    def listed(self, spaceId):
        found = self.items(spaceId)
        found.sort(key=listKey)
        return found[:listLimit]

    #every answer key of the questions of a module, sentences holding one are never stored
    def secrets(self, spaceId):
        sql = "SELECT data_json FROM questions WHERE space_id=? ORDER BY created_at DESC LIMIT ?"
        found = []
        for row in self.db.all(sql, (spaceId, maxSecretRows)):
            try:
                data = json.loads(row["data_json"] or "{}")
            except ValueError:
                continue
            if isinstance(data, dict):
                found.extend(questionSecrets(data))
        return found

    #add a memory, returns the item and whether it is new, None when nothing is left after the answer keys go
    def add(self, spaceId, data, now=None):
        if now is None:
            now = time.time()
        text = memSanitize(data.get("text"), self.secrets(spaceId))
        if not text:
            return None, False
        data = dict(data)
        data["text"] = text
        scope = spaceId
        if data.get("kind") in globalKinds:
            #a preference or a fact is about the student, not one place in one module
            scope = None
            data["page"] = ""
            data["step"] = ""
        before = []
        for item in self.items(spaceId):
            if item["space_id"] == scope:
                before.append(item)
        after, item, added = memAdd(before, data, now)
        if item is None:
            return None, False
        if not added:
            self.db.execute("UPDATE tutor_memory SET last=? WHERE id=?", (item["last"], item["id"]))
            return item, False
        keep = set()
        for kept in after:
            keep.add(kept["id"])
        with self.db.tx() as conn:
            for old in before:
                if old["id"] not in keep:
                    conn.execute("DELETE FROM tutor_memory WHERE id=?", (old["id"],))
            sql = ("INSERT INTO tutor_memory(id, space_id, kind, text, source, page, step, used, last, pinned, "
                   "created) VALUES (?,?,?,?,?,?,?,?,?,?,?)")
            conn.execute(sql, (item["id"], scope, item["kind"], item["text"], item["source"], item["page"],
                               item["step"], 0, None, 0, now))
        item["space_id"] = scope
        self.evict()
        return item, True

    #keep at most 500 items over every module
    def evict(self):
        everything = []
        for row in self.db.all("SELECT * FROM tutor_memory"):
            everything.append(rowItem(row))
        if len(everything) <= memMax:
            return 0
        kept = set()
        for item in memEvict(everything, memMax):
            kept.add(item["id"])
        dropped = 0
        for item in everything:
            if item["id"] not in kept:
                self.db.execute("DELETE FROM tutor_memory WHERE id=?", (item["id"],))
                dropped += 1
        return dropped

    #one item a module may see, None when there is no such item
    def find(self, spaceId, memId):
        row = self.db.one("SELECT * FROM tutor_memory WHERE id=? AND (space_id IS NULL OR space_id=?)",
                          (memId, spaceId))
        if row is None:
            return None
        return rowItem(row)

    #change the text or the pin of an item, an edited text loses its answer keys too
    def update(self, spaceId, memId, text=None, pinned=None):
        item = self.find(spaceId, memId)
        if item is None:
            return None
        if text is not None:
            clean = memItem({"kind": item["kind"], "text": memSanitize(text, self.secrets(spaceId))}, time.time())
            if clean is None:
                return None
            item["text"] = clean["text"][:memText]
            self.db.execute("UPDATE tutor_memory SET text=? WHERE id=?", (item["text"], memId))
        if pinned is not None:
            item["pinned"] = bool(pinned)
            self.db.execute("UPDATE tutor_memory SET pinned=? WHERE id=?", (int(bool(pinned)), memId))
        return item

    #delete one item, true when it existed
    def delete(self, spaceId, memId):
        if self.find(spaceId, memId) is None:
            return False
        self.db.execute("DELETE FROM tutor_memory WHERE id=?", (memId,))
        return True

    #forget everything a module sees
    def forget(self, spaceId):
        count = len(self.items(spaceId))
        self.db.execute("DELETE FROM tutor_memory WHERE space_id IS NULL OR space_id=?", (spaceId,))
        return count

    #the items for one prompt
    def retrieve(self, spaceId, query="", page="", step=""):
        return memRetrieve(self.items(spaceId), query, page, step)

    #the items a prompt used count once more and were used now
    def touch(self, ids, now=None):
        if now is None:
            now = time.time()
        for memId in ids:
            self.db.execute("UPDATE tutor_memory SET used=used+1, last=? WHERE id=?", (now, memId))

    #the active misconceptions of My learning, shown read only and already in the learner part of the prompt
    def learnerLines(self, spaceId, limit=5):
        sql = ("SELECT description FROM misconceptions WHERE space_id=? AND status='active' "
               "ORDER BY count DESC, created_at DESC LIMIT ?")
        found = []
        for row in self.db.all(sql, (spaceId, limit)):
            found.append(row["description"][:160])
        return found
