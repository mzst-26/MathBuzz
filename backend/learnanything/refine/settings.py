#settings, limits and the two exceptions of the background improver
import json
import logging

from ..mathbuzz.guard import lowMemory
from . import resources

log = logging.getLogger("learnanything.refine")

settingsKey = "refine_settings"
defaultSettings = {"enabled": True, "mode": "balanced", "keep_free_gb": 6.0}
#the new version must beat the old by at least this many rubric points, the sum of 4 criteria
margin = 1.0
benignLogPattern = "off by one: shifted"
taskName = "refine"
#accepted passes of one kind per section and chain before the critic must name new problems
softCap = 2
#never more than this many accepted passes of one kind per section and chain
hardCap = 4
#revisions kept per chain besides its first version
keepRevs = 4
#rejected attempts kept per section and pass kind, the back off needs the recent ones
keepRejected = 8
#a section the student viewed within this many seconds is not improved now
viewSeconds = 60.0
#a new step this similar to an existing one in title or text repeats it
newStepSimilar = 0.8


#the value of a json text, the default when it is empty or broken
def readJson(text, default):
    try:
        if text:
            return json.loads(text)
        return default
    except (TypeError, ValueError):
        return default


#the defaults now: the improver is off on a low memory computer, on otherwise
def currentDefaults():
    out = dict(defaultSettings)
    out["enabled"] = not lowMemory()
    return out


#the saved settings with the defaults for what is missing
def loadSettings(db):
    settings = currentDefaults()
    saved = readJson(db.getMeta(settingsKey), {})
    for key in saved:
        if key in defaultSettings:
            settings[key] = saved[key]
    return settings


#the settings after a change, and a problem text when the change is not allowed
def cleanSettings(patch, current):
    out = dict(current)
    if patch.get("enabled") is not None:
        out["enabled"] = bool(patch["enabled"])
    if patch.get("mode") is not None:
        if patch["mode"] not in resources.modes:
            return None, "mode must be light, balanced or thorough"
        out["mode"] = patch["mode"]
    if patch.get("keep_free_gb") is not None:
        value = float(patch["keep_free_gb"])
        if not 1 <= value <= 256:
            return None, "keep_free_gb must be between 1 and 256"
        out["keep_free_gb"] = round(value, 1)
    return out, ""


#rule 0: foreground work started or the improver was switched off, this unwinds out of a model call and a pass
class Yielded(Exception):
    pass


#rule 0: a pass was turned down, this unwinds out of the model calls and the write with the reason for the log
class Rejected(Exception):

    def __init__(self, reason, scores=None):
        super().__init__(reason)
        self.reason = reason
        self.scores = scores or {}


#the most prompt characters one pass may send to models in total, review and rewrite and the judge (about 9k tokens)
passPromptChars = 36000
#the characters of the section neighbourhood from knowledge.contextFor that go into a prompt
contextChars = 1800
#the passes kept in the budget log
keepBudgetRows = 30
budgetKey = "refine_budget_log"
#seconds a model may stay in memory after a background call, for runtimes that take a keep alive
backgroundKeepAlive = "20s"


#what one pass cost, the prompt characters per model call and the biggest model that was needed
class PassBudget:

    def __init__(self, kind, limit=passPromptChars):
        self.kind = kind
        self.limit = limit
        self.calls = []
        self.models = {}
        self.contextChars = 0

    #count the characters of the messages of one model call
    def addMessages(self, label, messages):
        size = 0
        for message in messages:
            size += len(message.content)
        self.calls.append({"call": label, "chars": size})
        return size

    #count characters that are only estimated, like the judge prompt
    def addEstimate(self, label, size):
        self.calls.append({"call": label, "chars": int(size), "estimated": True})

    #remember the memory a model needs, the peak is the biggest one because models run one at a time
    def useModel(self, name, needBytes):
        if name:
            self.models[name] = int(needBytes or 0)

    def total(self):
        total = 0
        for call in self.calls:
            total += call["chars"]
        return total

    def peakModelBytes(self):
        peak = 0
        for name in self.models:
            peak = max(peak, self.models[name])
        return peak

    #true when the calls so far plus this many characters stay within the limit
    def fits(self, extra):
        return self.total() + extra <= self.limit

    def asDict(self):
        return {"kind": self.kind, "promptChars": self.total(), "limit": self.limit, "calls": self.calls,
                "contextChars": self.contextChars, "peakModelBytes": self.peakModelBytes(),
                "models": self.models}


#log one pass budget and keep the latest ones in the meta table
def saveBudget(db, unitId, sectionId, budget):
    row = budget.asDict()
    row["unitId"] = unitId
    row["sectionId"] = sectionId
    log.info("refine budget %s %s/%s: %d prompt chars of %d, peak model %.1f GB", budget.kind, unitId, sectionId,
             budget.total(), budget.limit, budget.peakModelBytes() / resources.gb)
    rows = readJson(db.getMeta(budgetKey), [])
    rows.append(row)
    db.setMeta(budgetKey, json.dumps(rows[-keepBudgetRows:]))
    return row
