#shared checks for template params, a latex allow list, dot quoting and id lists
import re

#the latex macros a formula may use, anything else is refused
latexMacros = set("""frac dfrac tfrac sqrt cdot times div pm mp le leq ge geq ne neq approx equiv sim propto
pi theta alpha beta gamma delta epsilon varepsilon lambda mu sigma omega phi varphi rho tau eta kappa nu xi zeta chi psi
Delta Gamma Lambda Sigma Omega Phi Theta Pi Psi
sum prod int iint oint lim infty partial nabla to rightarrow leftarrow Rightarrow Leftrightarrow mapsto
left right big Big bigg Bigg sin cos tan sec csc cot arcsin arccos arctan sinh cosh tanh log ln exp det max min
mathbf mathrm mathit mathcal mathbb boldsymbol vec hat bar overline underline dot ddot tilde text textbf
quad qquad in notin subset subseteq cup cap emptyset forall exists neg land lor oplus otimes circ
ldots cdots vdots ddots binom pmatrix bmatrix vmatrix matrix begin end prime degree angle perp parallel
""".split())
#environments allowed after begin and end
latexEnvironments = set("pmatrix bmatrix vmatrix matrix cases aligned array".split())
macroPattern = re.compile(r"\\([A-Za-z]+|.)")
envPattern = re.compile(r"\\(begin|end)\{([A-Za-z*]+)\}")
#a few spacing marks that are one character after the backslash
latexMarks = set([",", ";", ":", "!", " ", "{", "}", "\\", "|", "_", "&"])
maxLatex = 300


#the problems of a latex formula, an empty list when it is safe to compile
def latexProblems(text):
    if not isinstance(text, str):
        return ["a formula must be text"]
    if len(text) > maxLatex:
        return [f"a formula may have at most {maxLatex} characters"]
    problems = []
    for mark in ("^^", "%", "$", "#", "`"):
        if mark in text:
            problems.append(f"a formula may not contain {mark}")
    for match in macroPattern.finditer(text):
        name = match.group(1)
        if len(name) == 1 and not name.isalpha():
            if name not in latexMarks:
                problems.append(f"a formula may not use \\{name}")
            continue
        if name not in latexMacros:
            problems.append(f"the macro \\{name} is not allowed")
    for match in envPattern.finditer(text):
        if match.group(2) not in latexEnvironments:
            problems.append(f"the environment {match.group(2)} is not allowed")
    return problems


#a dot string with quotes, backslashes and new lines escaped, so a label can never become dot code
def dotQuote(text):
    text = str(text)
    text = text.replace("\\", "\\\\")
    text = text.replace('"', '\\"')
    text = text.replace("\r", "")
    text = text.replace("\n", "\\n")
    return '"' + text + '"'


#problems for a list of items whose ids must be unique
def uniqueIds(items, where):
    seen = []
    problems = []
    for item in items:
        itemId = item.get("id")
        if itemId in seen:
            problems.append(f"{where} has the id {itemId} twice")
        seen.append(itemId)
    return problems


#problems for references to ids that do not exist
def knownIds(references, ids, where):
    problems = []
    for ref in references:
        if ref not in ids:
            problems.append(f"{where} names {ref}, which is not defined")
    return problems
