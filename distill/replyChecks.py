#deterministic checks of one model reply per role, the same ones keep teacher data and score the student
import ast
import json
import re

#rule 0: importing common puts the backend and bench folders on the import path
import common
from learnanything.ai.module_checks import checkSection
from learnanything.ai.module_checks import fixOutline
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.ai.module_drafts import unitOutlineSchema
from learnanything.ai.roles import docSummarySchema
from learnanything.core.schema import errorText
from learnanything.core.schema import validate
from learnanything.core.text import parseJson
from learnanything.core.text import stripThink
from learnanything.orchestrator.explain_check import checkReply
from learnanything.orchestrator.explain_check import deriveIdeas
from learnanything.orchestrator.explain_check import keyVerdict
from learnanything.orchestrator.explain_check import modelCheckSchema
from learnanything.orchestrator.explain_check import reconcile
from learnanything.orchestrator.explain_check import scoreIdeas

fenceMarks = ("<<<", ">>>")
badPhrases = ("as an ai", "language model", "i cannot help", "i can't help", "<think>")
sentenceSplit = re.compile(r"(?<=[.!?])\s+")
citePattern = re.compile(r"\[\d+\]")
tagPattern = re.compile(r"</?[a-zA-Z][^>]*>")
wordPattern = re.compile(r"[a-z]{4,}")
smallWords = set("this that with from have been were what when which their there about into your also".split())


#the json of a value on one line, the form of every training target
def compactJson(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


#true when python code compiles
def compiles(code):
    try:
        ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    return True


#the problems of the python code in the blocks of a section draft
def codeProblems(draft, lang):
    problems = []
    for step in draft["steps"]:
        for block in step["blocks"]:
            if block["type"] == "code" and (block["lang"] or lang) == "python" and block["code"].strip():
                if not compiles(block["code"]):
                    problems.append("a python code block does not compile")
            if block["type"] == "exercise":
                for name in ("starter", "solution"):
                    if block[name].strip() and lang == "python" and not compiles(block[name]):
                        problems.append(f"the exercise {name} does not compile")
    return problems


#the words of a text with four letters or more, without common small words
def contentWords(text):
    words = []
    for w in wordPattern.findall(text.lower()):
        if w not in smallWords:
            words.append(w)
    return words


#the share of the words of a text that appear in a source text
def shareIn(text, source):
    words = contentWords(text)
    if not words:
        return 0.0
    low = source.lower()
    hits = 0
    for w in words:
        if w in low:
            hits += 1
    return hits / len(words)


#problems every reply shares, empty text, echoed fence markers and chatty phrases
def commonProblems(text):
    problems = []
    if not text.strip():
        return ["empty reply"]
    low = text.lower()
    for mark in fenceMarks:
        if mark in text:
            problems.append("the reply echoes a data marker")
    for phrase in badPhrases:
        if phrase in low:
            problems.append(f"the reply contains {phrase}")
    return problems


#parse and validate a json reply against the schema, returns the parsed data, the clean data and the problems
def readJsonReply(text, schema):
    data, problem = parseJson(text)
    if problem:
        return None, None, [problem]
    clean, errors = validate(schema, data)
    if errors:
        return None, None, [errorText(errors)]
    return data, clean, []


#the problems of an outline reply
def outlineProblems(text, meta):
    data, clean, problems = readJsonReply(text, unitOutlineSchema)
    if problems:
        return problems, None
    kinds = []
    for s in data["sections"]:
        kinds.append(s.get("kind"))
    for need in ("cheatsheet", "quiz"):
        if need not in kinds:
            problems.append(f"the outline has no {need} section")
    if meta.get("lang") and "code" not in kinds:
        problems.append("the outline has no code section for a subject with code")
    headings = []
    for s in data["sections"]:
        head = s.get("heading", "").strip().lower()
        if head in headings:
            problems.append("two sections share a heading")
        headings.append(head)
    problems += fixOutline(clean, meta.get("lang", ""), meta.get("keys", []))
    if problems:
        return problems, None
    return [], compactJson(data)


#the clean outline of a reply that passes every check, None when it does not
def cleanOutline(text, meta):
    problems, target = outlineProblems(text, meta)
    if problems:
        return None
    data, clean, problems = readJsonReply(target, unitOutlineSchema)
    fixOutline(clean, meta.get("lang", ""), meta.get("keys", []))
    return clean


#the clean draft of a reply that passes every check, None when it does not
def cleanDraft(text, meta):
    problems, target = sectionProblems(text, meta)
    if problems:
        return None
    data, clean, problems = readJsonReply(target, sectionDraftSchema)
    return clean


#the problems of a section draft reply
def sectionProblems(text, meta):
    data, clean, problems = readJsonReply(text, sectionDraftSchema)
    if problems:
        return problems, None
    found = checkSection(clean, meta.get("kind", "teach"), meta.get("lang", ""))
    found += codeProblems(clean, meta.get("lang", ""))
    if meta.get("sourced") and "[p. " not in text:
        found.append("a section written from a source passage cites no [p. N]")
    if not clean["summary"].strip():
        found.append("the section has no summary")
    if found:
        return found, None
    return [], compactJson(data)


#the problems of an explanation check reply, it must agree with the intended quality and the key ideas
def explainProblems(text, meta):
    data, clean, problems = readJsonReply(text, modelCheckSchema)
    if problems:
        return problems, None
    problems = checkReply(clean)
    if problems:
        return problems, None
    verdict = clean["verdict"]
    found = []
    if verdict != meta["intended"]:
        found.append(f"the verdict {verdict} differs from the intended {meta['intended']}")
    if verdict == "correct" and (clean["wrong"] or clean["offtopic"]):
        found.append("a correct verdict must not name a wrong statement or be off topic")
    if verdict == "partly" and not clean["missing"]:
        found.append("a partly verdict must say what is missing")
    ideas = deriveIdeas(meta["title"], meta["stepText"])
    score = scoreIdeas(ideas, meta["explanation"])
    expected = keyVerdict(score)
    if score.total >= 2 and meta["intended"] == "correct" and expected == "not_yet":
        found.append("the explanation used too few key ideas to be a good example")
    if score.total >= 2 and meta["intended"] == "not yet" and expected == "correct":
        found.append("the explanation used the key ideas, so it is not a wrong example")
    unsure, why = reconcile(clean, score)
    if unsure:
        found.append("the verdict and the key ideas disagree: " + why)
    if found:
        return found, None
    data["verdict"] = clean["verdict"]
    return [], compactJson(data)


#the problems of a tutor answer, plain text
def tutorProblems(text, meta, limits):
    answer = stripThink(text).strip()
    problems = commonProblems(answer)
    words = len(answer.split())
    if words < limits[0] or words > limits[1]:
        problems.append(f"the answer has {words} words, allowed {limits[0]} to {limits[1]}")
    if tagPattern.search(answer):
        problems.append("the answer contains html")
    if answer.count("$") % 2 == 1:
        problems.append("the maths dollar signs are not paired")
    if "?" not in answer[-400:]:
        problems.append("the answer does not end with a question or next step")
    if citePattern.search(answer):
        problems.append("the answer cites a source that was not given")
    names = contentWords(meta.get("concept", ""))
    low = answer.lower()
    if names:
        hit = False
        for n in names:
            if n in low:
                hit = True
        if not hit:
            problems.append("the answer never mentions the concept")
    if meta.get("belief"):
        marks = ("not quite", "actually", "isn't", "not the same", "common", "careful", "mistake", "however",
                 "not exactly", "no,", "that is not", "tempting", "misconception")
        corrected = False
        for m in marks:
            if m in low:
                corrected = True
        if not corrected:
            problems.append("the answer does not correct the wrong belief of the student")
    if problems:
        return problems, None
    return [], answer


#the problems of a summary reply, it must be grounded in the source text
def summaryProblems(text, meta):
    data, clean, problems = readJsonReply(text, docSummarySchema)
    if problems:
        return problems, None
    source = meta.get("source", "")
    sentences = []
    for part in sentenceSplit.split(clean["summary"].strip()):
        if part.strip():
            sentences.append(part)
    if not 3 <= len(sentences) <= 5:
        problems.append(f"the summary has {len(sentences)} sentences, allowed 3 to 5")
    topics = clean["topics"]
    if not 2 <= len(topics) <= 12:
        problems.append("give 2 to 12 topics")
    for t in topics:
        if not t.strip() or len(t) > 60:
            problems.append("a topic is empty or too long")
            break
    if source and shareIn(" ".join(topics), source) < 0.5:
        problems.append("the topics do not come from the source")
    if source and shareIn(clean["summary"], source) < 0.4:
        problems.append("the summary does not stay with the source")
    if problems:
        return problems, None
    return [], compactJson(data)


#check one reply of a role, returns a list of problems and the text to train on, None when it fails
def checkReplyFor(role, text, meta, limits=(40, 320)):
    problems = commonProblems(text)
    if problems:
        return problems, None
    if role == "outline":
        return outlineProblems(text, meta)
    if role == "section":
        return sectionProblems(text, meta)
    if role == "explain":
        return explainProblems(text, meta)
    if role == "summary":
        return summaryProblems(text, meta)
    return tutorProblems(text, meta, limits)
