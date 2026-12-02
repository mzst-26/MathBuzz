#coding exercises, python tests run only in the os sandbox, other languages and no sandbox are checked by reading
import json
import re

from ..ai.errors import AIUnavailable
from ..ai.roles import gradeMessages
from ..ai.roles import gradeSchema
from ..core.ids import newId
from ..core.ids import now
from ..modules.common import ModuleError
from ..modules.common import NotFound
from .learner import Learner
from .practice import Practice
from ..modules.grounding import recordEvent

#real attempts before the reference solution unlocks
solutionAfter = 2


#the solution is locked
class Forbidden(ModuleError):
    status = 403


#run hidden tests in the os sandbox, None when code cannot be run here
async def runPython(code, tests, sandbox):
    if sandbox is None or not await sandbox.ready():
        return None
    return await sandbox.runTests(code, tests)


#code without any white space, to compare with the starter
def squeeze(code):
    return re.sub(r"\s+", "", code or "")


#the summary of a run for the feedback model
def runSummary(tests, error):
    if error:
        return error
    parts = []
    for t in tests:
        if t["ok"]:
            parts.append(f"{t['name']}: pass")
        else:
            parts.append(f"{t['name']}: FAIL {t['output'][:120]}")
    return "; ".join(parts)


#the exercises of module pages, check, hint and solution
class Exercises:

    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db

    #one exercise row
    def get(self, exerciseId):
        ex = self.db.one("SELECT * FROM exercises WHERE id=?", (exerciseId,))
        if not ex:
            raise NotFound("Exercise not found")
        return ex

    #every attempt so far
    def attempts(self, exerciseId):
        return self.db.one("SELECT COUNT(*) AS n FROM exercise_attempts WHERE exercise_id=?", (exerciseId,))["n"]

    #attempts that count for the solution, not empty and not just the starter
    def realAttempts(self, ex):
        starter = squeeze(ex["starter"])
        count = 0
        for row in self.db.all("SELECT code FROM exercise_attempts WHERE exercise_id=?", (ex["id"],)):
            code = squeeze(row["code"])
            if code and code != starter:
                count += 1
        return count

    #the hint of an exercise
    def hint(self, exerciseId):
        hint = self.get(exerciseId)["hint"]
        return hint or "Re-read the task, then write the smallest piece that works and build on it."

    #the reference solution, after enough real attempts
    def solution(self, exerciseId):
        ex = self.get(exerciseId)
        if self.realAttempts(ex) < solutionAfter:
            raise Forbidden(f"The reference solution unlocks after {solutionAfter} real attempts. Have another go "
                            "first.")
        return {"solution": ex["solution"], "explanation": ex["explanation"]}

    #run or review the code of the student, store the attempt and update mastery
    async def check(self, exerciseId, code):
        ex = self.get(exerciseId)
        code = code[:20000]
        tests = list(zip(json.loads(ex["test_names_json"] or "[]"), json.loads(ex["tests"] or "[]")))
        rubric = json.loads(ex["rubric_json"] or "[]")
        trivial = not squeeze(code) or squeeze(code) == squeeze(ex["starter"])
        result = {"tests": [], "ran": False, "error": None, "misconception": "", "review_only": False}
        run = None
        if ex["lang"] == "python" and tests:
            run = await runPython(code, tests, self.ctx.sandbox)
        if run is not None:
            score = await self.ranResult(ex, code, run, tests, rubric, trivial, result)
            counted = not trivial
        else:
            score, counted = await self.reviewResult(ex, code, tests, rubric, trivial, result)
        passed = result["level"] == "correct"
        if run is not None:
            passed = result.pop("passed")
        sql = "SELECT 1 FROM exercise_attempts WHERE exercise_id=? AND passed=1"
        priorPass = self.db.one(sql, (exerciseId,))
        realBefore = self.realAttempts(ex)
        countBefore = self.attempts(exerciseId)
        self.db.execute("INSERT INTO exercise_attempts(id, space_id, exercise_id, code, passed, ran, score, "
                        "result_json, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (newId(), ex["space_id"], exerciseId, code, int(passed), int(result["ran"]), score,
                         json.dumps(result), now()))
        #mastery like a check, the first real attempt and the first pass after failing
        if counted and ex["concept_id"] and not priorPass and (realBefore == 0 or passed):
            self.record(ex, score, result["misconception"])
        real = realBefore
        if not trivial:
            real += 1
        #the attempt counts for the learner profile
        recordEvent(self.db, ex["space_id"], "exercise", {"id": exerciseId, "conceptId": ex["concept_id"] or "",
                                                          "passed": bool(passed)})
        return {"attempt": countBefore + 1, "passed": passed, "ran": result["ran"], "tests": result["tests"],
                "level": result["level"], "feedback": result["feedback"], "misconception": result["misconception"],
                "solution_available": real >= solutionAfter, "error": result["error"],
                "review_only": result["review_only"]}

    #the result of a sandbox run, returns the score
    async def ranResult(self, ex, code, run, tests, rubric, trivial, result):
        result["ran"] = True
        result["tests"] = run.get("tests") or []
        result["error"] = run.get("error")
        ok = 0
        for t in result["tests"]:
            if t["ok"]:
                ok += 1
        passed = not result["error"] and ok == len(tests)
        result["passed"] = passed
        if passed:
            result["level"] = "correct"
        elif ok:
            result["level"] = "partial"
        else:
            result["level"] = "incorrect"
        score = 0.0
        if not result["error"]:
            score = ok / len(tests)
        if passed:
            feedback = f"All {len(tests)} checks pass."
        else:
            feedback = f"{ok} of {len(tests)} checks pass."
            if not result["error"]:
                feedback += " Read the first failing check's message."
        grade = None
        if not trivial:
            grade = await self.feedback(ex, code, result["tests"], result["error"], rubric)
        if grade is not None:
            feedback = f"{feedback} {grade['feedback']}".strip()
            if not passed and grade["misconception"].strip():
                result["misconception"] = grade["misconception"].strip()[:300]
        result["feedback"] = feedback
        return score

    #code that cannot run here is checked by reading, returns the score and whether it counts
    async def reviewResult(self, ex, code, tests, rubric, trivial, result):
        result["review_only"] = True
        why = ""
        if ex["lang"] == "python" and tests:
            detail = "no sandbox"
            if self.ctx.sandbox:
                detail = self.ctx.sandbox.status()["detail"]
            why = f" (Python can't be run safely on this computer: {detail})"
        if trivial:
            grade = {"available": True, "level": "incorrect", "misconception": "",
                     "feedback": "This is still the starter code. Fill in the TODO parts, then check again."}
        else:
            grade = await Practice(self.ctx).gradeText(f"Write code for this task: {ex['prompt']}", ex["solution"],
                                                       rubric or ["solves the task"], code)
        if not grade.get("available", True):
            result["level"] = "incorrect"
            result["feedback"] = ("This code can't be run here and the AI reviewer isn't available right now, so it "
                                  "couldn't be checked. Try again when the model is running.")
            result["error"] = "Reviewer unavailable"
            return 0.0, False
        result["level"] = grade["level"]
        result["misconception"] = grade["misconception"]
        result["feedback"] = f"Checked by reading, not by running{why}. " + grade["feedback"]
        return {"correct": 1.0, "partial": 0.5}.get(grade["level"], 0.0), not trivial

    #one fast model feedback line on a run, None when the runtime is down
    async def feedback(self, ex, code, tests, error, rubric):
        summary = runSummary(tests, error)
        messages = gradeMessages(f"{ex['prompt']}\n(Results of running the student's code: {summary})",
                                 ex["solution"], rubric or ["solves the task"], code)
        try:
            return await self.ctx.router.askJson("grade", gradeSchema, messages, temperature=0.0, maxTokens=600)
        except AIUnavailable:
            return None

    #the graded attempt as a question and attempt, so the learner model sees it like a check
    def record(self, ex, score, misconception):
        questionId = newId()
        data = {"purpose": "exercise", "exercise_id": ex["id"], "unit_id": ex["unit_id"]}
        self.db.execute("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, bloom, difficulty, "
                        "created_at) VALUES (?,?,?, 'code', ?, ?, 'apply', 0, ?)",
                        (questionId, ex["space_id"], ex["concept_id"], ex["title"], json.dumps(data), now()))
        self.db.execute("INSERT INTO attempts(id, space_id, question_id, concept_id, response, score, hints_used, "
                        "feedback_json, created_at) VALUES (?,?,?,?, '[code]', ?, 0, '{}', ?)",
                        (newId(), ex["space_id"], questionId, ex["concept_id"], score, now()))
        Learner(self.db).recordAnswer(ex["space_id"], ex["concept_id"], questionId, score, "apply", 0.0, 0, None, None,
                                      misconception)
