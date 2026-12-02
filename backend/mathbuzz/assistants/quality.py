#runs the lint checks of the profile rules on a section and the guardrail on tutor text, for the quality metrics
import re

from .lints import abcParses
from .lints import caseOpener
from .lints import checkEveryTwoSteps
from .lints import codeHasTests
from .lints import codeLinesShort
from .lints import codeStaged
from .lints import equationsSpoken
from .lints import hasGoalBlock
from .lints import mcqFeedback
from .lints import newTermsMax6
from .lints import newWordsHaveAudio
from .lints import newWordsMax8
from .lints import predictBeforeWrite
from .lints import predictFirst
from .lints import questionHeading
from .lints import quotesInSources
from .lints import stagesMax7
from .lints import timelineMax10
from .lints import unitsPresent
from .lints import wordsGraphNumbers
from .lints import workedBeforeCheck
from .lints import workedBeforeNotation
from .lints import verdict

#line starts that mark a list, a quote or code rather than prose
notProse = ("-", "*", "+", ">", "#", "|", "```")


#every lint by the name a profile rule uses
lintRegistry = {
    "workedBeforeNotation": workedBeforeNotation,
    "workedBeforeCheck": workedBeforeCheck,
    "equationsSpoken": equationsSpoken,
    "checkEveryTwoSteps": checkEveryTwoSteps,
    "mcqFeedback": mcqFeedback,
    "codeLinesShort": codeLinesShort,
    "codeHasTests": codeHasTests,
    "codeStaged": codeStaged,
    "predictBeforeWrite": predictBeforeWrite,
    "unitsPresent": unitsPresent,
    "predictFirst": predictFirst,
    "stagesMax7": stagesMax7,
    "timelineMax10": timelineMax10,
    "newWordsHaveAudio": newWordsHaveAudio,
    "newTermsMax6": newTermsMax6,
    "newWordsMax8": newWordsMax8,
    "quotesInSources": quotesInSources,
    "questionHeading": questionHeading,
    "abcParses": abcParses,
    "hasGoalBlock": hasGoalBlock,
    "wordsGraphNumbers": wordsGraphNumbers,
    "caseOpener": caseOpener,
}


#run one lint by name, an unknown name is reported and skipped
def runLint(name, section, context=None):
    if context is None:
        context = {}
    lint = lintRegistry.get(name)
    if lint is None:
        print(f"Unknown lint {name}")
        return None
    return lint(section, context)


#run the lints of every profile rule that applies to a section kind
def lintSection(profile, section, sectionKind="teach", context=None):
    if context is None:
        context = {}
    results = []
    for rule in profile["teaching"]:
        if not rule["lint"]:
            continue
        if "section" not in rule["roles"] and "improver" not in rule["roles"]:
            continue
        if rule["sections"] and sectionKind not in rule["sections"]:
            continue
        outcome = runLint(rule["lint"], section, context)
        if outcome is None:
            continue
        outcome["rule"] = rule["id"]
        outcome["lint"] = rule["lint"]
        results.append(outcome)
    return results


#the share of applicable lints that passed, None when none applied
def lintRate(results):
    applied = 0
    passed = 0
    for item in results:
        if not item["applies"]:
            continue
        applied += 1
        if item["passed"]:
            passed += 1
    if applied == 0:
        return None
    return passed / applied


#the results by rule id as true or false, for the improver checklist
def lintMarks(results):
    marks = {}
    for item in results:
        if item["applies"]:
            marks[item["rule"]] = item["passed"]
    return marks


#true when a line of text reads as a list, quote, heading or code
def isNotProse(line):
    stripped = line.strip()
    for start in notProse:
        if stripped.startswith(start):
            return True
    if re.match(r"^\d+[.)] ", stripped):
        return True
    return False


#the longest run of continuous prose in words, list lines and code break a run
def longestProse(text):
    longest = 0
    run = 0
    inCode = False
    for line in str(text).split("\n"):
        if line.strip().startswith("```"):
            inCode = not inCode
            run = 0
            continue
        if inCode or not line.strip() or isNotProse(line):
            run = 0
            continue
        run += len(line.split())
        if run > longest:
            longest = run
    return longest


#the writing guardrail, a tutor answer about an assessed task may not hold more than limit words of prose
def assessedProseGuard(text, limit=40):
    words = longestProse(text)
    if words > limit:
        return verdict(False, f"{words} words of continuous prose, at most {limit}")
    return verdict(True, f"longest prose run {words} words")
