#bayesian knowledge tracing with propagation over the prerequisite graph
prior = 0.35
slip = 0.1
guessNumber = 0.2
guessExpr = 0.1
knownAt = 0.85
unknownAt = 0.2
decay = 0.8


def guessFor(kind):
    return guessExpr if kind == "expr" else guessNumber


#posterior that the skill is known after one answer
def update(p, correct, kind="number"):
    guess = guessFor(kind)
    if correct:
        num = p * (1 - slip)
        den = num + (1 - p) * guess
    else:
        num = p * slip
        den = num + (1 - p) * (1 - guess)
    return min(0.99, max(0.01, num / den))


#every skill that this one needs, with its distance
def ancestors(skills, skill):
    seen = {}
    todo = [(q, 1) for q in skills[skill]["prereqs"]]
    while todo:
        q, d = todo.pop()
        if q not in seen or d < seen[q]:
            seen[q] = d
            todo.extend((r, d + 1) for r in skills[q]["prereqs"])
    return seen


#every skill that needs this one, with its distance
def descendants(skills, skill):
    return {s: d for s, d in ((s, ancestors(skills, s).get(skill)) for s in skills) if d}


#answer a question about a skill and spread weaker evidence over the graph
#direct counts answers given on the skill itself, propagation never overrides them
def observe(skills, mastery, skill, correct, kind="number", direct=None):
    if direct is None:
        direct = {}
    counts = direct.setdefault(skill, [0, 0])
    counts[0 if correct else 1] += 1
    mastery[skill] = update(mastery[skill], correct, kind)
    if correct:
        #knowing a skill means its prerequisites are probably known too
        for q, d in ancestors(skills, skill).items():
            mastery[q] = mastery[q] + (1 - mastery[q]) * 0.6 * decay ** (d - 1)
    else:
        for q, d in descendants(skills, skill).items():
            mastery[q] = mastery[q] * (1 - 0.4 * decay ** (d - 1))
    #evidence about a skill itself keeps it on its own side of 0.5 against propagated evidence
    for q, (right, wrong) in direct.items():
        if right > wrong:
            mastery[q] = max(mastery[q], 0.5 + 0.1 * min(right - wrong, 3) if q != skill else mastery[q], 0.5)
        elif wrong > right and q != skill:
            mastery[q] = min(mastery[q], 0.5)
    for key in mastery:
        mastery[key] = min(0.99, max(0.01, mastery[key]))
    return mastery
