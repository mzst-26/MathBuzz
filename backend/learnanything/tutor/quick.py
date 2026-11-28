#the quick action chips of the tutor, from the assistant profile of the module, Draw it and the goal chip always there
import copy
import logging

log = logging.getLogger("learnanything.tutor")

#the chips used when the assistants package cannot give any, the same as the general profile
defaultChips = [
    {"id": "general.simpler", "label": "Explain more simply", "strategy": "simpler",
     "prompt": "Explain this again in plain everyday words with one familiar comparison, in at most five sentences."},
    {"id": "general.numeric-example", "label": "Give a small numeric example", "strategy": "example",
     "prompt": "Give one small example with easy numbers, worked line by line, every number checked."},
    {"id": "general.quiz-me", "label": "Quiz me on this", "strategy": "quiz",
     "prompt": "Ask one question at a time about this idea and wait for the answer before the next."},
    {"id": "general.draw-it", "label": "Draw it", "strategy": "visual",
     "prompt": "Pick one diagram that shows this idea and say what to look at in it."},
    {"id": "general.goal", "label": "How does this connect to my goal?", "strategy": "connect",
     "prompt": "Link this idea to the students goal for the module in two or three sentences."},
]
#assistant strategies that match a teaching strategy of the bandit in learning/bandit.py
banditStrategies = {"simpler": "intuition", "example": "worked_example"}


#the kind of a chip, draw runs Draw it, quiz keeps the quiz mode on, ask is a normal turn
def chipKind(chip):
    last = chip["id"].split(".")[-1]
    if last == "draw-it" or chip["label"] == "Draw it":
        return "draw"
    if chip["strategy"] == "quiz":
        return "quiz"
    return "ask"


#the chips of the assistant profile of a module, None when the assistants package cannot answer
def profileChips(db, spaceId):
    try:
        from ..assistants.compile import fromPick
        from ..assistants.compile import quickActions
        from ..assistants.store import choiceForModule
        pick = choiceForModule(db, spaceId)
        if pick is None:
            return None
        return quickActions(fromPick(pick))
    except Exception:
        #the assistants package is optional for the tutor, the default chips are used
        log.exception("quick actions of the assistant profile failed")
        return None


#true when a list of chips has one of a kind or strategy
def hasChip(chips, kind, strategy):
    for chip in chips:
        if chipKind(chip) == kind or chip["strategy"] == strategy:
            return True
    return False


#every chip of a module with its prompt, Draw it and the goal chip are added when the profile has none
def moduleChips(db, spaceId):
    chips = profileChips(db, spaceId)
    if not chips:
        chips = copy.deepcopy(defaultChips)
    if not hasChip(chips, "draw", "draw"):
        chips.append(copy.deepcopy(defaultChips[3]))
    if not hasChip(chips, "connect", "connect"):
        chips.append(copy.deepcopy(defaultChips[4]))
    return chips


#the public chips, the prompts stay on the server
def publicChips(db, spaceId):
    found = []
    for chip in moduleChips(db, spaceId):
        found.append({"id": chip["id"], "label": chip["label"], "kind": chipKind(chip),
                      "strategy": banditStrategies.get(chip["strategy"])})
    return found


#one chip of a module by id, the short id after the profile name also matches, None when unknown
def findChip(db, spaceId, chipId):
    if not chipId:
        return None
    for chip in moduleChips(db, spaceId):
        if chip["id"] == chipId or chip["id"].split(".")[-1] == chipId:
            return chip
    return None


#the instruction a chip adds to the system prompt, the goal chip names the goal of the module
def chipInstruction(chip, goal=""):
    text = f"The student pressed the quick action \"{chip['label']}\". {chip['prompt']}"
    if chip["strategy"] == "connect":
        text += " Name the goal of the student in your own words and explain the link in general terms."
        if not goal:
            text += " No goal is stated yet, so ask the student what it is."
    return text
