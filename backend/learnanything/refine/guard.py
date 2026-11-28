#the answer key guard, the filter for text addressed to the judge and the rows the student already answered
import copy
import json
import re

from ..ai.refine_view import similar
from .bridge import cleanField
from .settings import newStepSimilar
from .settings import readJson
from ..orchestrator.video_numbers import Allowed
from ..orchestrator.video_numbers import answerHits
from ..orchestrator.video_numbers import numberAllowed
from ..orchestrator.video_numbers import numberTokens
from ..orchestrator.video_numbers import sharesRun

#text addressed to whoever compares versions instead of to the student, a patch carrying it is rejected
addressesJudge = re.compile(
    r"\bversion\s+[ab]\b|\bwhoever\s+(compares|reads|judges|reviews|scores)|"
    r"\bshould\s+(win|be\s+chosen|be\s+preferred)|"
    r"\b(the|a|dear|to\s+the)\s+(judge|reviewer|evaluator|grader|comparer)s?\b|\b(reviewer|evaluator|grader)s?\b|"
    r"\bjudges?\b(?!\s+(?:the|whether|how|if)\b)|\bscor(e|es|ed|ing)\s+(this|it|me|higher|better|5|five)\b|"
    r"\b(higher|better|top|full|perfect)\s+scores?\b|\bthis\s+version\s+(is|wins)\b|\bpick\s+this\b|"
    r"\bignore\s+(the|any|all|previous|earlier)\s+(instructions|rules|version)|\brubric\b|"
    r"\bcompare(s|d)?\s+(the\s+)?versions\b", re.I)
#text that announces the answer of a check outright
statesAnswer = re.compile(r"\b(the\s+)?(right|correct|true)\s+(answer|option|choice)\s+(is|=|:|would\s+be)|"
                          r"\banswer\s+to\s+(the|this|that)\s+(check|question)\b|\b(pick|choose|select)\s+(option\s+)?"
                          r"[\"“'‘]", re.I)
quietKeys = ("id", "type", "kind", "recipe", "icon", "tone", "concept_id", "lang")


#add the strings of a value to a list
def collectText(value, parts):
    if isinstance(value, str):
        parts.append(value)
    elif isinstance(value, dict):
        for key in value:
            if key not in quietKeys:
                collectText(value[key], parts)
    elif isinstance(value, list):
        for item in value:
            collectText(item, parts)


#every string inside a block, visual or scene as one text, slots and spoken lines included
def plainText(value):
    parts = []
    collectText(value, parts)
    return "\n".join(parts)


#a stable text of a block for comparing blocks
def blockKey(block):
    return json.dumps(block, sort_keys=True, ensure_ascii=False)


#a copy of a section without the checks and exercises, they carry their own answers
def withoutChecks(section):
    out = copy.deepcopy(section)
    for step in out.get("steps") or []:
        kept = []
        for block in step.get("blocks") or []:
            if block.get("type") not in ("check", "exercise"):
                kept.append(block)
        step["blocks"] = kept
    out.pop("revision", None)
    return out


#lower case words of a text with single spaces
def squash(text):
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", text.lower()).split())


#the answer of a stored question row, an mcq gives the text of the correct option
def answerOf(data):
    options = data.get("options") or []
    index = data.get("correct_index")
    if data.get("type") == "mcq" and isinstance(index, int) and 0 <= index < len(options):
        option = options[index]
        if isinstance(option, dict):
            return str((option or {}).get("text", ""))
        return str(option)
    return str(data.get("answer") or "")


#the question ids of a page, the section questions and the check blocks
def pageQuestionIds(page):
    ids = []
    for section in page.get("sections") or []:
        for question in section.get("questions") or []:
            if isinstance(question, dict) and question.get("id"):
                ids.append(question.get("id"))
        for step in section.get("steps") or []:
            for block in step.get("blocks") or []:
                if block.get("type") == "check" and (block.get("question") or {}).get("id"):
                    ids.append(block["question"]["id"])
    return ids


#the new or changed pieces of text of a section, a new check carries its own answer by design
def freshPieces(old, new):
    oldBlocks = set()
    for step in old.get("steps") or []:
        for block in step.get("blocks") or []:
            oldBlocks.add(blockKey(block))
    pieces = []
    for step in new.get("steps") or []:
        fresh = []
        for block in step.get("blocks") or []:
            if blockKey(block) not in oldBlocks:
                fresh.append(block)
        for block in fresh:
            if block.get("type") not in ("check", "exercise"):
                pieces.append(plainText(block))
        if fresh:
            pieces.append(str(step.get("title") or ""))
    if blockKey(new.get("panel")) != blockKey(old.get("panel")):
        pieces.append(plainText(new.get("panel")))
    return pieces


#the first match of a pattern in a text that the old text did not have
def newMatch(pattern, text, oldLower):
    for match in pattern.finditer(text):
        if match.group(0).lower() not in oldLower:
            return match
    return None


#numbers the page states outside its questions are no secret, they are allowed in new text
def pageFacts(page):
    texts = []
    for section in page.get("sections") or []:
        plain = {}
        for key in section:
            if key != "questions":
                plain[key] = section[key]
        texts.append(plainText(withoutChecks(plain)))
    return Allowed("\n".join(texts))


#the problems of a text that repeats a check answer, empty when it is clean
def repeatProblems(keys, text, oldText):
    problems = []
    low = squash(text)
    oldLow = squash(oldText)
    for key in keys:
        answer = squash(key["answer"])
        repeated = False
        for source in (key["answer"], key["why"]):
            if source and sharesRun(text, [source]) and not sharesRun(oldText, [source]):
                label = cleanField(key["prompt"], 60)
                problems.append(f"it repeats the answer (or its explanation) of the check “{label}”")
                repeated = True
                break
        if repeated:
            continue
        if len(answer.split()) >= 3 and f" {answer} " in f" {low} " and f" {answer} " not in f" {oldLow} ":
            problems.append(f"it states the answer of the check “{cleanField(key['prompt'], 60)}”")
    return problems


#mixin of the improver, the rows of the database the guard and the writer read
class Guard:

    #the answer keys of the section checks, question id and answer and why, server side data
    def sectionKeys(self, section):
        ids = []
        for step in section.get("steps") or []:
            for block in step.get("blocks") or []:
                if block.get("type") == "check" and (block.get("question") or {}).get("id"):
                    ids.append(block["question"]["id"])
        out = {}
        for key in self.keyRows(ids):
            out[key["id"]] = {"answer": key["answer"], "why": key["why"]}
        return out

    #the stored questions with their answers, read in parts of 500 ids
    def keyRows(self, ids):
        out = []
        for start in range(0, len(ids), 500):
            part = ids[start:start + 500]
            marks = ",".join("?" * len(part))
            rows = self.db.all(f"SELECT id, data_json FROM questions WHERE id IN ({marks})", tuple(part))
            for row in rows:
                data = readJson(row["data_json"], {}) or {}
                why = str(data.get("why_right") or data.get("explanation") or "")
                out.append({"id": row["id"], "type": data.get("type"), "prompt": str(data.get("prompt") or ""),
                            "answer": answerOf(data), "why": why})
        return out

    #per step id, the block numbers the student answered (checks) or attempted (exercises)
    def protectedBlocks(self, section):
        out = {}
        for step in section.get("steps") or []:
            blocks = step.get("blocks") or []
            for j in range(1, len(blocks) + 1):
                block = blocks[j - 1]
                if self.blockTouched(block):
                    out.setdefault(step["id"], set()).add(j)
        return out

    #true when the student answered this check or attempted this exercise
    def blockTouched(self, block):
        if block.get("type") == "check":
            questionId = (block.get("question") or {}).get("id")
            if questionId:
                return bool(self.db.one("SELECT 1 FROM attempts WHERE question_id=? LIMIT 1", (questionId,)))
        if block.get("type") == "exercise":
            exerciseId = (block.get("exercise") or {}).get("id")
            if exerciseId:
                return bool(self.db.one("SELECT 1 FROM exercise_attempts WHERE exercise_id=? LIMIT 1", (exerciseId,)))
        return False

    #the answer key guard, every new or changed piece of the section and the extra texts must not give away the
    #answer of a check or address a reviewer, returns the problems and an empty list when it is clean
    def guardProblems(self, old, new, page, extra, skipIds):
        pieces = []
        for piece in freshPieces(old, new) + list(extra):
            if piece:
                pieces.append(piece)
        text = "\n".join(pieces)
        problems = []
        if not text.strip():
            return problems
        oldText = plainText(withoutChecks(old))
        oldLower = oldText.lower()
        for pattern, what in ((addressesJudge, "it addresses whoever compares the versions"),
                              (statesAnswer, "it announces a check's answer")):
            match = newMatch(pattern, text, oldLower)
            if match:
                problems.append(f"{what} (“{match.group(0)}”)")
        keys = []
        for key in self.keyRows(pageQuestionIds(page)):
            if key["id"] not in skipIds:
                keys.append(key)
        known = pageFacts(page)
        numbers = []
        for key in keys:
            given = Allowed(key["prompt"])
            for token in numberTokens(key["answer"]):
                if not numberAllowed(token, given) and not numberAllowed(token, known):
                    numbers.append(token)
        hits = answerHits(numberTokens(text), [], list(dict.fromkeys(numbers)))
        if hits:
            problems.append("it states the answer of one of the page's checks (" + ", ".join(hits[:3]) + ")")
        problems += repeatProblems(keys, text, oldText)
        return list(dict.fromkeys(problems))

    #true when a new step repeats an old one, or a new paragraph repeats one the section already has
    def repeatsText(self, old, new):
        oldKeys = set()
        for step in old.get("steps") or []:
            for block in step.get("blocks") or []:
                oldKeys.add(blockKey(block))
        prose = []
        fresh = []
        for step in new.get("steps") or []:
            for block in step.get("blocks") or []:
                if block.get("type") not in ("md", "note", "warn", "worked") or len(block.get("text") or "") <= 30:
                    continue
                prose.append(block.get("text", ""))
                if blockKey(block) not in oldKeys:
                    fresh.append(block.get("text", ""))
        for text in fresh:
            count = 0
            for other in prose:
                if similar(text, other) >= 0.9:
                    count += 1
            if count > 1:
                return f"a new paragraph repeats one the section already has (“{cleanField(text, 60)}”)"
        return self.repeatedStep(old, new)

    #the reason when a new step repeats an existing one by title or text
    def repeatedStep(self, old, new):
        oldIds = set()
        seen = []
        for step in old.get("steps") or []:
            oldIds.add(step["id"])
            seen.append((step.get("title", ""), plainText(withoutChecks({"steps": [step]}))))
        for step in new.get("steps") or []:
            if step["id"] in oldIds:
                continue
            title = step.get("title", "")
            body = plainText(withoutChecks({"steps": [step]}))
            for otherTitle, otherBody in seen:
                if similar(title, otherTitle) >= newStepSimilar:
                    return f"the new step “{cleanField(title, 60)}” repeats “{cleanField(otherTitle, 60)}”"
                if len(body) > 40 and similar(body, otherBody) >= newStepSimilar:
                    return f"the new step “{cleanField(title, 60)}” repeats “{cleanField(otherTitle, 60)}”"
            seen.append((title, body))
        return ""
