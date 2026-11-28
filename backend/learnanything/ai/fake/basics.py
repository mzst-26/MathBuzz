#fake replies for the basic roles in ai/roles.py and plain text
import re

from .words import betweenMarkers
from .words import keywords

sectionNumbers = re.compile(r"^\[(\d+)\]", re.M)
conceptName = re.compile(r"Concept: (.+?) —")
optionLine = re.compile(r"^(\d+)\. (.+)$", re.M)
rubricLine = re.compile(r"^- (.+)$", re.M)
mapLine = re.compile(r"^- ([a-z0-9\-]+): (.+)$", re.M)


#a short teaching reply made from the words of the student
def textReply(user, system=""):
    if "Student:" in user:
        user = user.split("Student:")[-1]
    words = keywords(betweenMarkers(user), 4) or ["this idea"]
    cite = ""
    if "[1]" in system:
        cite = " [1]"
    return (f"Let's build this up step by step.\n\n**{words[0].capitalize()}** is the key idea here{cite}. "
            f"Think of it in plain words first, then we'll add the precise version.\n\n"
            f"1. Start with a small example involving {', '.join(words[:3])}.\n2. Notice what stays the same.\n\n"
            f"**Your turn:** in one sentence, how would you explain {words[0]} to a friend?")


#classify the first message, a question mark means a question
def intake(request):
    text = betweenMarkers(request["user"])
    words = keywords(text, 3) or ["new", "topic"]
    question = text.strip().endswith("?")
    titleWords = []
    for word in words[:3]:
        titleWords.append(word.capitalize())
    intent = "learn_topic"
    if question:
        intent = "ask_question"
    return {"intent": intent, "title": " ".join(titleWords), "goal": f"Understand {' '.join(words[:3])}",
            "level": "unknown", "wants_plan": not question}


#a chain of concepts from the frequent words, each needs the one before
def conceptPlan(request):
    user = request["user"]
    if "Sections:" in user:
        user = user.split("Sections:")[-1]
    body = betweenMarkers(user)
    sections = []
    for number in sectionNumbers.findall(body):
        sections.append(int(number))
    words = []
    for word in keywords(body, 12):
        if len(word) > 3:
            words.append(word)
    words = words[:6] or ["foundations", "core-idea", "application"]
    concepts = []
    for i in range(len(words)):
        word = words[i]
        prerequisites = []
        bloom = "understand"
        if i:
            prerequisites = [words[i - 1]]
            bloom = "apply"
        concepts.append({
            "key": word,
            "name": word.replace("-", " ").capitalize(),
            "summary": f"What {word} means and how to use it.",
            "difficulty": ["intro", "core", "advanced"][min(2, i // 2)],
            "importance": round(0.9 - i * 0.1, 2),
            "bloom": bloom,
            "prerequisites": prerequisites,
            "misconceptions": [f"Confusing {word} with {words[(i + 1) % len(words)]}"],
            "sections": sections[i:i + 1] or sections[:1],
        })
    return {"concepts": concepts}


#three questions, one of each type
def questionSet(request):
    match = conceptName.search(request["user"])
    name = "the concept"
    if match:
        name = match.group(1)
    mcq = {"type": "mcq", "prompt": f"Which statement best describes {name}?",
           "options": [
               {"text": f"It is the central idea that explains how {name} works in practice", "correct": True,
                "misconception": ""},
               {"text": "It only applies to edge cases", "correct": False,
                "misconception": "Thinking it is a special case"},
               {"text": "It is the same as its opposite", "correct": False,
                "misconception": "Confusing it with its opposite"},
               {"text": "It has no practical use", "correct": False, "misconception": "Seeing it as abstract only"},
           ], "answer": "the central idea", "bloom": "understand", "difficulty": "easy",
           "hint": "Think about what it is for.", "explanation": f"{name} is a central idea."}
    numeric = {"type": "numeric", "prompt": f"Warm-up for {name}: what is 6 × 7?", "answer": "42", "tolerance": 0,
               "bloom": "apply", "difficulty": "medium", "hint": "Multiply.", "explanation": "6 × 7 = 42."}
    short = {"type": "short", "prompt": f"In your own words, why does {name} matter?",
             "answer": f"{name} matters because it explains the core behaviour.",
             "rubric": [f"mentions {name.split()[0].lower()}", "gives a reason"], "bloom": "apply",
             "difficulty": "medium", "hint": "Give a reason.", "explanation": "A good answer gives a reason."}
    return {"questions": [mcq, numeric, short]}


#the longest option is taken as the answer
def blindAnswer(request):
    options = optionLine.findall(request["user"])
    best = "0"
    longest = -1
    for number, text in options:
        if len(text) > longest:
            longest = len(text)
            best = number
    return {"reasoning": "The longest option is most complete.", "choice": int(best)}


#a rubric point is met when the answer has its words
def pointMet(point, answer):
    words = []
    for word in keywords(point, 4):
        if word not in ("mentions", "gives"):
            words.append(word)
    found = False
    for word in words:
        if word in answer:
            found = True
    if words and found:
        return True
    return "reason" in point and "because" in answer


#grade by keyword overlap with each rubric point
def grade(request):
    user = request["user"]
    answer = betweenMarkers(user.split("Student answer:")[-1]).lower()
    rubricText = user.split("Rubric:")[-1].split("Student answer:")[0]
    points = []
    met = 0
    for point in rubricLine.findall(rubricText):
        ok = pointMet(point, answer)
        if ok:
            met += 1
        points.append({"point": point, "met": ok})
    level = "incorrect"
    if points and met == len(points):
        level = "correct"
    elif met:
        level = "partial"
    feedback = "Add the missing key idea and a reason."
    if level == "correct":
        feedback = "Good reasoning."
    misconception = ""
    if level == "incorrect":
        misconception = "Missing the core idea"
    return {"rationale": f"{met} of {len(points)} points met.", "points": points, "level": level,
            "feedback": feedback, "misconception": misconception}


#concepts named by the student, confusion when the student says so
def observation(request):
    user = request["user"]
    said = betweenMarkers(user.split("Student said:")[-1]).lower()
    hits = []
    for key, name in mapLine.findall(user):
        if name.lower() in said or key.replace("-", " ") in said:
            hits.append(key)
    signals = []
    if "confus" in said or "don't get" in said:
        for key in hits:
            signals.append({"concept": key, "signal": "confused", "note": "asked about it"})
    return {"concepts": hits, "signals": signals, "new_interest": ""}


#the first line as the title and the frequent words as topics
def docSummary(request):
    body = betweenMarkers(request["user"])
    words = keywords(body, 6)
    first = "Document"
    for line in body.splitlines():
        if line.strip():
            first = line.strip("# ").strip()
            break
    return {"title": first[:80], "summary": "Covers " + ", ".join(words) + ".", "topics": words}


#the replies of this file by schema title
responders = {
    "Intake": intake,
    "ConceptPlan": conceptPlan,
    "QuestionSet": questionSet,
    "BlindAnswer": blindAnswer,
    "Grade": grade,
    "Observation": observation,
    "DocSummary": docSummary,
}
