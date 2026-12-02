#the messages of each micro task, short and strict, with one worked example from another topic as an earlier turn
import json

from ..fence import fence
from ..fence import untrustedRule
from ..providers import ChatMessage

systemText = ("You help write one small part of a lesson for a student. Do exactly the task asked and reply with "
              "one JSON object only. Plain words, UK English, no padding. Facts come only from the sources given; "
              "when they say nothing, stay general and do not invent numbers, names or quotes. ")
levelText = {"simple": "start from plain words and one small everyday example",
             "building": "build on the simple idea with a little more detail",
             "harder": "state the full idea carefully and say where it breaks"}
letters = "ABCD"


#the sources as a fenced block, or a line that says there are none
def groundBlock(ground):
    if not ground.strip():
        return "Sources: none, so teach only what is generally true and say nothing exact."
    return "Sources:\n" + fence(ground, "SOURCES")[0]


#the user message of one micro task, facts is a dict with the fields that task reads
def request(task, f):
    if task == "text":
        return (f"Task: write the explanation of one step.\nLesson point: {f['heading']}\nStep: {f['stepTitle']} "
                f"({levelText.get(f.get('level'), levelText['building'])})\nAbout: {f['concepts']}\n"
                f"{groundBlock(f['ground'])}\nWrite about {f.get('words', 80)} words. Put a source label such as "
                f"[p. 4] after a sentence only when it comes from a source that carries that label.\n"
                f"Reply as {{\"text\": \"...\"}}.")
    if task == "title":
        return (f"Task: name one step.\nLesson point: {f['heading']}\nAbout: {f['concepts']}\nStep number: "
                f"{f.get('number', 1)}\nGive a short title that says what the step shows, no step number. "
                f"Reply as {{\"title\": \"...\"}}.")
    if task == "ideas":
        return (f"Task: list the key ideas.\nExplanation:\n{fence(f['text'], 'TEXT')[0]}\nGive 2 to 5 short phrases "
                f"a correct answer about this explanation must mention. Reply as {{\"key_ideas\": [\"...\"]}}.")
    if task == "question":
        return (f"Task: write one multiple choice question.\nExplanation:\n{fence(f['text'], 'TEXT')[0]}\n"
                f"Ask about the main idea only. Give the question, the one correct answer as a short phrase in words "
                f"(never a bare number) and one sentence on why it is right. Reply as {{\"prompt\": \"...\", "
                f"\"correct\": \"...\", \"why_right\": \"...\"}}.")
    if task == "wrong":
        return (f"Task: write wrong answers.\nQuestion: {f['prompt']}\nCorrect answer: {f['correct']}\n"
                f"Give 3 wrong answers a learner with a real misunderstanding would pick, each about as long as the "
                f"correct one, and for each one a sentence on why it is wrong. Reply as {{\"wrong\": [3 texts], "
                f"\"wrong_why\": [3 texts]}}.")
    if task == "pick":
        lines = []
        for i in range(len(f["options"])):
            lines.append(f"{letters[i]}) {f['options'][i]}")
        return (f"Task: answer the question using the explanation.\nExplanation:\n{fence(f['text'], 'TEXT')[0]}\n"
                f"Question: {f['prompt']}\n" + "\n".join(lines) + "\nReply as {\"choice\": \"A\"} with the letter of "
                "the one best answer.")
    if task == "worked":
        return (f"Task: write a worked example with numbers.\nStep: {f['stepTitle']}\nAbout: {f['concepts']}\n"
                f"{groundBlock(f['ground'])}\nUse numbers from the sources when they give some. 'expr' is one plain "
                f"arithmetic expression (numbers and + - * / ^ ( ) only) that computes the answer. 'text' walks "
                f"through the same calculation in a sentence or two with the same numbers. Reply as "
                f"{{\"text\": \"...\", \"expr\": \"...\"}}.")
    if task == "summary":
        return (f"Task: summarise a section in one sentence.\nSteps:\n{fence(f['text'], 'STEPS')[0]}\n"
                f"Reply as {{\"summary\": \"...\"}}.")
    if task == "cover":
        return (f"Task: judge a learner's answer.\nIdea: {f['idea']}\nLearner's answer:\n"
                f"{fence(f['text'], 'LEARNER')[0]}\nDoes the answer say this idea, in any words? Reply as "
                f"{{\"covered\": \"yes\"}} or {{\"covered\": \"no\"}}.")
    raise ValueError(f"unknown micro task {task}")


#the facts of an example topic as the request of a task reads them
def exampleFacts(ex):
    options = [ex["wrong"]["wrong"][0], ex["question"]["correct"], ex["wrong"]["wrong"][1], ex["wrong"]["wrong"][2]]
    return {"heading": ex["heading"], "stepTitle": ex["stepTitle"], "level": ex["level"], "concepts": ex["concepts"],
            "ground": ex["ground"], "text": ex["text"], "words": 60, "number": 1, "prompt": ex["question"]["prompt"],
            "correct": ex["question"]["correct"], "options": options, "idea": ex["ideas"][0]}


#the example answer of a task
def exampleAnswer(task, ex):
    answers = {"text": {"text": ex["text"]}, "title": {"title": ex["title"]}, "ideas": {"key_ideas": ex["ideas"]},
               "question": ex["question"], "wrong": ex["wrong"], "worked": ex["worked"],
               "summary": {"summary": ex["summary"]}, "pick": {"choice": "B"}, "cover": {"covered": "yes"}}
    return json.dumps(answers[task])


#system, one worked example turn from another topic, then the real request
def microMessages(task, facts, ex):
    system = systemText + untrustedRule
    rule = facts.get("rule", "")
    if rule:
        system += " " + rule
    shown = exampleFacts(ex)
    return [ChatMessage("system", system), ChatMessage("user", request(task, shown)),
            ChatMessage("assistant", exampleAnswer(task, ex)), ChatMessage("user", request(task, facts))]
