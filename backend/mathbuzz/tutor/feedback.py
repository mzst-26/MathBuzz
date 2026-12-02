#a rating of a tutor answer counts for its model, adjusts the model after repeated reasons and may become memory
import json

from .adapt import AdaptStore
from .adapt import feedbackPreferences
from .memstore import MemoryStore
from .models import displayName
from .ratings import RatingStore

#the meta key under which the preferences already saved from feedback are listed
savedPrefsKey = "tutor_feedback_prefs"


#the text of a helpful answer memory, the question first for a normal answer
def helpfulText(meta, content):
    if meta.get("mode") == "draw" and isinstance(meta.get("chart"), dict):
        chart = meta["chart"]
        return f"A {chart.get('type', 'simple')} chart helped: {chart.get('title', '')}"
    question = str(meta.get("question") or "")
    if question:
        return f"Q: {question[:80]} A: {content}"
    return content


#save the answer as a helpful answer of its step, the source says whether a rating or the student kept it
def rememberAnswer(ctx, spaceId, messageId, source):
    row = ctx.db.one("SELECT content, meta_json FROM messages WHERE id=? AND space_id=? AND role='assistant'",
                     (messageId, spaceId))
    if row is None:
        return None
    meta = json.loads(row["meta_json"] or "{}")
    if meta.get("stopped"):
        return None
    text = helpfulText(meta, row["content"])
    item, added = MemoryStore(ctx.db).add(spaceId, {"kind": "good-answer", "text": text, "source": source,
                                                    "page": meta.get("page") or "", "step": meta.get("step") or ""})
    return item


#reasons given 3 times over all models become memory preferences, each one once
def savePreferences(ctx, spaceId, rows):
    saved = json.loads(ctx.db.getMeta(savedPrefsKey, "[]") or "[]")
    fresh = []
    for pref in feedbackPreferences(rows):
        if pref["key"] in saved:
            continue
        MemoryStore(ctx.db).add(spaceId, {"kind": "preference", "text": pref["text"], "source": "feedback"})
        saved.append(pref["key"])
        fresh.append(pref["text"])
    if fresh:
        ctx.db.setMeta(savedPrefsKey, json.dumps(saved))
    return fresh


#store the rating for the model of the message and answer what changed
def rateModel(ctx, spaceId, messageId, meta, value, reasons, note):
    result = {"model": meta.get("model"), "name": displayName(meta.get("model") or ""), "adapted": [],
              "remembered": False}
    ratings = RatingStore(ctx.db)
    model = ratings.save(messageId, spaceId, meta, value, reasons or [], note or "")
    if value == 1 and not meta.get("stopped"):
        result["remembered"] = rememberAnswer(ctx, spaceId, messageId, "feedback") is not None
    if model is None or value != -1 or not reasons:
        return result
    rows = ratings.rows()
    adapt, fresh = AdaptStore(ctx.db).refresh(model, rows)
    for rule in fresh:
        result["adapted"].append(rule["action"])
    result["preferences"] = savePreferences(ctx, spaceId, rows)
    return result
