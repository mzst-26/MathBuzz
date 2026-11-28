#the parts of a section that need a vote: a multiple choice check whose key is verified, and a worked example whose
#arithmetic is computed by code, both made one field at a time
import hashlib
import random

from ...modules.expr import safeEval
from ...modules.numbers import formatLike
from ..errors import AIUnavailable
from ..errors import RuntimeUnavailable
from .checks import WrongCheck
from .checks import questionProblems
from .checks import workedProblems
from .prompts import microMessages
from .runner import tally
from .schemas import smallPickSchema
from .schemas import smallQuestionSchema
from .schemas import smallWorkedSchema
from .schemas import smallWrongSchema

letters = "ABCD"


#two dicts as one, the second wins
def merged(a, b):
    out = dict(a)
    out.update(b)
    return out


#options in the order of a rotation, so each vote sees the right answer under a different letter
def rotated(options, shift):
    out = []
    for j in range(len(options)):
        out.append(options[(j + shift) % len(options)])
    return out


#true when the independent votes of the model pick the claimed right answer, a larger model breaks a split
async def keyHolds(runner, facts, ex, prompt, options):
    messagesList = []
    for i in range(runner.votes):
        shown = rotated(options, i)
        messagesList.append(microMessages("pick", merged(facts, {"prompt": prompt, "options": shown}), ex))
    found = await runner.vote(smallPickSchema, messagesList, None, 0.6)
    hits = []
    for i, value in found:
        letter = letters.index(value["choice"])
        if letter < len(options):
            hits.append((letter + i) % len(options))
    if hits:
        winner, count = tally(hits)
        if winner == 0 and count * 2 > len(hits):
            return True
        if winner != 0 and count * 2 > len(hits):
            return False
    other = runner.escalated()
    if other is None or runner.onFallback:
        return False
    runner.stats.fallbacks.append("pick")
    found = await other.vote(smallPickSchema, messagesList[:1], None, 0.0)
    if not found:
        return False
    return letters.index(found[0][1]["choice"]) == 0


#the options of a check in a fixed shuffle that depends on the question, the index of the right one
def shuffled(prompt, options):
    seed = int(hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:8], 16)
    order = list(range(len(options)))
    random.Random(seed).shuffle(order)
    return order


#one mcq check block, None when the model could not write a question whose key survives the vote
async def makeCheck(runner, facts, ex, difficulty="easy"):
    for attempt in range(2):
        heat = 0.3 + 0.3 * attempt
        try:
            q = await runner.ask("question", smallQuestionSchema, microMessages("question", facts, ex),
                                 questionProblems, heat)
            wrongFacts = merged(facts, {"prompt": q["prompt"], "correct": q["correct"]})
            w = await runner.ask("wrong", smallWrongSchema, microMessages("wrong", wrongFacts, ex),
                                 WrongCheck(q["correct"]), heat)
        except RuntimeUnavailable:
            raise
        except AIUnavailable:
            runner.stats.rejected += 1
            continue
        options = [q["correct"]] + list(w["wrong"])
        feedback = ["Correct."] + list(w["wrong_why"])
        if not await keyHolds(runner, facts, ex, q["prompt"], options):
            runner.stats.rejected += 1
            continue
        order = shuffled(q["prompt"], options)
        shownOptions = []
        shownFeedback = []
        right = 0
        for k in range(len(order)):
            shownOptions.append(options[order[k]])
            shownFeedback.append(feedback[order[k]])
            if order[k] == 0:
                right = k
        return {"type": "check", "check_type": "mcq", "prompt": q["prompt"], "options": shownOptions,
                "correct": right, "option_feedback": shownFeedback, "why_right": q["why_right"],
                "hint": "Go back to the explanation above and find the sentence that answers this.",
                "bloom": "understand", "difficulty": difficulty}
    return None


#the value of a checked worked example, None when it does not run
def valueOf(sample):
    try:
        return round(safeEval(sample["expr"]), 6)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


#a worked example block, the model writes the expression, code computes the result, several samples must agree
async def makeWorked(runner, facts, ex):
    messages = microMessages("worked", facts, ex)
    found = await runner.vote(smallWorkedSchema, [messages] * runner.votes, workedProblems, 0.5)
    values = []
    for i, sample in found:
        v = valueOf(sample)
        if v is not None:
            values.append(v)
    chosen = None
    if values:
        winner, count = tally(values)
        if count >= 2 or (runner.votes == 1 and count == 1):
            for i, sample in found:
                if valueOf(sample) == winner:
                    chosen = sample
                    break
    if chosen is None:
        other = runner.escalated()
        if other is not None and not runner.onFallback:
            runner.stats.fallbacks.append("worked")
            try:
                chosen = await other.call(smallWorkedSchema, messages, workedProblems, 0.0)
            except RuntimeUnavailable:
                raise
            except AIUnavailable:
                chosen = None
    if chosen is None:
        return None
    result = formatLike(valueOf(chosen), "")
    text = chosen["text"]
    if result not in text:
        text = text.rstrip() + f" So the answer is **{result}**."
    return {"type": "worked", "text": text, "say": "", "expr": chosen["expr"], "result": result}
