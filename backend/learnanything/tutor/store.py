#what the tutor reads and writes in the database, the profile, the chat history and the saved messages
import json

from ..ai.providers import ChatMessage
from ..core.ids import newId
from ..core.ids import now
from ..ingest.chunking import countTokens

historyTokens = 2500


#reads and writes the messages of a space
class TutorStore:

    def __init__(self, db):
        self.db = db

    #the profile of a space with its goal
    def profile(self, spaceId):
        row = self.db.one("SELECT profile_json, goal FROM spaces WHERE id=?", (spaceId,))
        profile = {}
        goal = ""
        if row:
            profile = json.loads(row["profile_json"] or "{}")
            goal = row["goal"]
        profile["goal"] = goal
        return profile

    #the latest messages as chat messages, oldest first, within the token budget
    def history(self, spaceId):
        sql = ("SELECT role, content FROM messages WHERE space_id=? AND kind IN ('chat','lesson') "
               "ORDER BY created_at DESC LIMIT 16")
        kept = []
        used = 0
        for row in self.db.all(sql, (spaceId,)):
            tokens = countTokens(row["content"])
            if used + tokens > historyTokens and kept:
                break
            role = "user"
            if row["role"] == "assistant":
                role = "assistant"
            kept.append(ChatMessage(role, row["content"][:6000]))
            used += tokens
        kept.reverse()
        return kept

    #store a message and touch the space
    def save(self, spaceId, role, content, kind="chat", conceptId=None, meta=None):
        messageId = newId()
        sql = ("INSERT INTO messages(id, space_id, role, kind, content, concept_id, meta_json, created_at) "
               "VALUES (?,?,?,?,?,?,?,?)")
        self.db.execute(sql, (messageId, spaceId, role, kind, content, conceptId, json.dumps(meta or {}), now()))
        self.db.execute("UPDATE spaces SET updated_at=? WHERE id=?", (now(), spaceId))
        return messageId

    #true when the space has no messages yet or the first intake still has to be retried
    def needsIntake(self, spaceId, profile):
        row = self.db.one("SELECT COUNT(*) AS n FROM messages WHERE space_id=?", (spaceId,))
        first = row["n"] == 0 or bool(profile.get("intake_pending"))
        #a module already has its title, goal and plan
        return first and not profile.get("module")
