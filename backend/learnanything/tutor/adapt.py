#automatic adjustments, the same reason given 3 times for one model changes the settings of that model
import json
import time

from .scores import latestRatings

#the reasons a student can give with a thumbs down, id and label
reasons = [("wrong", "Wrong"), ("long", "Too long"), ("hard", "Too hard"), ("offtopic", "Off-topic"),
           ("page", "Didn't follow the page")]
#how often one reason must be given before the settings change
adaptAt = 3
#the extra prompt line and the action text of each rule, the word limit fits the longer answers of this app
ruleTexts = {
    "long": ("Keep every answer under 120 words.", "shorter answers (60% of the token limit, under 120 words)"),
    "hard": ("Use short sentences and everyday words. Explain every symbol the first time you use it.",
             "simpler words, every symbol explained"),
    "offtopic": ("Answer only the question asked, about this step.", "stay on the question"),
    "page": ("Use the words and numbers of the step and the numbered sources. If something is not in them, say so.",
             "stick to the page text"),
    "wrong": ("If you are not sure, say so and name the part of the step or source to check.",
              "lower temperature (-0.15), admit uncertainty"),
}
#the order the rules are checked in, the same as the Study Hub
ruleOrder = ("long", "hard", "offtopic", "page", "wrong")
#preferences saved to memory when a reason is given 3 times over all models
preferenceTexts = {
    "long": "Keep answers short: about 120 words, one idea at a time.",
    "hard": "Explain in simpler words with a small numeric example before any notation.",
}


#the ids of the known reasons
def reasonIds():
    found = []
    for pair in reasons:
        found.append(pair[0])
    return found


#the label of a reason id
def reasonLabel(reasonId):
    for pair in reasons:
        if pair[0] == reasonId:
            return pair[1]
    return reasonId


#the time of a rating row, 0 when it has none
def rowTime(row):
    value = row.get("t")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    return 0


#the reasons of thumbs down ratings for one model since a time and the settings they cause
def adaptFor(rows, modelId, since=0):
    known = reasonIds()
    counts = {}
    for row in latestRatings(rows):
        if row["model"] != modelId or row["rating"] != -1 or rowTime(row) < since:
            continue
        given = row.get("reasons")
        if not isinstance(given, list):
            continue
        for reason in given:
            if reason in known:
                counts[reason] = counts.get(reason, 0) + 1
    adapt = {"counts": counts, "maxNewFactor": 1, "tempDelta": 0, "extra": [], "rules": []}
    for reason in ruleOrder:
        if counts.get(reason, 0) < adaptAt:
            continue
        line, action = ruleTexts[reason]
        adapt["extra"].append(line)
        adapt["rules"].append({"reason": reason, "n": counts[reason], "action": action})
        if reason == "long":
            adapt["maxNewFactor"] = 0.6
        if reason == "wrong":
            adapt["tempDelta"] = -0.15
    return adapt


#a number kept inside a range, the fallback when it is not a number
def clampNumber(value, low, high, fallback):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return fallback
    return min(high, max(low, value))


#the generation settings of a model after its adjustments
def modelSettings(baseTemperature, baseMaxTokens, adapt=None):
    if adapt is None:
        adapt = {}
    factor = clampNumber(adapt.get("maxNewFactor"), 0.3, 1, 1)
    delta = clampNumber(adapt.get("tempDelta"), -1, 0, 0)
    extra = []
    lines = adapt.get("extra")
    if not isinstance(lines, list):
        lines = []
    for line in lines:
        if isinstance(line, str) and len(extra) < 6:
            extra.append(line[:200])
    maxTokens = max(100, int(baseMaxTokens * factor + 0.5))
    return {"temperature": max(0.1, baseTemperature + delta), "maxTokens": maxTokens, "extra": extra}


#reasons given 3 times over all models say something about the student, they become memory preferences
def feedbackPreferences(rows, at=adaptAt):
    counts = {}
    for row in latestRatings(rows):
        if row["rating"] != -1:
            continue
        given = row.get("reasons")
        if not isinstance(given, list):
            continue
        for reason in given:
            counts[reason] = counts.get(reason, 0) + 1
    found = []
    for key in ("long", "hard"):
        if counts.get(key, 0) >= at:
            found.append({"key": key, "text": preferenceTexts[key]})
    return found


#the stored adjustments of every model in the tutor_adapt table
class AdaptStore:

    def __init__(self, db):
        self.db = db

    #the stored row of a model as a dict, since is 0 and rules empty when nothing is stored
    def stored(self, model):
        row = self.db.one("SELECT since, rules_json FROM tutor_adapt WHERE model=?", (model,))
        if row is None:
            return {"since": 0, "adapt": None}
        adapt = json.loads(row["rules_json"] or "{}")
        return {"since": row["since"], "adapt": adapt}

    #work out the adjustments of a model again from its ratings, returns the adapt dict and the new rules
    def refresh(self, model, rows):
        before = self.stored(model)
        adapt = adaptFor(rows, model, before["since"])
        oldReasons = []
        if before["adapt"]:
            for rule in before["adapt"].get("rules", []):
                oldReasons.append(rule["reason"])
        fresh = []
        for rule in adapt["rules"]:
            if rule["reason"] not in oldReasons:
                fresh.append(rule)
        sql = ("INSERT INTO tutor_adapt(model, since, rules_json, updated_at) VALUES (?,?,?,?) "
               "ON CONFLICT(model) DO UPDATE SET rules_json=excluded.rules_json, updated_at=excluded.updated_at")
        self.db.execute(sql, (model, before["since"], json.dumps(adapt), time.time()))
        return adapt, fresh

    #the settings of a model for one answer
    def settingsFor(self, model, baseTemperature, baseMaxTokens):
        return modelSettings(baseTemperature, baseMaxTokens, self.stored(model)["adapt"])

    #forget the adjustments of a model, only ratings after now count from here
    def reset(self, model):
        empty = {"counts": {}, "maxNewFactor": 1, "tempDelta": 0, "extra": [], "rules": []}
        sql = ("INSERT INTO tutor_adapt(model, since, rules_json, updated_at) VALUES (?,?,?,?) "
               "ON CONFLICT(model) DO UPDATE SET since=excluded.since, rules_json=excluded.rules_json, "
               "updated_at=excluded.updated_at")
        stamp = time.time()
        self.db.execute(sql, (model, stamp, json.dumps(empty), stamp))
        return empty

    #every model with active rules, for the Models view
    def allRules(self):
        found = []
        for row in self.db.all("SELECT model, rules_json FROM tutor_adapt ORDER BY model"):
            adapt = json.loads(row["rules_json"] or "{}")
            rules = adapt.get("rules") or []
            if not rules:
                continue
            listed = []
            for rule in rules:
                listed.append({"reason": rule["reason"], "label": reasonLabel(rule["reason"]), "n": rule["n"],
                               "action": rule["action"]})
            found.append({"model": row["model"], "rules": listed})
        return found
