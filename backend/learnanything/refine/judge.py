#the blind comparison of the old and the new version by a different model, and the decision to accept
import random

from ..ai.refine_roles import judgeMessages
from ..ai.refine_schema import refineJudgeSchema
from ..ai.refine_view import diffView
from ..ai.errors import AIUnavailable
from ..ai.errors import RuntimeUnavailable
from .bridge import cleanField
from .guard import pageQuestionIds
from .settings import Rejected
from .settings import Yielded
from .settings import margin
from .settings import taskName

criteria = ("accuracy", "clarity", "visuals", "code")


#the scores of one version in one verdict, side is a or b
def sideScores(verdict, side):
    scores = {}
    for name in criteria:
        scores[name] = verdict.get(f"{name}_{side}", 0)
    return scores


#the average score per criterion over all verdicts for one side
def averageScores(rows, side):
    average = {}
    for name in criteria:
        total = 0
        for row in rows:
            total += row[side][name]
        average[name] = round(total / max(1, len(rows)), 2)
    return average


#the reason a verdict does not accept the new version, an empty text when it does
def verdictReason(verdict, new, newScores, oldScores, diff, minimum):
    old = "B"
    if new == "B":
        old = "A"
    if verdict.get(f"gives_away_{new.lower()}"):
        return "the judge found that the new version gives away or contradicts a check's answer"
    if verdict["winner"] == "tie":
        return "the judge called it a tie"
    if verdict["winner"] != new:
        return "the judge preferred the earlier version"
    if newScores["accuracy"] < oldScores["accuracy"]:
        return f"accuracy went down ({oldScores['accuracy']} → {newScores['accuracy']})"
    if diff < minimum:
        return f"not clearly better (margin {diff:g})"
    return ""


#accept only when every verdict prefers the new version by the margin with no loss in accuracy, judgments are pairs
#of a verdict dict and the label of the new version, A or B
def decide(judgments, minimum=margin):
    rows = []
    reasons = []
    for verdict, new in judgments:
        old = "B"
        if new == "B":
            old = "A"
        newScores = sideScores(verdict, new.lower())
        oldScores = sideScores(verdict, old.lower())
        diff = sum(newScores.values()) - sum(oldScores.values())
        winner = "tie"
        if verdict["winner"] == new:
            winner = "new"
        elif verdict["winner"] == old:
            winner = "old"
        rows.append({"new": newScores, "old": oldScores, "winner": winner, "margin": diff,
                     "reason": cleanField(verdict.get("reason", ""), 300),
                     "gives_away": bool(verdict.get(f"gives_away_{new.lower()}", False))})
        reason = verdictReason(verdict, new, newScores, oldScores, diff, minimum)
        if reason:
            reasons.append(reason)
    scores = {"old": averageScores(rows, "old"), "new": averageScores(rows, "new"), "judgments": rows}
    if not rows:
        return False, "no judgment", scores
    if reasons:
        return False, reasons[0], scores
    return True, "the judge preferred the new version in both orders", scores


#mixin of the improver, the judge call of a pass
class Judge:

    #the judge compares the old and the new version in both orders, returns pairs of verdict and label of the new one
    async def compareVersions(self, kind, old, new, passages, writer, judge, page=None):
        judge = judge or writer
        #measure again, if the writer and the judge do not fit together the writer goes first
        plan = await self.plan(force=True)
        if judge != writer and plan.needs.get(judge, 0) > plan.budget:
            await self.unloadModels({writer})
        keys = {}
        keys.update(self.sectionKeys(old))
        keys.update(self.sectionKeys(new))
        shownKeys = None
        if kind == "checks":
            shownKeys = keys
        aText, bText = diffView(old, new, shownKeys)
        keyText = self.keyListText(old, new)
        firstNew = random.choice("AB")
        secondNew = "B"
        if firstNew == "B":
            secondNew = "A"
        out = []
        for newLabel in (firstNew, secondNew):
            if newLabel == "A":
                a, b = bText, aText
            else:
                a, b = aText, bText
            messages = judgeMessages(kind, a, b, passages, keyText)
            try:
                verdict = await self.call(self.ctx.router.askJson(taskName, refineJudgeSchema, messages, models=[judge],
                                                                  temperature=0.0, maxTokens=600))
            except RuntimeUnavailable as error:
                raise Yielded() from error
            except AIUnavailable as error:
                raise Rejected(f"the judge could not compare them: {str(error)[:120]}") from error
            out.append((verdict, newLabel))
        return out

    #the answer keys of the checks of both versions, one line each, for the judge
    def keyListText(self, old, new):
        ids = list(dict.fromkeys(pageQuestionIds({"sections": [old]}) + pageQuestionIds({"sections": [new]})))
        lines = []
        for key in self.keyRows(ids):
            lines.append(f"- {cleanField(key['prompt'], 160)} → {cleanField(key['answer'], 120)}")
        return "\n".join(lines)
