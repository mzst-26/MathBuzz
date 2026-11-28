#assessment, write and check questions, grade answers (exact first, sampled rubric grades for text), update the learner
import asyncio
import json
import random
import sqlite3

from ..ai.errors import AIUnavailable
from ..ai.fence import fence
from ..ai.roles import blindAnswerSchema
from ..ai.roles import blindMessages
from ..ai.roles import checkQuestions
from ..ai.roles import gradeMessages
from ..ai.roles import gradeSchema
from ..ai.roles import questionMessages
from ..ai.roles import questionSetSchema
from ..core.ids import newId
from ..core.ids import now
from ..core.text import parseNumber
from ..learning.mastery import bloomOrder
from ..learning.mastery import difficultyForTarget
from ..learning.mastery import difficultyScale
from .curriculum import Curriculum
from .learner import Learner

levelScore = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
gradeSamples = 3
#questions being graded right now, one event loop so no lock is needed
inFlight = set()


#raised when a question or an attempt was already answered, the api answers 409
class AlreadyAnswered(Exception):
    pass


#the question as the browser may see it, the answer key never leaves the server before an attempt
def publicQuestion(row):
    data = json.loads(row["data_json"])
    options = []
    for option in data.get("options", []):
        options.append(option["text"])
    return {"id": row["id"], "concept_id": row["concept_id"], "type": row["qtype"], "prompt": row["prompt"],
            "options": options, "bloom": row["bloom"], "difficulty": data.get("difficulty"),
            "has_hint": bool(data.get("hint")), "purpose": data.get("purpose"), "sources": data.get("sources", [])}


#the feedback of a wrong multiple choice answer
def wrongChoiceFeedback(chosenOption, misconception):
    detail = ""
    if chosenOption:
        detail = chosenOption.get("feedback", "")
    if detail:
        #module checks give a reason why the option is tempting and why it is wrong
        return f"Not quite. {detail}"
    if misconception:
        return f"Not quite. This option usually comes from: {misconception}."
    return "Not quite. "


#grade a multiple choice answer, response is the index of the chosen option
def gradeChoice(data, response):
    options = data["options"]
    try:
        choice = int(response)
    except ValueError:
        choice = -1
    correct = choice == data["correct_index"]
    chosen = None
    if 0 <= choice < len(options):
        chosen = options[choice]
    misconception = ""
    if not correct and chosen:
        misconception = chosen.get("misconception", "")
    result = {"uncertain": False, "misconception": misconception}
    if correct:
        result["feedback"] = "Correct."
        if data.get("why_right"):
            result["feedback"] = "Correct. " + data["why_right"]
        result["level"] = "correct"
    else:
        result["feedback"] = wrongChoiceFeedback(chosen, misconception)
        result["level"] = "incorrect"
    result["correct_answer"] = options[data["correct_index"]]["text"]
    score = 1.0
    if not correct:
        score = 0.0
    return score, result


#grade a number answer, a close answer earns a quarter
def gradeNumber(data, response):
    want = parseNumber(data["answer"])
    got = parseNumber(response)
    tolerance = float(data.get("tolerance") or 0) or 1e-9
    known = got is not None and want is not None
    correct = known and abs(got - want) <= tolerance
    close = known and not correct and abs(got - want) <= 10 * tolerance
    result = {"uncertain": False, "misconception": "", "correct_answer": data["answer"]}
    if correct:
        result["level"] = "correct"
        result["feedback"] = "Correct."
        return 1.0, result
    if close:
        result["level"] = "partial"
        result["feedback"] = "Close — check your rounding or a final step."
        return 0.25, result
    result["level"] = "incorrect"
    if got is not None:
        result["feedback"] = "That's not the expected value."
    else:
        result["feedback"] = "I couldn't read a number in your answer."
    return 0.0, result


#the most common text in a list with how often it appears
def mostCommon(items):
    counts = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    best = None
    bestCount = 0
    for item in counts:
        if counts[item] > bestCount:
            best = item
            bestCount = counts[item]
    return best, bestCount


#writes questions, grades answers and updates the learner model
class Practice:

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.learner = Learner(ctx.db)
        self.curriculum = Curriculum(ctx)

    #the source passages of a concept as fenced text and references
    async def sources(self, concept):
        retriever = self.ctx.retriever
        hits = retriever.chunksForConcept(concept["id"], limit=3)
        if not hits:
            hits = await retriever.search(concept["space_id"], f"{concept['name']} {concept['summary']}", k=3)
        if not hits:
            return "", []
        parts = []
        refs = []
        for hit in hits:
            parts.append(f"({hit.citeLabel()})\n{hit.text[:1800]}")
            refs.append({"chunk_id": hit.chunkId, "label": hit.citeLabel(), "document_id": hit.documentId,
                         "page": hit.page})
        wrapped, tag = fence("\n\n".join(parts), "SOURCE")
        return wrapped, refs

    #the difficulty and the bloom level for the next questions of a concept
    def targets(self, concept, mastery, purpose):
        difficulty = difficultyForTarget(mastery["theta"])
        if purpose in ("review", "probe"):
            difficulty = "medium"
        bloom = concept["bloom"]
        if bloom not in bloomOrder:
            bloom = "understand"
        #mastery needs at least one success at apply level
        if mastery["attempts"] >= 2 and bloomOrder.index(bloom) < 2:
            bloom = "apply"
        return difficulty, bloom

    #write, check and store new questions for a concept, the answer keys stay on the server
    async def generate(self, spaceId, conceptId, purpose="practice", n=3, probeFor=None):
        concept = self.db.one("SELECT * FROM concepts WHERE id=? AND space_id=?", (conceptId, spaceId))
        if not concept:
            #rule 0: the api turns this contract error into a 404
            raise KeyError("concept not found")
        mastery = self.learner.ensure(conceptId, spaceId)
        space = self.db.one("SELECT profile_json FROM spaces WHERE id=?", (spaceId,))
        level = json.loads(space["profile_json"] or "{}").get("level", "unknown")
        difficulty, bloom = self.targets(concept, mastery, purpose)
        sources, refs = await self.sources(concept)
        avoid = []
        sql = "SELECT prompt FROM questions WHERE concept_id=? ORDER BY created_at DESC LIMIT 8"
        for row in self.db.all(sql, (conceptId,)):
            avoid.append(row["prompt"])
        messages = questionMessages(dict(concept), sources, level, difficulty,
                                    self.learner.misconceptionsFor(conceptId), bloom, n, avoid)
        written = await self.ctx.router.askJson("questions", questionSetSchema, messages, check=checkQuestions,
                                                maxTokens=4096, temperature=0.5)
        questions = await self.verify(written["questions"])
        if probeFor:
            self.db.logEvent(spaceId, "probe", {"prereq": conceptId, "for": probeFor})
        found = []
        rng = random.Random()
        for question in questions[:n]:
            data = dict(question)
            if question["type"] == "mcq":
                options = list(data["options"])
                rng.shuffle(options)
                data["options"] = options
                for i in range(len(options)):
                    if options[i]["correct"]:
                        data["correct_index"] = i
                        break
            data["purpose"] = purpose
            data["probe_for"] = probeFor
            data["sources"] = refs
            questionId = newId()
            sql = ("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, bloom, difficulty, "
                   "created_at) VALUES (?,?,?,?,?,?,?,?,?)")
            self.db.execute(sql, (questionId, spaceId, conceptId, question["type"], question["prompt"],
                                  json.dumps(data), question["bloom"], difficultyScale[question["difficulty"]], now()))
            found.append(publicQuestion(self.db.one("SELECT * FROM questions WHERE id=?", (questionId,))))
        return found

    #a second model call solves a multiple choice question blind, true when its answer is the key
    async def passesBlindCheck(self, question):
        if question["type"] != "mcq":
            return True
        try:
            answer = await self.ctx.router.askJson("check", blindAnswerSchema, blindMessages(question),
                                                   maxTokens=300, temperature=0.0)
        except AIUnavailable:
            #when the check cannot run it does not block practice
            return True
        choice = answer["choice"]
        return 0 <= choice < len(question["options"]) and question["options"][choice]["correct"]

    #drop questions whose key the blind solver disagrees with, at least one must stay
    async def verify(self, questions):
        checks = []
        for question in questions:
            checks.append(self.passesBlindCheck(question))
        results = await asyncio.gather(*checks)
        kept = []
        for i in range(len(questions)):
            if results[i]:
                kept.append(questions[i])
        if len(kept) < len(questions):
            self.db.logEvent(None, "question_rejected", {"count": len(questions) - len(kept)})
        if not kept:
            raise AIUnavailable("The questions I wrote didn't pass my own answer check. Try again for a new set.")
        return kept

    #the hint of a question
    def hint(self, questionId):
        row = self.db.one("SELECT data_json FROM questions WHERE id=?", (questionId,))
        if not row:
            #rule 0: the api turns this contract error into a 404
            raise KeyError("question not found")
        return json.loads(row["data_json"]).get("hint") or "Re-read the question and identify what it asks for first."

    #grade an answer, one answer per question and a second one at the same time is refused
    async def answer(self, questionId, response, confidence=None, hintsUsed=0, elapsedMs=None):
        row = self.db.one("SELECT * FROM questions WHERE id=?", (questionId,))
        if not row:
            #rule 0: the api turns this contract error into a 404
            raise KeyError("question not found")
        answered = self.db.one("SELECT 1 FROM attempts WHERE question_id=?", (questionId,))
        if questionId in inFlight or answered:
            raise AlreadyAnswered()
        inFlight.add(questionId)
        try:
            return await self.gradeAnswer(row, response, confidence, hintsUsed, elapsedMs)
        finally:
            inFlight.discard(questionId)

    #the grade of an answer by question type
    async def gradeByType(self, row, data, response):
        if row["qtype"] == "mcq":
            score, result = gradeChoice(data, response)
            return score, result, len(data["options"])
        if row["qtype"] == "numeric":
            score, result = gradeNumber(data, response)
            return score, result, 0
        grade = await self.gradeText(row["prompt"], data["answer"], data.get("rubric", []), response)
        result = {"level": grade["level"], "feedback": grade["feedback"], "misconception": grade["misconception"],
                  "uncertain": grade["uncertain"], "points": grade["points"], "correct_answer": data["answer"]}
        return grade["score"], result, 0

    #store the attempt and update the learner, an uncertain grade waits for the student to judge it
    async def gradeAnswer(self, row, response, confidence, hintsUsed, elapsedMs):
        data = json.loads(row["data_json"])
        score, result, nOptions = await self.gradeByType(row, data, response)
        result["explanation"] = data.get("explanation", "")
        result["score"] = score
        attemptId = newId()
        sql = ("INSERT INTO attempts(id, space_id, question_id, concept_id, response, score, confidence, "
               "hints_used, feedback_json, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)")
        try:
            self.db.execute(sql, (attemptId, row["space_id"], row["id"], row["concept_id"], response[:4000], score,
                                  confidence, hintsUsed, json.dumps(result), now()))
        except sqlite3.IntegrityError as error:
            raise AlreadyAnswered() from error
        result["attempt_id"] = attemptId
        if result["uncertain"]:
            #the student judges the answer before the model is updated
            result["learning"] = None
            return result
        credit = score
        if hintsUsed:
            credit = score * 0.8
        result["learning"] = self.applyScore(row, data, credit, nOptions, confidence, elapsedMs,
                                             result["misconception"])
        return result

    #resolve an uncertain grade with the judgement of the student after seeing the reference answer
    def selfGrade(self, attemptId, level):
        attempt = self.db.one("SELECT * FROM attempts WHERE id=?", (attemptId,))
        if not attempt:
            #rule 0: the api turns this contract error into a 404
            raise KeyError("attempt not found")
        row = self.db.one("SELECT * FROM questions WHERE id=?", (attempt["question_id"],))
        data = json.loads(row["data_json"])
        score = levelScore.get(level, 0.0)
        feedback = json.loads(attempt["feedback_json"])
        #only an uncertain machine grade can be resolved, and only once
        if not feedback.get("uncertain") or feedback.get("self_graded"):
            raise AlreadyAnswered()
        feedback["self_graded"] = level
        feedback["score"] = score
        sql = "UPDATE attempts SET score=?, feedback_json=? WHERE id=? AND feedback_json NOT LIKE '%\"self_graded\"%'"
        cursor = self.db.execute(sql, (score, json.dumps(feedback), attemptId))
        if cursor.rowcount != 1:
            raise AlreadyAnswered()
        feedback["learning"] = self.applyScore(row, data, score, 0, attempt["confidence"], None,
                                               feedback.get("misconception", ""))
        return feedback

    #update the learner with a score, a probe that went well weakens the edge it tested
    def applyScore(self, row, data, score, nOptions, confidence, elapsedMs, misconception):
        learning = self.learner.recordAnswer(row["space_id"], row["concept_id"], row["id"], score, row["bloom"],
                                             row["difficulty"], nOptions, confidence, elapsedMs, misconception)
        if data.get("purpose") == "probe" and data.get("probe_for") and score >= 0.75:
            self.curriculum.weakenEdge(row["concept_id"], data["probe_for"])
            learning["map_revised"] = True
        learning["next"] = self.curriculum.nextStep(row["space_id"])
        event = {"concept": row["concept_id"], "score": score, "confidence": confidence, "type": row["qtype"]}
        self.db.logEvent(row["space_id"], "answer", event)
        return learning

    #one sampled grade of a free text answer, None when the model is not available
    async def sampleGrade(self, messages, temperature):
        try:
            return await self.ctx.router.askJson("grade", gradeSchema, messages, temperature=temperature,
                                                 maxTokens=800)
        except AIUnavailable:
            return None

    #grade a free text answer against a rubric, three samples vote and low agreement asks the student to judge
    async def gradeText(self, question, reference, rubric, response, samples=gradeSamples):
        if not response.strip():
            return {"score": 0.0, "level": "incorrect", "feedback": "No answer given.", "misconception": "",
                    "uncertain": False, "points": []}
        messages = gradeMessages(question, reference, rubric, response)
        runs = []
        for i in range(samples):
            temperature = 0.6
            if i == 0:
                temperature = 0.0
            runs.append(self.sampleGrade(messages, temperature))
        grades = []
        for found in await asyncio.gather(*runs):
            if found:
                grades.append(found)
        if not grades:
            return {"score": 0.0, "level": "incorrect", "uncertain": True, "misconception": "", "points": [],
                    "feedback": "I couldn't grade this automatically. Compare with the reference answer below.",
                    "available": False}
        level, count = self.vote(grades)
        best = grades[0]
        for grade in grades:
            if grade["level"] == level:
                best = grade
                break
        wrong = []
        for grade in grades:
            text = grade["misconception"].strip()
            if text and grade["level"] != "correct":
                wrong.append(text)
        misconception = ""
        if wrong:
            top, topCount = mostCommon(wrong)
            if topCount >= 2:
                misconception = top
        return {"score": levelScore[level], "level": level, "feedback": best["feedback"],
                "uncertain": count / len(grades) < 0.6, "misconception": misconception,
                "points": best["points"], "available": True}

    #the most common level of the grades and how many graders chose it
    def vote(self, grades):
        levels = []
        for grade in grades:
            levels.append(grade["level"])
        return mostCommon(levels)

    #self explanation after answering, feedback only, but it can reveal a misconception
    async def explainBack(self, questionId, explanation):
        row = self.db.one("SELECT * FROM questions WHERE id=?", (questionId,))
        if not row:
            #rule 0: the api turns this contract error into a 404
            raise KeyError("question not found")
        data = json.loads(row["data_json"])
        reference = data.get("explanation") or data["answer"]
        rubric = data.get("rubric") or ["explains the key reason correctly"]
        grade = await self.gradeText(f"Explain why: {row['prompt']}", reference, rubric, explanation)
        if grade["misconception"] and not grade["uncertain"]:
            self.learner.addMisconception(row["space_id"], row["concept_id"], grade["misconception"],
                                          "self-explanation")
        return {"level": grade["level"], "feedback": grade["feedback"], "uncertain": grade["uncertain"]}
