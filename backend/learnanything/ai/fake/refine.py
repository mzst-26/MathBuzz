#deterministic fake replies for the background improver, they read the numbered section the prompt shows
import re

#test switches on the provider, each has a camel case name and the old snake case name
switchNames = {
    "refineWorthIt": "refine_worth_it",
    "refineBadMath": "refine_bad_math",
    "refineNewStep": "refine_new_step",
    "refineExercise": "refine_exercise",
    "refineJudge": "refine_judge",
}
summaries = {
    "explain": "Each idea now starts in plain words, then a small example with numbers before the notation.",
    "design": "A diagram now shows the whole mechanism, step by step.",
    "checks": "One more check, with wrong answers taken from common misconceptions.",
    "code": "The code is now read top to bottom, line by line.",
}


#a switch a test set on the provider, under its camel case or its old name
def switch(provider, name, default):
    if provider is None:
        return default
    value = getattr(provider, name, None)
    if value is None:
        value = getattr(provider, switchNames[name], None)
    if value is None:
        return default
    return value


#the text inside one fenced block of the prompt
def fenced(text, label):
    match = re.search(r"<<<(" + label + r"-[0-9a-f]{8})\n(.*?)\n\1>>>", text, re.S)
    if match:
        return match.group(2)
    return ""


#the pass kind the prompt asks for
def passKind(user):
    match = re.search(r"^Pass: (\w+)", user, re.M)
    if match:
        return match.group(1)
    return "explain"


#the steps of the numbered rendering, each with its number, level, title and blocks as number, type and text
def readSteps(section):
    out = []
    for line in section.splitlines():
        match = re.match(r"^Step (\d+) \((\w*)\): (.*)$", line)
        if match:
            level = match.group(2) or "building"
            out.append({"n": int(match.group(1)), "level": level, "title": match.group(3), "blocks": []})
            continue
        match = re.match(r"^  (\d+)\. (\w+)[ :(](.*)$", line)
        if match and out:
            out[-1]["blocks"].append((int(match.group(1)), match.group(2), match.group(3)))
    return out


#keep every block of a step as it is
def keepAll(step):
    blocks = []
    for number, kind, text in step["blocks"]:
        blocks.append({"type": "keep", "ref": number})
    return blocks


#what the reviewer says, one problem unless a test says there is nothing to change
def critique(user, provider=None):
    kind = passKind(user)
    worth = switch(provider, "refineWorthIt", True)
    problems = []
    if worth:
        problems.append({"where": "step 1", "problem": "it starts with the rule before saying what it is for",
                         "fix": "open in plain words with one small example"})
    return {"problems": problems, "worth_it": bool(worth), "summary": summaries.get(kind, "A clearer version.")}


#the explain patch, a plain words opening and a small worked example at the top of step 1
def explainPatch(first, provider):
    topic = re.sub(r"^step\s*\d+\s*[:.]\s*", "", first["title"], flags=re.I).strip() or "this idea"
    opening = {"type": "md", "text": f"In plain words first: {topic[:80]}. We start from one small case and only "
                                     f"then write the general rule."}
    worked = {"type": "worked", "text": "A small case with numbers: $2 + 3 \\times 4 = 2 + 12 = 14$.",
              "say": "2 plus 3 times 4 is 2 plus 12, which is 14.", "expr": "2 + 3*4", "result": "14"}
    #tests ask for a wrong result that the verifier must catch
    if switch(provider, "refineBadMath", False):
        worked["result"] = "15"
        worked["text"] = "A small case with numbers: $2 + 3 \\times 4 = 15$."
    steps = [{"step": first["n"], "title": first["title"], "level": first["level"],
              "blocks": [opening, worked] + keepAll(first)}]
    #tests ask for a new step that fills a gap after step 1
    if switch(provider, "refineNewStep", False):
        gap = {"type": "md", "text": "From one small case to the general rule, one change at a time."}
        steps.append({"step": 0, "after": first["n"], "title": "Step: the gap between the example and the rule",
                      "level": "building", "key_ideas": ["one small case", "then the rule"], "blocks": [gap]})
    return {"steps": steps, "panel": {"kind": "none"}, "summary": summaries["explain"]}


#true when a step already has a designed picture
def hasPicture(step):
    for number, kind, text in step["blocks"]:
        if "designed picture" in text:
            return True
    return False


#the design patch, a flow diagram as the panel or a picture for a step when the panel is a code walkthrough
def designPatch(section, steps):
    if "Panel (beside the steps): code walkthrough" not in section:
        nodes = [{"id": "in", "label": "What you know", "icon": "data", "tone": "start"},
                 {"id": "rule", "label": "Apply the rule", "icon": "gear"},
                 {"id": "out", "label": "A number", "icon": "model"},
                 {"id": "use", "label": "Compare and decide", "icon": "person", "tone": "goal"}]
        edges = [{"source": "in", "target": "rule", "label": "input"},
                 {"source": "rule", "target": "out", "label": "compute"},
                 {"source": "out", "target": "use", "label": "use it"}]
        panel = {"kind": "flow", "title": "The whole mechanism in one picture", "caption": "Follow the arrows.",
                 "direction": "lr", "nodes": nodes, "edges": edges}
        return {"steps": [], "panel": panel, "summary": summaries["design"]}
    chosen = steps[-1]
    for step in steps:
        if not hasPicture(step):
            chosen = step
            break
    picked = {"step": chosen["n"], "title": chosen["title"], "level": chosen["level"], "blocks": keepAll(chosen),
              "picture": "A loop that adds each term and then shrinks the weight"}
    return {"steps": [picked], "panel": {"kind": "none"}, "summary": "A picture now walks through the loop."}


#how many checks a step has
def checkCount(step):
    count = 0
    for number, kind, text in step["blocks"]:
        if kind == "check":
            count += 1
    return count


#the checks patch, one more multiple choice check on the step with the fewest checks
def checksPatch(steps):
    chosen = min(steps, key=checkCount)
    feedback = ["Right.", "Tempting because only one example is shown, but the rule is general.",
                "Tempting if you ignore the inputs; the output depends on them."]
    options = ["It turns what you know into a number you can compare", "It only works for the example shown",
               "It gives the same answer for every input"]
    new = {"type": "check", "check_type": "mcq", "prompt": "Which statement about this step is right?",
           "options": options, "correct": 0, "option_feedback": feedback,
           "why_right": "The step's rule maps inputs to a number.", "hint": "Reread the plain-words opening.",
           "bloom": "understand", "difficulty": "easy"}
    step = {"step": chosen["n"], "title": chosen["title"], "level": chosen["level"],
            "blocks": keepAll(chosen) + [new]}
    return {"steps": [step], "panel": {"kind": "none"}, "summary": summaries["checks"]}


#the code patch, a note that reads the code top to bottom, or a new exercise when a test asks for one
def codePatch(steps, provider):
    exerciseMode = switch(provider, "refineExercise", "")
    wanted = "code"
    if exerciseMode:
        wanted = "exercise"
    chosen = steps[0]
    for step in steps:
        found = False
        for number, kind, text in step["blocks"]:
            if kind == wanted:
                found = True
        if found:
            chosen = step
            break
    blocks = []
    for number, kind, text in chosen["blocks"]:
        if kind == "exercise" and exerciseMode:
            blocks.append(newExercise(exerciseMode == "good"))
            continue
        blocks.append({"type": "keep", "ref": number})
        if kind == "code":
            blocks.append({"type": "note", "text": "Read it top to bottom: set up, loop over the inputs, update, and "
                                                   "return the result."})
    step = {"step": chosen["n"], "title": chosen["title"], "level": chosen["level"], "blocks": blocks}
    return {"steps": [step], "panel": {"kind": "none"}, "summary": summaries["code"]}


#one small improvement for the pass the prompt asks for
def patch(user, provider=None):
    kind = passKind(user)
    section = fenced(user, "SECTION")
    steps = readSteps(section)
    if not steps:
        return {"steps": [], "panel": {"kind": "none"}, "summary": summaries.get(kind, "")}
    if kind == "explain":
        return explainPatch(steps[0], provider)
    if kind == "design":
        return designPatch(section, steps)
    if kind == "checks":
        return checksPatch(steps)
    return codePatch(steps, provider)


#a running totals exercise, the bad one has a test that fails on its own solution
def newExercise(good):
    solution = ("def running_total(xs):\n    out, t = [], 0\n    for x in xs:\n        t += x\n"
                "        out.append(t)\n    return out\n")
    second = "assert running_total([2]) == [3]"
    secondName = "a wrong expectation"
    if good:
        second = "assert running_total([]) == []"
        secondName = "handles an empty list"
    return {"type": "exercise", "title": "Write it yourself: running totals", "lang": "python",
            "prompt": "Complete `running_total(xs)` so it returns the running totals of the list.",
            "starter": "def running_total(xs):\n    # TODO: keep a total and append it after each item\n    pass\n",
            "solution": solution, "tests": ["assert running_total([1, 2, 3]) == [1, 3, 6]", second],
            "test_names": ["adds as it goes", secondName], "hint": "Keep a running total t.",
            "rubric": ["keeps a running total", "returns a list"]}


#the judge prefers the longer version unless a test says otherwise
def judge(user, provider=None):
    a = fenced(user, "VERSION_A")
    b = fenced(user, "VERSION_B")
    mode = switch(provider, "refineJudge", "")
    longer = "B"
    if len(a) > len(b):
        longer = "A"
    #the version containing this text wins
    if mode.startswith("contains:"):
        longer = "B"
        if mode[9:] in a:
            longer = "A"
        mode = ""
    shorter = "A"
    if longer == "A":
        shorter = "B"
    winner = longer
    if mode == "old":
        winner = shorter
    elif mode == "tie":
        winner = "tie"
    scores = {}
    for name in ("accuracy", "clarity", "visuals"):
        for side in ("a", "b"):
            scores[f"{name}_{side}"] = 3
    if winner in ("A", "B"):
        side = winner.lower()
        scores[f"clarity_{side}"] = 4
        scores[f"visuals_{side}"] = 4
        if mode == "accuracy":
            scores[f"accuracy_{side}"] = 2
    scores["code_a"] = 0
    scores["code_b"] = 0
    scores["winner"] = winner
    scores["reason"] = "One version builds the idea more clearly."
    return scores


#the responders look the functions up when called, so a test can replace one on this module
def respondCritique(request):
    return critique(request["user"], request["provider"])


def respondPatch(request):
    return patch(request["user"], request["provider"])


def respondJudge(request):
    return judge(request["user"], request["provider"])


responders = {"RefineCritique": respondCritique, "SectionPatch": respondPatch, "RefineJudge": respondJudge}
