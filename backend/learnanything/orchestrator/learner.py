#persistence and policy around the learner model, mastery, reviews, misconceptions and teaching strategies
import json
import time

from ..core.ids import newId
from ..core.ids import now
from ..learning import bandit
from ..learning import mastery
from ..learning import scheduling

#the answer counts as good from this score on
goodScore = 0.75
#a fast answer is under this many milliseconds
fastMs = 20000


#a concept with what is known about the student on it
class ConceptState:

    def __init__(self, row, prereqs):
        theta = row["theta"] or 0.0
        attempts = row["attempts"] or 0
        card = row["card_json"]
        #a concept has a card exactly when it is mastered
        isMastered = card is not None
        self.id = row["id"]
        self.key = row["key"]
        self.name = row["name"]
        self.summary = row["summary"]
        self.importance = row["importance"]
        self.position = row["position"]
        self.bloom = row["bloom"]
        self.origin = row["origin"]
        self.theta = theta
        self.attempts = attempts
        self.correct = row["correct"] or 0
        self.exposures = row["exposures"] or 0
        self.pMastery = mastery.progress(theta, attempts, isMastered)
        self.state = mastery.stateOf(theta, attempts, isMastered, row["exposures"] or 0)
        self.dueAt = row["due_at"]
        self.retrievability = None
        if card:
            self.retrievability = scheduling.retrievability(card)
        self.prereqs = prereqs

    #the fields the api and the interface use
    def public(self):
        retrievability = self.retrievability
        if retrievability is not None:
            retrievability = round(retrievability, 3)
        return {
            "id": self.id, "key": self.key, "name": self.name, "summary": self.summary,
            "importance": self.importance, "position": self.position, "bloom": self.bloom, "origin": self.origin,
            "attempts": self.attempts, "correct": self.correct, "exposures": self.exposures,
            "mastery": round(self.pMastery, 3), "state": self.state, "due_at": self.dueAt,
            "retrievability": retrievability, "prereqs": self.prereqs,
        }


#the due time of a state, used to sort
def dueTime(state):
    return state.dueAt or 0


#the mastered concepts whose review is due, the earliest first
def dueReviews(states, at=None):
    at = at or time.time()
    due = []
    for state in states:
        if state.state == "mastered" and state.dueAt and state.dueAt <= at:
            due.append(state)
    due.sort(key=dueTime)
    return due


#the names of the concepts in a state, at most a limit
def namesIn(states, wanted, limit):
    names = []
    for state in states:
        if state.state == wanted:
            names.append(state.name)
    return ", ".join(names[:limit])


#reads and writes what the student knows
class Learner:

    def __init__(self, db):
        self.db = db

    #the newest answers of a concept as (score, bloom)
    def recent(self, conceptId, n=4):
        sql = ("SELECT a.score, q.bloom FROM attempts a JOIN questions q ON q.id = a.question_id "
               "WHERE a.concept_id = ? ORDER BY a.created_at DESC LIMIT ?")
        found = []
        for row in self.db.all(sql, (conceptId, n)):
            found.append((row["score"], row["bloom"]))
        return found

    #every active concept of a space with its state
    def states(self, spaceId):
        sql = ("SELECT c.*, m.theta, m.attempts, m.correct, m.exposures, m.card_json, m.due_at FROM concepts c "
               "LEFT JOIN mastery m ON m.concept_id = c.id WHERE c.space_id = ? AND c.status = 'active' "
               "ORDER BY c.position, c.created_at")
        rows = self.db.all(sql, (spaceId,))
        sql = "SELECT src, dst FROM concept_edges WHERE space_id = ? AND kind = 'prereq'"
        prereqs = {}
        for edge in self.db.all(sql, (spaceId,)):
            prereqs.setdefault(edge["dst"], []).append(edge["src"])
        found = []
        for row in rows:
            found.append(ConceptState(row, prereqs.get(row["id"], [])))
        return found

    #a short text on what the student knows, put into the prompts of the tutor
    def summaryForPrompt(self, spaceId, focusId=None):
        states = self.states(spaceId)
        if not states:
            return "No concept map yet."
        sql = ("SELECT m.description, c.name FROM misconceptions m LEFT JOIN concepts c ON c.id = m.concept_id "
               "WHERE m.space_id = ? AND m.status = 'active' ORDER BY m.count DESC LIMIT 5")
        misconceptions = self.db.all(sql, (spaceId,))
        lines = [
            f"Mastered: {namesIn(states, 'mastered', 12) or 'none yet'}",
            f"In progress: {namesIn(states, 'learning', 8) or 'none'}",
            f"Struggling with: {namesIn(states, 'struggling', 6) or 'nothing'}",
            f"Not started: {namesIn(states, 'new', 8) or 'none'}",
        ]
        if misconceptions:
            items = []
            for item in misconceptions:
                items.append(f"{item['description']} ({item['name'] or 'general'})")
            lines.append("Active misconceptions: " + "; ".join(items))
        if focusId:
            for state in states:
                if state.id == focusId:
                    lines.append(f"Current focus: {state.name} — state {state.state}, progress to mastery "
                                 f"{state.pMastery:.0%}, {state.attempts} answers so far")
        return "\n".join(lines)

    #the mastery row of a concept, made on first use with a start value from its prerequisites
    def ensure(self, conceptId, spaceId):
        row = self.db.one("SELECT * FROM mastery WHERE concept_id = ?", (conceptId,))
        if row:
            return row
        sql = ("SELECT m.theta FROM concept_edges e JOIN mastery m ON m.concept_id = e.src "
               "WHERE e.dst = ? AND e.kind = 'prereq' AND m.attempts > 0")
        thetas = []
        for item in self.db.all(sql, (conceptId,)):
            thetas.append(item["theta"])
        theta = mastery.coldStartTheta(thetas)
        self.db.execute("INSERT OR IGNORE INTO mastery(concept_id, space_id, theta) VALUES (?,?,?)",
                        (conceptId, spaceId, theta))
        return self.db.one("SELECT * FROM mastery WHERE concept_id = ?", (conceptId,))

    #the student saw the concept taught
    def expose(self, conceptId, spaceId):
        self.ensure(conceptId, spaceId)
        sql = "UPDATE mastery SET exposures = exposures + 1, last_seen = ? WHERE concept_id = ?"
        self.db.execute(sql, (now(), conceptId))

    #a mastered concept is reviewed, a lapse relearns it first and demotes it only when the memory had faded
    def reviewCard(self, row, score, confident, fast, recent):
        card = row["card_json"]
        retrievabilityBefore = scheduling.retrievability(card)
        card, due = scheduling.review(card, score, confident, fast)
        secondMiss = len(recent) >= 2 and recent[1][0] < 0.5
        faded = retrievabilityBefore is not None and retrievabilityBefore < scheduling.demoteRetrievability
        if score < 0.5 and (faded or secondMiss):
            return None, None, "demoted"
        return card, due, None

    #apply one graded answer, returns what changed for the interface and the curriculum
    def recordAnswer(self, spaceId, conceptId, questionId, score, bloom, difficulty, nOptions, confidence,
                     elapsedMs, misconception=""):
        row = self.ensure(conceptId, spaceId)
        wasMastered = row["card_json"] is not None
        before = mastery.progress(row["theta"], row["attempts"], wasMastered)
        up = mastery.update(row["theta"], row["attempts"], difficulty, score, nOptions)
        attempts = row["attempts"] + 1
        correct = row["correct"]
        streak = 0
        if score >= goodScore:
            correct += 1
            streak = row["streak"] + 1
        #the answer is stored before this call, so it is the newest entry of the recent list
        recent = self.recent(conceptId, 3)
        card = row["card_json"]
        due = row["due_at"]
        event = None
        confident = (confidence or 0) >= 3
        fast = elapsedMs is not None and elapsedMs < fastMs
        if wasMastered:
            card, due, event = self.reviewCard(row, score, confident, fast, recent)
        elif mastery.isMastered(up.theta, attempts, recent):
            card = scheduling.newCardJson()
            due = scheduling.dueAt(card)
            event = "mastered"
        sql = ("UPDATE mastery SET theta=?, attempts=?, correct=?, streak=?, card_json=?, due_at=?, last_seen=? "
               "WHERE concept_id=?")
        with self.db.tx() as conn:
            conn.execute(sql, (up.theta, attempts, correct, streak, card, due, now(), conceptId))
            conn.execute("UPDATE questions SET difficulty=? WHERE id=?", (up.itemDifficulty, questionId))
        #a new wrong belief is noted, two good answers in a row resolve the open ones
        if misconception and score < goodScore:
            self.addMisconception(spaceId, conceptId, misconception, evidence="answer")
        if streak >= 2:
            sql = "UPDATE misconceptions SET status='resolved', resolved_at=? WHERE concept_id=? AND status='active'"
            self.db.execute(sql, (now(), conceptId))
        self.rewardAfterLesson(spaceId, conceptId, score)
        after = mastery.progress(up.theta, attempts, card is not None)
        return {"mastery_before": round(before, 3), "mastery_after": round(after, 3), "event": event,
                "expected": round(up.expected, 3), "hypercorrection": confident and score < 0.5,
                "attempts": attempts}

    #note a wrong belief of the student, the same text again only counts up
    def addMisconception(self, spaceId, conceptId, description, evidence=""):
        description = description.strip()[:300]
        if not description:
            return
        sql = ("SELECT id FROM misconceptions WHERE space_id=? AND COALESCE(concept_id,'')=? "
               "AND lower(description)=lower(?)")
        existing = self.db.one(sql, (spaceId, conceptId or "", description))
        if existing:
            sql = "UPDATE misconceptions SET count=count+1, status='active', resolved_at=NULL WHERE id=?"
            self.db.execute(sql, (existing["id"],))
        else:
            sql = ("INSERT INTO misconceptions(id, space_id, concept_id, description, evidence, status, created_at) "
                   "VALUES (?,?,?,?,?, 'active', ?)")
            self.db.execute(sql, (newId(), spaceId, conceptId, description, evidence[:300], now()))

    #predicted wrong beliefs from the plan of a concept
    def seedMisconceptions(self, spaceId, conceptId, items):
        for text in items[:4]:
            sql = "SELECT 1 FROM misconceptions WHERE concept_id=? AND lower(description)=lower(?)"
            if self.db.one(sql, (conceptId, text)):
                continue
            sql = ("INSERT INTO misconceptions(id, space_id, concept_id, description, evidence, status, count, "
                   "created_at) VALUES (?,?,?,?, 'predicted', 'seed', 0, ?)")
            self.db.execute(sql, (newId(), spaceId, conceptId, text[:300], now()))

    #the open wrong beliefs of a concept, real ones first
    def misconceptionsFor(self, conceptId):
        sql = ("SELECT description FROM misconceptions WHERE concept_id=? AND status IN ('active','seed') "
               "ORDER BY (status='active') DESC, count DESC LIMIT 5")
        found = []
        for row in self.db.all(sql, (conceptId,)):
            found.append(row["description"])
        return found

    #alpha and beta of every teaching strategy of a space
    def strategyStats(self, spaceId):
        stats = {}
        rows = self.db.all("SELECT strategy, alpha, beta FROM strategy_stats WHERE space_id=?", (spaceId,))
        for row in rows:
            stats[row["strategy"]] = (row["alpha"], row["beta"])
        return stats

    #the strategy for the next lesson
    def chooseStrategy(self, spaceId):
        return bandit.choose(self.strategyStats(spaceId))

    #give a strategy a reward between 0 and 1
    def reward(self, spaceId, strategy, value):
        if strategy not in bandit.strategies:
            return
        alpha, beta = bandit.reward(self.strategyStats(spaceId), strategy, value)
        sql = ("INSERT INTO strategy_stats(space_id, strategy, alpha, beta) VALUES (?,?,?,?) "
               "ON CONFLICT(space_id, strategy) DO UPDATE SET alpha=excluded.alpha, beta=excluded.beta")
        self.db.execute(sql, (spaceId, strategy, alpha, beta))

    #the first graded answer after a lesson rewards the strategy of that lesson, once per lesson
    def rewardAfterLesson(self, spaceId, conceptId, score):
        sql = "SELECT id, strategy, meta_json FROM lessons WHERE concept_id=? ORDER BY created_at DESC LIMIT 1"
        lesson = self.db.one(sql, (conceptId,))
        if not lesson:
            return
        meta = json.loads(lesson["meta_json"] or "{}")
        if meta.get("rewarded"):
            return
        meta["rewarded"] = True
        meta["reward"] = score
        self.db.execute("UPDATE lessons SET meta_json=? WHERE id=?", (json.dumps(meta), lesson["id"]))
        self.reward(spaceId, lesson["strategy"], score)
