#fake replies for the micro tasks of ai/smallmode, one responder per schema title
import re

fencePattern = re.compile(r"<<<([A-Z_]+)-[0-9a-f]+\n(.*?)\n[A-Z_]+-[0-9a-f]+>>>", re.S)


#the last request of a call, earlier turns hold the worked example
def lastRequest(request):
    parts = request["user"].split("Task:")
    return "Task:" + parts[-1]


#the text of a line that starts with a prefix
def lineOf(text, prefix):
    match = re.search(r"^" + re.escape(prefix) + r"\s*(.*)$", text, re.M)
    if match:
        return match.group(1).strip()
    return ""


#the text inside the fence of a label
def fenceOf(text, label):
    for m in fencePattern.finditer(text):
        if m.group(1) == label:
            return m.group(2)
    return ""


#the first words of a text
def firstWords(text, n):
    return " ".join(text.split()[:n])


def smallText(request):
    last = lastRequest(request)
    heading = lineOf(last, "Lesson point:")
    about = firstWords(lineOf(last, "About:"), 6)
    asked = re.search(r"Write about (\d+) words", last)
    words = 80
    if asked:
        words = int(asked.group(1))
    text = (f"{heading}. In plain words, this step is about {about}. First look at one small case and name its "
            f"parts. Then apply the same rule to a second case and compare what changed. ")
    while len(text.split()) < words:
        text += "Keep the rule the same and only change the case. "
    return {"text": text.strip()}


def smallTitle(request):
    heading = lineOf(lastRequest(request), "Lesson point:")
    return {"title": f"how {firstWords(heading.lower(), 5)} works"}


def smallSummary(request):
    return {"summary": "This section explained the idea with one small case and a rule to apply."}


def smallIdeas(request):
    return {"key_ideas": ["a plain definition", "a small case", "the rule applied"]}


def smallQuestion(request):
    text = fenceOf(lastRequest(request), "TEXT")
    return {"prompt": f"Which statement fits this explanation best: {firstWords(text, 5)}?",
            "correct": "A rule you apply to a small case", "why_right": "The explanation applies one rule to a case."}


def smallWrong(request):
    return {"wrong": ["A list of facts to memorise", "A picture with no meaning", "Something only experts can use"],
            "wrong_why": ["It is a rule to apply, not a list.", "The idea always ends in something you can use.",
                          "The idea is used from the first example."]}


#picks the option that says rule, the fake knows the right one
def smallPick(request):
    last = lastRequest(request)
    for m in re.finditer(r"^([ABCD])\) (.*)$", last, re.M):
        if "rule you apply" in m.group(2):
            return {"choice": m.group(1)}
    return {"choice": "A"}


def smallWorked(request):
    return {"text": "With 12 shared between 4 groups, 12 / 4 = 3 in each group.", "expr": "12 / 4"}


def smallCover(request):
    last = lastRequest(request)
    idea = set(re.findall(r"[a-z]+", lineOf(last, "Idea:").lower()))
    learner = set(re.findall(r"[a-z]+", fenceOf(last, "LEARNER").lower()))
    if idea and len(idea & learner) * 2 >= len(idea):
        return {"covered": "yes"}
    return {"covered": "no"}


responders = {"SmallText": smallText, "SmallTitle": smallTitle, "SmallSummary": smallSummary,
              "SmallIdeas": smallIdeas, "SmallQuestion": smallQuestion, "SmallWrong": smallWrong,
              "SmallPick": smallPick, "SmallWorked": smallWorked, "SmallCover": smallCover}
