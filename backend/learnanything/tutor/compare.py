#Compare, the same question goes to two models in a random order, the student votes blind and then sees the names
import random
import time

from ..ai.errors import AIUnavailable
from ..core.ids import newId
from .models import chatIds
from .models import displayName
from .prep import TurnPrep
from .prep import answerModel
from .prep import statsMeta
from .scores import votes
from .sources import cleanCitations


#the current model and one other installed model, in a random order, None when fewer than two are installed
def comparePair(ctx, pinned=None, rng=None):
    if rng is None:
        rng = random
    ids = chatIds(ctx.router)
    if len(ids) < 2:
        return None
    current = answerModel(ctx, pinned)
    others = []
    for modelId in ids:
        if modelId != current:
            others.append(modelId)
    other = others[int(rng.random() * len(others))]
    if rng.random() < 0.5:
        return [current, other]
    return [other, current]


#runs one Compare turn and stores the vote
class Compare:

    def __init__(self, tutor):
        self.tutor = tutor
        self.ctx = tutor.ctx
        self.db = tutor.ctx.db

    #stream one side, the events carry the side letter and never the model name
    async def side(self, letter, model, messages, settings, refs, found):
        stats = {}
        parts = []
        yield {"type": "compare_side", "side": letter}
        async for piece in self.ctx.router.streamText("teach", messages, temperature=settings["temperature"],
                                                      maxTokens=settings["maxTokens"], model=model, stats=stats):
            parts.append(piece)
            yield {"type": "token", "side": letter, "text": piece}
        found[letter] = {"model": model, "text": cleanCitations("".join(parts).strip(), len(refs)),
                         "stats": statsMeta(stats)}
        yield {"type": "side_done", "side": letter}

    #stream both answers, A then B so only one model works at a time, then save them for the vote
    async def run(self, spaceId, text, mode="guide", focusId=None, context=None, strategy=None, model=None,
                  chip=None, page="", step="", rng=None):
        pair = comparePair(self.ctx, model, rng)
        if pair is None:
            yield {"type": "error", "text": "Compare needs at least two installed chat models."}
            return
        yield {"type": "status", "text": "Looking through your materials…"}
        gathered = await self.tutor.gather(spaceId, text, mode, focusId, context, strategy, chip)
        refs = gathered["refs"]
        yield {"type": "sources", "sources": refs}
        prep = TurnPrep(self.ctx, spaceId, text, page or "", step or "")
        found = {}
        try:
            for letter, sideModel in (("A", pair[0]), ("B", pair[1])):
                yield {"type": "status", "text": f"Compare: writing answer {letter}…"}
                settings = prep.settings(sideModel)
                messages = self.tutor.messagesFor(spaceId, gathered, focusId, prep, settings)
                async for event in self.side(letter, sideModel, messages, settings, refs, found):
                    yield event
        except AIUnavailable as error:
            yield {"type": "error", "text": str(error)}
            return
        yield {"type": "status", "text": ""}
        compareId, messageId = self.save(spaceId, text, focusId, gathered, found, page, step)
        prep.touch()
        yield {"type": "done", "compare_id": compareId, "message_id": messageId, "content": found["A"]["text"],
               "content_b": found["B"]["text"], "mode": gathered["mode"]}

    #save the question, answer A as the turn of the conversation and the pair for the vote
    def save(self, spaceId, text, focusId, gathered, found, page, step):
        store = self.tutor.store
        compareId = newId()
        store.save(spaceId, "user", text, conceptId=focusId)
        meta = {"sources": gathered["refs"][:3], "all_sources": gathered["refs"], "mode": gathered["mode"],
                "compare_id": compareId, "question": text[:200], "page": page or "", "step": step or ""}
        messageId = store.save(spaceId, "assistant", found["A"]["text"], conceptId=focusId, meta=meta)
        a = found["A"]["stats"]
        b = found["B"]["stats"]
        sql = ("INSERT INTO tutor_arena(id, space_id, message_id, mode, question, a_model, b_model, a_text, b_text, "
               "a_tok_per_s, b_tok_per_s, a_latency_ms, b_latency_ms, a_gen_tokens, b_gen_tokens, created_at) "
               "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
        self.db.execute(sql, (compareId, spaceId, messageId, gathered["mode"], text[:1200], found["A"]["model"],
                              found["B"]["model"], found["A"]["text"][:12000], found["B"]["text"][:12000],
                              a.get("tok_per_s"), b.get("tok_per_s"), a.get("latency_ms"), b.get("latency_ms"),
                              a.get("gen_tokens"), b.get("gen_tokens"), time.time()))
        return compareId, messageId

    #store a vote once, B puts the B answer into the conversation, then the names are revealed
    def vote(self, compareId, vote):
        if vote not in votes:
            return None, "Unknown vote"
        row = self.db.one("SELECT * FROM tutor_arena WHERE id=?", (compareId,))
        if row is None:
            return None, "Compare not found"
        if row["vote"] is not None:
            return None, "This Compare already has a vote"
        self.db.execute("UPDATE tutor_arena SET vote=?, voted_at=? WHERE id=?", (vote, time.time(), compareId))
        if vote == "B" and row["message_id"]:
            #the preferred answer stays in the conversation
            self.db.execute("UPDATE messages SET content=? WHERE id=?", (row["b_text"], row["message_id"]))
        winner = None
        if vote == "A":
            winner = row["a_model"]
        if vote == "B":
            winner = row["b_model"]
        return {"vote": vote, "a_model": row["a_model"], "b_model": row["b_model"],
                "a_name": displayName(row["a_model"]), "b_name": displayName(row["b_model"]), "winner": winner}, ""
