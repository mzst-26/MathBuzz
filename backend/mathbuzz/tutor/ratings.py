#the thumbs and Compare votes of tutor answers, saved per model so the scoreboard can rank the models
import json
import time

from .scores import scoreboard


#reads and writes tutor_ratings and the voted rows of tutor_arena
class RatingStore:

    def __init__(self, db):
        self.db = db

    #save or replace the rating of one answer, the last rating of a message is the one that counts
    def save(self, messageId, spaceId, meta, value, reasons=None, note=""):
        model = meta.get("model")
        if not isinstance(model, str) or not model:
            return None
        stamp = time.time()
        sql = ("INSERT INTO tutor_ratings(id, space_id, model, rating, reasons_json, note, mode, tok_per_s, "
               "latency_ms, gen_tokens, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
               "ON CONFLICT(id) DO UPDATE SET rating=excluded.rating, reasons_json=excluded.reasons_json, "
               "note=excluded.note, updated_at=excluded.updated_at")
        values = (messageId, spaceId, model, value, json.dumps(list(reasons or [])), note[:300],
                  str(meta.get("mode") or ""), meta.get("tok_per_s"), meta.get("latency_ms"), meta.get("gen_tokens"),
                  stamp, stamp)
        self.db.execute(sql, values)
        return model

    #every rating as the rows the scoreboard and the adjustments read
    def rows(self):
        found = []
        sql = "SELECT id, model, rating, reasons_json, tok_per_s, updated_at FROM tutor_ratings ORDER BY updated_at"
        for row in self.db.all(sql):
            found.append({"id": row["id"], "model": row["model"], "rating": row["rating"],
                          "reasons": json.loads(row["reasons_json"] or "[]"), "tok_per_s": row["tok_per_s"],
                          "t": row["updated_at"]})
        return found

    #every Compare game with a vote
    def arenaRows(self):
        found = []
        sql = ("SELECT a_model, b_model, vote, a_tok_per_s, b_tok_per_s FROM tutor_arena WHERE vote IS NOT NULL "
               "ORDER BY created_at")
        for row in self.db.all(sql):
            found.append({"a_model": row["a_model"], "b_model": row["b_model"], "vote": row["vote"],
                          "a_tok_per_s": row["a_tok_per_s"], "b_tok_per_s": row["b_tok_per_s"]})
        return found

    #the scoreboard of the given models plus any model that has ratings
    def board(self, ids):
        return scoreboard(self.rows(), self.arenaRows(), ids)
