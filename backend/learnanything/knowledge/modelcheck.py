#the optional small model check, it only looks at pairs the cheap rules left open and writes nothing it cannot back up
from ..ai.errors import AIUnavailable
from ..ai.fence import fence
from ..ai.fence import untrustedRule
from ..ai.providers import ChatMessage
from .issues import finding
from .issues import record
from .text import shorten

taskName = "knowledge"
pairSchema = {
    "type": "object", "title": "SectionPair",
    "properties": {"contradicts": {"type": "boolean"}, "detail": {"type": "string", "default": ""}},
    "required": ["contradicts"],
}


#the messages that ask whether two section summaries contradict each other
def pairMessages(first, second):
    system = ("You check two short summaries of sections of one course for a contradiction: a different value, a "
              "different definition of the same term. Answer contradicts true only when they cannot both be right. "
              "Different topics or different levels of detail are not a contradiction. " + untrustedRule)
    user = (f"Section A: {first['title']}\n{fence(first['summary'], 'A')[0]}\n"
            f"Section B: {second['title']}\n{fence(second['summary'], 'B')[0]}\nDo they contradict?")
    return [ChatMessage("system", system), ChatMessage("user", user)]


#pairs of linked sections with a summary each, at most limit of them
def linkedPairs(db, spaceId, limit):
    sql = ("SELECT a.id AS aid, a.title AS atitle, a.summary AS asummary, b.id AS bid, b.title AS btitle, "
           "b.summary AS bsummary FROM knowledge_links l JOIN knowledge_sections a ON a.id=l.src JOIN "
           "knowledge_sections b ON b.id=l.dst WHERE l.space_id=? AND l.kind IN ('references','prerequisite') AND "
           "a.summary!='' AND b.summary!='' ORDER BY a.position LIMIT ?")
    return db.all(sql, (spaceId, limit))


#ask a small model about linked pairs one at a time, returns the new findings, a model that is down gives none
async def modelIssues(db, router, spaceId, model, limit=4, call=None):
    found = []
    for row in linkedPairs(db, spaceId, limit):
        first = {"title": row["atitle"], "summary": shorten(row["asummary"], 240)}
        second = {"title": row["btitle"], "summary": shorten(row["bsummary"], 240)}
        coroutine = router.askJson(taskName, pairSchema, pairMessages(first, second), models=[model],
                                   temperature=0.0, maxTokens=200)
        try:
            if call is not None:
                answer = await call(coroutine)
            else:
                answer = await coroutine
        except AIUnavailable:
            break
        if answer.get("contradicts"):
            detail = shorten(answer.get("detail") or "the summaries seem to contradict each other", 240)
            found.append(finding("inconsistency", "model-check", row["aid"], row["bid"], "", detail))
    record(db, spaceId, found, ("model-check",))
    return found
