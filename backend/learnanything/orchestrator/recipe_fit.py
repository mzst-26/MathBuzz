#which recipes fit a piece of content, a recipe needs what it shows to be in the content
import re

from .recipe_catalogue import recipeIds

#recipes that fit any content
genericRecipes = ("analogy", "key-point", "compare-two", "spectrum", "myth-fact", "problem-hook", "check-question",
                  "curve-walk", "cycle", "pipeline", "before-after", "agent-loop", "inside-parts", "hierarchy",
                  "black-box", "choice-split")
#the topic words a recipe needs in the content
topicWords = {
    "kmeans-run": r"k-?means|\bclusters?\b|clustering|centroids?",
    "pca-3d": r"\bpca\b|principal component|dimensionality reduction|eigenvector",
    "line-fit": r"regression|best fit|least squares|line of best|fits? a (straight )?line|slope and intercept",
    "gradient-descent": r"gradient|descent",
    "descent-3d": r"gradient|descent|loss surface|error surface",
    "network-pass": r"neural net|network|\blayers?\b|neurons?|perceptron|forward pass",
    "weighted-sum": r"\bweights?\b|weighted|\bbias\b|neurons?|perceptron|linear model",
    "q-table": r"q-?table|q-?values?|q-?learning|action[- ]values?|\bq\s*\(",
    "grid-path": r"\bgrid|maze|cells?\b|gridworld",
    "bandit-arms": r"bandit|slot machine|\barms?\b|explor|exploit",
    "bell-curve": r"normal distribution|gaussian|bell[- ]curve|standard deviation",
    "running-mean": r"\bmean\b|average",
    "nudge-update": r"\bupdate|learning rate|step size|\balpha\b|α|towards the target|incremental",
    "discounted-return": r"discount|\bgamma\b|γ|\breturns?\b",
    "bayes-update": r"bayes|\bprior\b|likelihood|posterior",
    "confusion-matrix": r"confusion|precision|recall|accuracy|true positive|false positive|classifier",
}
countPattern = re.compile(r"(?<![\w.])(\d{1,6})(?![\d.])\s+(?:[a-z-]+\s+){0,2}?(?:[a-z-]+s|times|people|data)\b",
                          re.I)
numberPattern = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])")
calcPattern = re.compile(r"\d\s*[)}\]]*\s*(?:[+×*/÷^·]|\s[-−]\s|−|\\times|\\cdot|\\div)\s*[({\[]*\s*"
                         r"(?:\\left\(\s*)?-?\d|\\frac\{\s*-?\d[^{}]*\}\{\s*-?\d")
equationLeft = re.compile(r"(?:[A-Za-zͰ-Ͽ][\w']*(?:\s*\([^()=\n]*\))?|\\[a-zA-Z]+(?:_\{?\w+\}?)?)\s*"
                          r"(?:=|\\leftarrow|←)\s*([^=\n]{1,160})")
equationOperator = re.compile(r"[+×*/·^∑√]|\s[-−]\s|\\(?:frac|sum|max|min|prod|cdot|times|log|exp|sqrt|mathbb)\b|\w\(")
#words that end the right hand side of an equation found in running text
sideEnd = re.compile(r"[.;,:](?:\s|$)|\s(?:means|so|which|because|is|for|when|where)\s")
#the words before a number that show it is a value and not a count
valueWords = re.compile(r"(?:\bof|\bworth|\bis|\bequals|=|\breward|\bvalue|\bscore|\bgives?)\s*$", re.I)


#an equation in the content, a formula with an operator on its right side, not an assignment such as gamma = 0.9
def hasEquation(text):
    t = str(text or "")
    if re.search(r"^Equation:", t, re.M):
        return True
    t = t.replace("$", " ")
    for m in equationLeft.finditer(t):
        rhs = sideEnd.split(m.group(1))[0]
        if equationOperator.search(rhs):
            return True
    return False


#the whole numbers of the content that count things, not values
def countedNumbers(t, table):
    counts = set()
    for m in countPattern.finditer(t):
        before = t[max(0, m.start() - 14):m.start()]
        if not valueWords.search(before):
            counts.add(m.group(1))
    if table:
        for line in t.splitlines():
            if line.count("|") >= 2:
                for c in line.split("|"):
                    if re.fullmatch(r"\s*\d{1,6}\s*", c):
                        counts.add(c.strip())
    return counts


#what a piece of content offers a recipe, its numbers, counts, a calculation, an equation and a table
def contentFeatures(text, kinds=()):
    t = str(text or "")
    numbers = set()
    for m in numberPattern.finditer(t):
        numbers.add(m.group(0))
    table = "table" in kinds or bool(re.search(r"^\s*\|?[^|\n]+\|[^|\n]+\|", t, re.M))
    counts = countedNumbers(t, table)
    return {"numbers": len(numbers), "counts": len(counts), "calc": "work" in kinds or bool(calcPattern.search(t)),
            "equation": "eq" in kinds or hasEquation(t), "table": table}


#an unknown in an equation or a term like 2x, the step is algebra rather than a sum code computes
algebraPattern = re.compile(r"\b\d+[xyn]\b|\b[xy]\s*[-+=]|[-+=]\s*\d*[xy]\b|\b[xy]\s*\^")


#true when the content mentions the topic of a recipe
def onTopic(recipeId, low):
    return bool(re.search(topicWords[recipeId], low))


#true when the content has what the recipe needs
def precondition(recipeId, text, feats=None):
    f = feats
    if f is None:
        f = contentFeatures(text)
    low = str(text or "").lower()
    if recipeId in genericRecipes:
        return True
    if recipeId in ("formula-callouts", "equation-parts", "words-to-symbols"):
        return f["equation"]
    if recipeId == "table-read":
        return f["table"]
    if recipeId == "worked-calc":
        #solving for an unknown (2x + 3 = 11) is algebra, a small model then writes "2x - 3" as arithmetic
        if algebraPattern.search(str(text or "")):
            return False
        return f["calc"] or f["numbers"] >= 2
    if recipeId == "discounted-return":
        return onTopic(recipeId, low) and (f["calc"] or f["numbers"] >= 1)
    if recipeId == "count-to-prob":
        return f["counts"] >= 2
    if recipeId == "confusion-matrix":
        return f["counts"] >= 2 and onTopic(recipeId, low)
    if recipeId == "running-mean":
        return onTopic(recipeId, low) and f["numbers"] >= 2
    if recipeId == "bayes-update":
        return onTopic(recipeId, low) or ("probabilit" in low and " given " in low)
    if recipeId in topicWords:
        return onTopic(recipeId, low)
    #a recipe added to the kit later is offered once it has a precondition here
    return False


#recipes that draw the maths itself: graphs that move, 3d surfaces, equations built part by part, worked sums and
#tables; MathBuzz videos use only these, never the story, icon and box recipes
mathsRecipes = ["curve-walk", "line-fit", "bell-curve", "gradient-descent", "descent-3d", "pca-3d", "equation-parts",
                "formula-callouts", "words-to-symbols", "worked-calc", "weighted-sum", "running-mean",
                "count-to-prob", "bayes-update", "table-read"]
#offered when the content passes no maths precondition, the model fills them from the page
mathsDefaults = ["curve-walk", "equation-parts", "formula-callouts"]


#only the maths recipes of a list, in its order, plus the defaults so a plan of three or more scenes never has to
#repeat a recipe in a row
def mathsOnly(ids):
    out = []
    for rid in ids:
        if rid in mathsRecipes:
            out.append(rid)
    known = recipeIds()
    for rid in mathsDefaults:
        if rid in known and rid not in out:
            out.append(rid)
    return out


#the recipes whose preconditions hold for this content, in catalogue order
def allowedRecipes(text, kinds=()):
    feats = contentFeatures(text, kinds)
    out = []
    for rid in recipeIds():
        if precondition(rid, text, feats):
            out.append(rid)
    return out
