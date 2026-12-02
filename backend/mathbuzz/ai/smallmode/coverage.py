#explain it back for tiny models, the learner text is judged against one key idea at a time with a vote
from ..errors import AIUnavailable
from ..errors import RuntimeUnavailable
from .examples import pickExample
from .prompts import microMessages
from .runner import tally
from .schemas import smallCoverSchema

maxLearnerChars = 1500


#true when the votes of the model say the learner text states the idea, None when no vote worked
async def ideaCovered(runner, text, idea, ex):
    messages = microMessages("cover", {"text": text[:maxLearnerChars], "idea": idea}, ex)
    found = await runner.vote(smallCoverSchema, [messages] * runner.votes, None, 0.4)
    if not found:
        return None
    values = []
    for i, value in found:
        values.append(value["covered"])
    winner, count = tally(values)
    if count * 2 <= len(values):
        other = runner.escalated()
        if other is None or runner.onFallback:
            return None
        runner.stats.fallbacks.append("cover")
        try:
            value = await other.call(smallCoverSchema, messages, None, 0.0)
        except RuntimeUnavailable:
            raise
        except AIUnavailable:
            return None
        return value["covered"] == "yes"
    return winner == "yes"


#which key ideas the learner covered and which are missing, a list of ideas and a list of verdicts
async def checkExplanation(runner, text, keyIdeas):
    ex = pickExample(text[:300], " ".join(keyIdeas))
    covered = []
    missing = []
    unknown = []
    for idea in keyIdeas:
        verdict = await ideaCovered(runner, text, idea, ex)
        if verdict is None:
            unknown.append(idea)
        elif verdict:
            covered.append(idea)
        else:
            missing.append(idea)
    return {"covered": covered, "missing": missing, "unknown": unknown}
