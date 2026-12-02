#which tutor model helps more, helpful rate with a prior, Bradley Terry ratings from Compare votes and the speed
import math
import re

#a prior of 2 helpful and 2 not helpful ratings before any real one
priorUp = 2
priorDown = 2
#the votes a Compare row may hold, both and neither are ties
votes = ("A", "B", "both", "neither")
#Ollama model tags such as qwen3.5:9b or library/model:tag
modelPattern = re.compile(r"^[A-Za-z0-9._:/@+-]{1,120}$")
#arena games before the Compare rating counts in the score
gamesForScore = 5


#true when a value is a finite number and not a bool
def isNumber(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


#round half up like javascript does, python rounds halves to even
def jsRound(value):
    return int(math.floor(value + 0.5))


#the middle value of the numbers in a list, the mean of the two middle ones for an even count, None when empty
def median(values):
    found = []
    for value in values:
        if isNumber(value):
            found.append(value)
    if not found:
        return None
    found.sort()
    half = len(found) // 2
    if len(found) % 2 == 1:
        return found[half]
    return (found[half - 1] + found[half]) / 2


#ratings are saved again when reasons are added, so the last row of each id wins
def latestRatings(rows):
    byId = {}
    for row in rows or []:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        if row.get("rating") not in (1, -1) or isinstance(row.get("rating"), bool):
            continue
        if not isinstance(row.get("model"), str):
            continue
        byId[row["id"]] = row
    return list(byId.values())


#the helpful rate with the prior, (up + 2) / (n + 4)
def helpfulRate(up, n):
    return (up + priorUp) / (n + priorUp + priorDown)


#the score of side a in one game, 1 for an A vote, 0 for B and a half for a tie
def sideScore(vote):
    if vote == "A":
        return 1.0
    if vote == "B":
        return 0.0
    return 0.5


#Bradley Terry strengths by the MM algorithm of Hunter 2004
#a prior of one win and one loss against a reference player of strength 1 keeps every strength finite
def bradleyTerry(ids, games, iterations=300):
    strength = {}
    wins = {}
    played = {}
    for i in ids:
        strength[i] = 1.0
        wins[i] = 1.0
        played[i] = {}
        for j in ids:
            played[i][j] = 0
    for game in games:
        a = game["a"]
        b = game["b"]
        if a not in strength or b not in strength or a == b:
            continue
        score = sideScore(game["vote"])
        wins[a] += score
        wins[b] += 1 - score
        played[a][b] += 1
        played[b][a] += 1

    for step in range(iterations):
        following = {}
        for i in ids:
            #the two prior games against the reference player
            divisor = 2 / (strength[i] + 1)
            for j in ids:
                if played[i][j]:
                    divisor += played[i][j] / (strength[i] + strength[j])
            following[i] = wins[i] / divisor
        for i in ids:
            strength[i] = following[i]
    return strength


#the Compare games of the arena rows, rows without a valid vote are skipped
def arenaGames(rows):
    games = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        a = row.get("a_model")
        b = row.get("b_model")
        if not isinstance(a, str) or not isinstance(b, str) or a == b:
            continue
        if row.get("vote") not in votes:
            continue
        games.append({"a": a, "b": b, "vote": row["vote"], "ta": row.get("a_tok_per_s"),
                      "tb": row.get("b_tok_per_s")})
    return games


#the stats of one model from its ratings and its games
def modelStats(modelId, rated, games, strength):
    mine = []
    up = 0
    reasons = {}
    speeds = []
    for row in rated:
        if row["model"] != modelId:
            continue
        mine.append(row)
        speeds.append(row.get("tok_per_s"))
        if row["rating"] == 1:
            up += 1
            continue
        found = row.get("reasons")
        if not isinstance(found, list):
            found = []
        for reason in found:
            reasons[reason] = reasons.get(reason, 0) + 1
    count = 0
    winCount = 0
    ties = 0
    for game in games:
        if game["a"] != modelId and game["b"] != modelId:
            continue
        count += 1
        if game["a"] == modelId:
            speeds.append(game["ta"])
        else:
            speeds.append(game["tb"])
        if game["vote"] in ("both", "neither"):
            ties += 1
        elif (game["vote"] == "A") == (game["a"] == modelId):
            winCount += 1
    rate = helpfulRate(up, len(mine))
    vsAverage = strength / (strength + 1)
    winRate = None
    if count:
        winRate = (winCount + ties / 2) / count
    score = rate
    if count >= gamesForScore:
        score = (rate + vsAverage) / 2
    return {"id": modelId, "up": up, "down": len(mine) - up, "n": len(mine), "rate": rate, "games": count,
            "wins": winCount, "ties": ties, "winRate": winRate, "strength": strength,
            "elo": jsRound(1000 + 400 * math.log10(strength)), "speed": median(speeds), "reasons": reasons,
            "ratings": len(mine) + count, "score": score}


#sorts models best first, the score, then the number of ratings, then the given order
class BoardOrder:

    def __init__(self, stats, ids):
        self.stats = stats
        self.ids = ids

    def key(self, modelId):
        item = self.stats[modelId]
        return (-item["score"], -item["ratings"], self.ids.index(modelId))


#the scoreboard of every model, models seen in the rows are added after the given ids
def scoreboard(feedback, arena, ids=None):
    ids = list(ids or [])
    rated = latestRatings(feedback)
    for row in rated:
        if row["model"] not in ids and modelPattern.match(row["model"]):
            ids.append(row["model"])
    games = arenaGames(arena)
    for game in games:
        for modelId in (game["a"], game["b"]):
            if modelId not in ids and modelPattern.match(modelId):
                ids.append(modelId)
    strengths = bradleyTerry(ids, games)
    stats = {}
    for modelId in ids:
        stats[modelId] = modelStats(modelId, rated, games, strengths[modelId])
    order = list(ids)
    sorter = BoardOrder(stats, ids)
    order.sort(key=sorter.key)
    return {"models": stats, "order": order}
