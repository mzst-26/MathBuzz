#builds the teacher prompts from the apps own prompt builders and the shorter student format of every role
import json
import random

#rule 0: importing common puts the backend and bench folders on the import path
import common
from learnanything.ai.fence import fence
from learnanything.ai.module_drafts import sectionDraftSchema
from learnanything.ai.module_drafts import unitOutlineSchema
from learnanything.ai.module_prompts import outlineMessages
from learnanything.ai.module_prompts import sectionMessages
from learnanything.ai.providers import ChatMessage
from learnanything.ai.roles import docSummarySchema
from learnanything.ai.roles import summaryMessages
from learnanything.ai.router import withHint
from learnanything.ai.tinyformat import hintStart
from learnanything.ai.tinyformat import studentMessages
from learnanything.core.schema import compact
from learnanything.modules.drafting import fencedPassages
from learnanything.orchestrator.explain_check import checkMessages
from learnanything.orchestrator.explain_check import modelCheckSchema
from learnanything.retrieval.search import Hit
from learnanything.tutor.prompts import systemPrompt

#the roles whose calls are json and the schema of each
jsonRoles = ["outline", "section", "explain", "summary"]
schemas = {"outline": unitOutlineSchema, "section": sectionDraftSchema, "explain": modelCheckSchema,
           "summary": docSummarySchema}

questionForms = ["Can you explain {c} simply? I am new to this.", "Why does {c} work the way it does?",
                 "Give me a small example with numbers for {c}.", "What is the most common mistake with {c}?",
                 "How would I use {c} in practice?"]
qualityWords = {
    "good": "Explain the main idea correctly in your own words with no errors, in 2-4 sentences.",
    "partly": "Explain one half of the idea correctly but leave out the most important point, in 2-3 sentences.",
    "not yet": "Explain it confidently but include one realistic misconception about it, in 2-3 sentences.",
}
verdictOf = {"good": "correct", "partly": "partly", "not yet": "not yet"}


#chat messages as plain dicts
def toDicts(messages):
    out = []
    for m in messages:
        out.append({"role": m.role, "content": m.content})
    return out


#the schema of a role as the router sends it to a model
def jsonSchemaOf(role):
    return compact(schemas[role])


#the messages of a json call exactly as the router builds them, with the schema hint added
def teacherJson(messages, role):
    hint = hintStart + "\n" + json.dumps(jsonSchemaOf(role))
    return withHint(messages, hint)


#one planned call of the teacher
def makeJob(role, jobId, messages, meta):
    schema = None
    if role in jsonRoles:
        schema = jsonSchemaOf(role)
        messages = teacherJson(messages, role)
    return {"id": jobId, "role": role, "messages": messages, "schema": schema, "meta": meta}


#the call that writes the outline of a unit
def outlineJob(topic, jobId):
    messages = outlineMessages(topic["module"], topic["unit"], topic["concepts"], "", "", topic["lang"])
    keys = []
    for c in topic["concepts"]:
        keys.append(c["key"])
    meta = {"topic": topic["index"], "lang": topic["lang"], "keys": keys}
    return makeJob("outline", jobId, messages, meta)


#the passage of a source as the app puts it in a section prompt
def passageText(topic, text):
    hit = Hit("c1", "d1", topic["unit"]["title"].lower().replace(" ", "-") + ".pdf", topic["unit"]["title"], 3, 3,
              text, 1.0)
    return fencedPassages([hit])


#the call that writes one section of an outline, passage is the source text or empty
def sectionJob(topic, outline, index, passage, jobId):
    sections = outline["sections"]
    s = sections[index]
    mine = []
    for c in topic["concepts"]:
        if c["key"] in s.get("concepts", []):
            mine.append(c)
    if not mine:
        mine = topic["concepts"][:2]
    earlier = []
    for x in sections[:index]:
        earlier.append({"heading": x["heading"], "summary": "", "written": False})
    later = []
    for x in sections[index + 1:]:
        if x["kind"] in ("teach", "toolkit", "code", "connections"):
            later.append(x["heading"])
    passages = ""
    if passage:
        passages = passageText(topic, passage)
    messages = sectionMessages(topic["module"], topic["unit"], outline, s, mine, passages, earlier, index, "",
                               topic["lang"], later=later, previousUnit="")
    keys = []
    for c in topic["concepts"]:
        keys.append(c["key"])
    meta = {"topic": topic["index"], "kind": s["kind"], "lang": topic["lang"], "keys": keys,
            "sourced": bool(passage)}
    return makeJob("section", jobId, messages, meta)


#the plain text call that plays a student explaining a step in one of three qualities
def learnerCall(stepTitle, stepText, quality):
    system = ("You play a first year student who explains a study step in your own words, in the first person, "
              "plain sentences, no headings. " + qualityWords[quality])
    user = f"QUALITY:{quality}\nStep title: {stepTitle}\nStep text:\n{stepText[:1800]}\n\nWrite your explanation."
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the plain text call that writes a short textbook passage for a topic
def passageCall(topic):
    names = []
    for c in topic["concepts"]:
        names.append(c["name"])
    system = ("You write short, accurate textbook passages for first year students. Plain text, no markdown "
              "headings, no lists, UK English.")
    user = (f"Write a textbook passage of 150 to 220 words on {topic['unit']['title']} ({topic['subject']}). "
            f"Cover these ideas: {', '.join(names)}. Include one small worked example with numbers.")
    return [ChatMessage("system", system), ChatMessage("user", user)]


#the call that checks one explanation of one step
def explainJob(topic, stepTitle, stepText, explanation, quality, jobId):
    messages = checkMessages(stepTitle, stepText, explanation)
    meta = {"topic": topic["index"], "title": stepTitle, "stepText": stepText, "explanation": explanation,
            "intended": verdictOf[quality]}
    return makeJob("explain", jobId, messages, meta)


#the call that summarises a passage as if it were an uploaded file
def summaryJob(topic, passage, jobId):
    filename = topic["unit"]["title"].lower().replace(" ", "-") + ".pdf"
    messages = summaryMessages(filename, passage)
    meta = {"topic": topic["index"], "source": passage}
    return makeJob("summary", jobId, messages, meta)


#one student question about a topic, with the wrong belief of a concept when the form asks for it
def tutorQuestion(topic, rng):
    concept = rng.choice(topic["concepts"])
    belief = ""
    if concept["misconceptions"] and rng.random() < 0.4:
        belief = concept["misconceptions"][0]
        return f"I think {belief[0].lower() + belief[1:]}. Is that right?", concept, belief
    if len(topic["concepts"]) > 1 and rng.random() < 0.2:
        other = rng.choice(topic["concepts"])
        if other["key"] != concept["key"]:
            return f"What is the difference between {concept['name']} and {other['name']}?", concept, belief
    if rng.random() < 0.15:
        return f"Quiz me on {topic['unit']['title']}.", concept, belief
    return rng.choice(questionForms).format(c=concept["name"]), concept, belief


#the call that answers one student question in a tutoring mode
def tutorJob(topic, jobId, seed):
    rng = random.Random(seed)
    question, concept, belief = tutorQuestion(topic, rng)
    mode = rng.choice(["guide", "explain", "quiz"])
    level = rng.choice(["beginner", "beginner", "intermediate"])
    profile = {"goal": topic["module"]["goal"], "level": level}
    state = f"Working on {topic['unit']['title']}. Shaky on: {concept['name']}."
    system = systemPrompt(profile, state, mode)
    wrapped = fence(question, "STUDENT")[0]
    messages = [ChatMessage("system", system), ChatMessage("user", f"Student:\n{wrapped}")]
    meta = {"topic": topic["index"], "concept": concept["name"], "belief": belief, "mode": mode,
            "question": question}
    return makeJob("tutor", jobId, messages, meta)
