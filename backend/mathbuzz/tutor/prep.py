#what one tutor answer needs besides the sources, the model, its adjusted settings, memory and the quick action
from .adapt import AdaptStore
from .memory import memBlock
from .memstore import MemoryStore
from .models import chatIds
from .models import chooseModel
from .ratings import RatingStore

#the settings of a normal answer before any automatic adjustment
baseTemperature = 0.5
baseMaxTokens = 1500


#the model of an answer, a pinned model when it is installed, else the Auto choice by score
def answerModel(ctx, pinned=None):
    board = RatingStore(ctx.db).board(chatIds(ctx.router))
    return chooseModel(ctx.router, board, pinned)


#the memory and the per model settings of one answer
class TurnPrep:

    def __init__(self, ctx, spaceId, text, page="", step=""):
        self.ctx = ctx
        self.spaceId = spaceId
        self.memory = MemoryStore(ctx.db)
        self.adapt = AdaptStore(ctx.db)
        self.used = self.memory.retrieve(spaceId, text, page, step)
        self.block = memBlock(self.used)

    #the ids of the memory items this answer reads
    def usedIds(self):
        ids = []
        for item in self.used:
            ids.append(item["id"])
        return ids

    #the temperature, the token limit and the extra rules of a model after its adjustments
    def settings(self, model):
        if not model:
            return {"temperature": baseTemperature, "maxTokens": baseMaxTokens, "extra": []}
        return self.adapt.settingsFor(model, baseTemperature, baseMaxTokens)

    #the system text this answer adds, memory first then the rules of the model
    def extraText(self, settings):
        parts = []
        if self.block:
            parts.append(self.block)
        if settings["extra"]:
            lines = ["Extra rules for this answer:"]
            for line in settings["extra"]:
                lines.append("- " + line)
            parts.append("\n".join(lines))
        return "\n\n".join(parts)

    #the used memory items count once more
    def touch(self):
        self.memory.touch(self.usedIds())


#the measurements of a finished stream for the message meta
def statsMeta(stats):
    meta = {}
    if stats.get("model"):
        meta["model"] = stats["model"]
    for key, name in (("tokPerS", "tok_per_s"), ("ms", "latency_ms"), ("genTokens", "gen_tokens"),
                      ("firstMs", "first_ms")):
        if key in stats:
            meta[name] = stats[key]
    return meta
