#learner model, an elo and irt style ability estimate per student and concept, see docs/ARCHITECTURE.md section 3
import math

difficultyScale = {"easy": -1.0, "medium": 0.0, "hard": 1.5}
bloomOrder = ["remember", "understand", "apply", "analyze", "evaluate", "create"]
#the reference item is medium difficulty, about six medium successes from a cold start reach the bar
masteryRefD = 0.0
masteryP = 0.85
masteryMinAttempts = 4
kA = 1.0
kB = 0.05
kItem = 0.15


#the logistic curve
def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


#the chance of a correct answer, with a guessing floor for multiple choice
def pCorrect(theta, difficulty, nOptions=0):
    guess = 0.0
    if nOptions and nOptions > 1:
        guess = 1.0 / nOptions
    return guess + (1.0 - guess) * sigmoid(theta - difficulty)


#the step size shrinks as the student answers more
def kFactor(n):
    return kA / (1.0 + kB * n)


#the result of one graded answer
class Update:

    def __init__(self, theta, itemDifficulty, expected):
        self.theta = theta
        self.itemDifficulty = itemDifficulty
        self.expected = expected


#one graded response, score is partial credit between 0 and 1
def update(theta, attempts, difficulty, score, nOptions=0):
    score = min(1.0, max(0.0, score))
    p = pCorrect(theta, difficulty, nOptions)
    delta = score - p
    newTheta = theta + kFactor(attempts) * delta
    newDifficulty = difficulty - kItem * delta
    return Update(newTheta, newDifficulty, p)


#the chance to answer a medium free response item correctly
def masteryProbability(theta):
    return sigmoid(theta - masteryRefD)


#progress toward the mastery bar for display, 0 with no evidence and 1 at the bar
def progress(theta, attempts, mastered):
    if mastered:
        return 1.0
    if attempts == 0:
        return 0.0
    p = masteryProbability(theta)
    #below this the student is clearly not there yet, it keeps the meter moving after early misses
    floor = 0.25
    return max(0.0, min(0.99, (p - floor) / (masteryP - floor)))


#recent is a newest first list of (score, bloom) for the concept
def isMastered(theta, attempts, recent):
    if attempts < masteryMinAttempts or masteryProbability(theta) < masteryP:
        return False
    lastTwo = recent[:2]
    if len(lastTwo) < 2:
        return False
    applied = False
    for score, bloom in lastTwo:
        if score < 0.75:
            return False
        if bloom in bloomOrder and bloomOrder.index(bloom) >= 2:
            applied = True
    return applied


#a new concept starts a little below the average of its prerequisites
def coldStartTheta(prereqThetas):
    if not prereqThetas:
        return 0.0
    return sum(prereqThetas) / len(prereqThetas) - 0.5


#the state name the interface and the curriculum use
def stateOf(theta, attempts, mastered, exposures):
    if mastered:
        return "mastered"
    if attempts == 0:
        if exposures:
            return "learning"
        return "new"
    p = masteryProbability(theta)
    if p < 0.35 and attempts >= 2:
        return "struggling"
    return "learning"


#the difficulty band whose predicted success is closest to the target
def difficultyForTarget(theta, targetP=0.7):
    best = "medium"
    bestGap = 9.0
    for name in difficultyScale:
        gap = abs(sigmoid(theta - difficultyScale[name]) - targetP)
        if gap < bestGap:
            best = name
            bestGap = gap
    return best
