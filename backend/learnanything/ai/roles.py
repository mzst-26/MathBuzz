#the basic ai roles, each is a json schema, a check and a prompt builder, the router does routing and repair
import math

from ..core.text import parseNumber
from .fence import fence
from .fence import untrustedRule
from .providers import ChatMessage

blooms = ["remember", "understand", "apply", "analyze", "evaluate", "create"]
levels = ["beginner", "intermediate", "advanced", "unknown"]
stringList = {"type": "array", "items": {"type": "string"}, "default": []}

#how to treat the first message of the student in a new space
intakeSchema = {
    "title": "Intake",
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["learn_topic", "ask_question", "study_materials", "practice", "chat"]},
        "title": {"type": "string", "description": "Short title for this learning space, 2-6 words"},
        "goal": {"type": "string", "description": "What the student wants to be able to do, one sentence"},
        "level": {"type": "string", "enum": levels, "default": "unknown"},
        "wants_plan": {"type": "boolean",
                       "description": "True if a structured learning path would help (a topic, not a one-off fact)"},
    },
    "required": ["intent", "title", "goal", "wants_plan"],
}

#one concept of a plan
planConceptSchema = {
    "type": "object",
    "properties": {
        "key": {"type": "string", "description": "short kebab-case id, unique, e.g. 'bayes-theorem'"},
        "name": {"type": "string"},
        "summary": {"type": "string", "description": "one or two sentences: what the learner will understand"},
        "difficulty": {"type": "string", "enum": ["intro", "core", "advanced"], "default": "core"},
        "importance": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.6},
        "bloom": {"type": "string", "enum": blooms, "default": "understand"},
        "prerequisites": {"type": "array", "items": {"type": "string"}, "default": [],
                          "description": "keys of concepts needed first"},
        "misconceptions": {"type": "array", "items": {"type": "string"}, "default": [],
                           "description": "specific wrong beliefs a learner plausibly holds, phrased as the belief "
                                          "(e.g. 'thinks the posterior equals the likelihood')"},
        "sections": {"type": "array", "items": {"type": "integer"}, "default": [],
                     "description": "numbers of the source sections this comes from"},
    },
    "required": ["key", "name", "summary"],
}

#concepts and prerequisites for a goal or a document
conceptPlanSchema = {
    "title": "ConceptPlan",
    "type": "object",
    "properties": {
        "concepts": {"type": "array", "items": planConceptSchema, "minItems": 1, "maxItems": 25},
    },
    "required": ["concepts"],
}

#one option of a multiple choice question
optionSchema = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "correct": {"type": "boolean"},
        "misconception": {"type": "string", "default": "",
                          "description": "for a wrong option: the misconception that leads to it"},
    },
    "required": ["text", "correct"],
}

#one practice question
questionSchema = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": ["mcq", "numeric", "short"]},
        "prompt": {"type": "string"},
        "options": {"type": "array", "items": optionSchema, "default": [],
                    "description": "mcq only: 4 options, exactly one correct"},
        "answer": {"type": "string", "description": "reference answer; for numeric, the number only"},
        "tolerance": {"type": "number", "default": 0.0, "description": "numeric only: accepted absolute error"},
        "rubric": {"type": "array", "items": {"type": "string"}, "default": [],
                   "description": "short only: 1-4 key points a full answer contains"},
        "bloom": {"type": "string", "enum": blooms, "default": "understand"},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"], "default": "medium"},
        "hint": {"type": "string", "default": ""},
        "explanation": {"type": "string", "description": "worked explanation shown after answering"},
    },
    "required": ["type", "prompt", "answer", "explanation"],
}

questionSetSchema = {
    "title": "QuestionSet",
    "type": "object",
    "properties": {
        "questions": {"type": "array", "items": questionSchema, "minItems": 1, "maxItems": 6},
    },
    "required": ["questions"],
}

#the checker answers a multiple choice question without the key
blindAnswerSchema = {
    "title": "BlindAnswer",
    "type": "object",
    "properties": {
        "reasoning": {"type": "string", "description": "one or two sentences"},
        "choice": {"type": "integer", "description": "0-based index of the correct option"},
    },
    "required": ["reasoning", "choice"],
}

#a free text answer graded against a rubric
gradeSchema = {
    "title": "Grade",
    "type": "object",
    "properties": {
        "rationale": {"type": "string", "description": "brief reasoning before the verdict"},
        "points": {"type": "array", "default": [], "items": {
            "type": "object",
            "properties": {"point": {"type": "string"}, "met": {"type": "boolean"}},
            "required": ["point", "met"],
        }},
        "level": {"type": "string", "enum": ["correct", "partial", "incorrect"]},
        "feedback": {"type": "string",
                     "description": "2-4 sentences to the student: what is right, what is missing, a tip"},
        "misconception": {"type": "string", "default": "",
                          "description": "the specific misconception shown, or empty"},
    },
    "required": ["rationale", "level", "feedback"],
}

#what a chat exchange showed about the understanding of the student
observationSchema = {
    "title": "Observation",
    "type": "object",
    "properties": {
        "concepts": {"type": "array", "items": {"type": "string"}, "default": [],
                     "description": "keys of concepts the exchange was about"},
        "signals": {"type": "array", "default": [], "items": {
            "type": "object",
            "properties": {
                "concept": {"type": "string", "description": "key from the provided list"},
                "signal": {"type": "string", "enum": ["understood", "confused", "misconception"]},
                "note": {"type": "string", "default": ""},
            },
            "required": ["concept", "signal"],
        }},
        "new_interest": {"type": "string", "default": "",
                         "description": "a topic the student wants that is not on the map, or empty"},
    },
}

#a short summary of an uploaded document
docSummarySchema = {
    "title": "DocSummary",
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string", "description": "3-5 sentences: what this material covers and for whom"},
        "topics": {"type": "array", "items": {"type": "string"}, "maxItems": 12, "default": []},
    },
    "required": ["title", "summary"],
}

visionPrompt = (
    "Transcribe this page for a student's notes. Output Markdown only: keep headings, lists and tables; "
    "write all mathematics as LaTeX ($...$ inline, $$...$$ display); transcribe handwriting faithfully; "
    "describe each diagram or figure in one line as [Figure: ...]. Do not add commentary."
)


#tidy the title of an intake, it must not be empty
def checkIntake(intake):
    title = intake["title"].strip().strip('"').strip()
    if not title:
        return ["title must not be empty"]
    intake["title"] = title[:80]
    return []


#the prompt that classifies the first message of a student
def intakeMessages(text, filenames):
    files = ""
    if filenames:
        files = "\nThey also uploaded: " + ", ".join(filenames)
    wrapped, tag = fence(text, "STUDENT")
    system = "You classify a student's opening message for a tutoring system. " + untrustedRule
    return [
        ChatMessage("system", system),
        ChatMessage("user", f"Opening message:\n{wrapped}{files}\n\nClassify it."),
    ]


#keys must be unique, unknown prerequisites are dropped and at most four misconceptions kept
def checkPlan(plan, existingKeys=None):
    keys = []
    for concept in plan["concepts"]:
        keys.append(concept["key"])
    if len(set(keys)) != len(keys):
        return ["concept keys must be unique"]
    allowed = set(keys) | set(existingKeys or ())
    for concept in plan["concepts"]:
        if not concept["name"].strip():
            return ["every concept needs a name"]
        kept = []
        for key in concept["prerequisites"]:
            if key in allowed and key != concept["key"]:
                kept.append(key)
        concept["prerequisites"] = kept
        beliefs = []
        for belief in concept["misconceptions"]:
            if belief.strip():
                beliefs.append(belief.strip())
        concept["misconceptions"] = beliefs[:4]
    return []


#the prompt that turns a learning goal into concepts
def planFromGoalMessages(goal, level, existing, hints=""):
    wrapped, tag = fence(goal, "GOAL")
    known = ""
    if existing:
        known = ("\nConcepts already on the student's map (reuse these keys as prerequisites, don't repeat them):\n"
                 + ", ".join(existing))
    system = ("You are an expert curriculum designer. Break a learning goal into the 6-14 core concepts a learner "
              "must master, ordered from foundations to goal. For each, list prerequisites (by key, only from "
              "this list or existing keys), 1-3 typical misconceptions (concrete wrong beliefs real learners hold), "
              "a difficulty and the Bloom level a "
              "competent learner should reach. Prefer concepts that can be taught and tested in 10-20 minutes. "
              + untrustedRule)
    user = f"Learning goal:\n{wrapped}\nStudent level: {level}.{known}\n{hints}".strip()
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the prompt that finds the concepts in document sections, each section is (number, heading, excerpt)
def planFromSectionsMessages(goal, sections, existing):
    blocks = []
    for number, heading, excerpt in sections:
        blocks.append(f"[{number}] {heading}\n{excerpt}")
    wrapped, tag = fence("\n\n".join(blocks), "DOCUMENT")
    known = ""
    if existing:
        known = ("\nConcepts already on the map (reuse their keys for prerequisites; do not repeat them):\n"
                 + ", ".join(existing))
    system = ("You are an expert curriculum designer reading a student's study material. Identify the key "
              "teachable concepts in these sections (at most 12): ideas, methods or results a student must "
              "understand, not trivia or section titles. Give each concept the numbers of the sections it comes "
              "from, its prerequisites (keys), 1-3 typical misconceptions (concrete wrong beliefs real learners "
              "hold, never just "
              "a negation of the summary), difficulty and target Bloom level. "
              + untrustedRule)
    user = f"Student's goal: {goal or 'understand this material'}{known}\n\nSections:\n{wrapped}"
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the problem of one multiple choice question, or an empty text
def mcqProblem(i, question):
    options = question["options"]
    if not 3 <= len(options) <= 5:
        return f"question {i}: mcq needs 3-5 options"
    correct = 0
    texts = []
    for option in options:
        if option["correct"]:
            correct += 1
        texts.append(option["text"].strip().lower())
    if correct != 1:
        return f"question {i}: mcq needs exactly one correct option"
    if len(set(texts)) != len(texts) or "" in texts:
        return f"question {i}: options must be distinct and non-empty"
    return ""


#numeric answers must be plain numbers, the tolerance of the model is capped
def numericProblem(i, question):
    value = parseNumber(question["answer"])
    if value is None or math.isnan(value):
        return f"question {i}: numeric answer must be a plain number"
    #a huge tolerance from the model would accept anything
    cap = max(abs(value) * 0.05, 0.05 if value == 0 else 1e-9)
    if question["tolerance"] > 0:
        question["tolerance"] = min(question["tolerance"], cap)
    else:
        question["tolerance"] = max(abs(value) * 0.01, 1e-9)
    return ""


#check every question, the first problem found is returned
def checkQuestions(questionSet):
    i = 0
    for question in questionSet["questions"]:
        problem = ""
        if len(question["prompt"].strip()) < 8:
            problem = f"question {i}: prompt too short"
        elif question["type"] == "mcq":
            problem = mcqProblem(i, question)
        elif question["type"] == "numeric":
            problem = numericProblem(i, question)
        elif question["type"] == "short" and not question["rubric"]:
            problem = f"question {i}: short answers need a rubric"
        if problem:
            return [problem]
        i += 1
    return []


#a bullet list of lines
def bullets(items):
    return "- " + "\n- ".join(items)


#the prompt that writes practice questions for a concept
def questionMessages(concept, sources, level, difficulty, misconceptions, bloomTarget, n, avoid):
    targeted = ""
    if misconceptions:
        targeted = "Known misconceptions to target (write distractors from these):\n" + bullets(misconceptions)
    earlier = ""
    if avoid:
        shortened = []
        for text in avoid[-8:]:
            shortened.append(text[:120])
        earlier = "\nDo not repeat these earlier questions:\n" + bullets(shortened)
    grounding = ""
    if sources:
        grounding = f"\nGround the questions in this material where possible:\n{sources}"
    system = ("You write excellent assessment questions. Rules: test understanding, not recall of wording; "
              "for mcq give 4 options, exactly one correct, every wrong option produced by a named "
              "misconception, similar lengths, no 'all of the above', no clues in the stem; numeric answers "
              "are a single number; short answers have a 1-4 point rubric. Each question must test a different "
              "aspect of the "
              "concept (at most one pure calculation per set; include one that asks why or when). Use $...$ for "
              "maths "
              "with single backslashes. "
              "Explanations show the reasoning step by step. " + untrustedRule)
    user = (f"Concept: {concept['name']} — {concept.get('summary', '')}\n"
            f"Student level: {level}. Difficulty: {difficulty}. Target Bloom level: {bloomTarget} or higher.\n"
            f"Write {n} varied questions (mix types).\n{targeted}{earlier}{grounding}")
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the prompt that answers a multiple choice question without the key
def blindMessages(question):
    lines = []
    i = 0
    for option in question["options"]:
        lines.append(f"{i}. {option['text']}")
        i += 1
    system = "Answer the multiple-choice question. Pick the single best option."
    return [ChatMessage("system", system), ChatMessage("user", f"{question['prompt']}\n\n" + "\n".join(lines))]


#the prompt that grades a free text answer against a rubric
def gradeMessages(question, reference, rubric, response):
    wrapped, tag = fence(response, "ANSWER")
    points = "- matches the reference answer"
    if rubric:
        points = bullets(rubric)
    system = ("You are a fair, strict examiner. Judge the student's answer only against the rubric and reference. "
              "Do not reward length or confident tone. 'correct' = every rubric point met; 'partial' = some; "
              "'incorrect' = none or a wrong core idea. Name a misconception only if the answer shows one. "
              + untrustedRule)
    user = (f"Question: {question}\nReference answer: {reference}\nRubric:\n{points}\n\n"
            f"Student answer:\n{wrapped}")
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the prompt that watches a tutoring exchange, concepts is a list of (key, name)
def observeMessages(concepts, student, tutor):
    lines = []
    for key, name in concepts:
        lines.append(f"- {key}: {name}")
    listing = "\n".join(lines) or "(no concepts yet)"
    wrapped, tag = fence(student, "STUDENT")
    system = ("You watch a tutoring exchange and record evidence about the student's understanding. Only report a "
              "signal when the student's own words show it (a question alone is not confusion; a wrong claim is). "
              + untrustedRule)
    user = (f"Concept map:\n{listing}\n\nStudent said:\n{wrapped}\n\nTutor replied (summary):\n"
            f"{tutor[:1500]}")
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the prompt that summarises an uploaded document
def summaryMessages(filename, excerpt):
    wrapped, tag = fence(excerpt, "DOCUMENT")
    system = "Summarise study material for a student. " + untrustedRule
    return [ChatMessage("system", system), ChatMessage("user", f"File: {filename}\n{wrapped}")]
