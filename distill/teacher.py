#the teacher models, a local ollama model for the real run and the apps own fake provider for tests
import asyncio

#rule 0: importing common puts the backend and bench folders on the import path
import common
import ollamaApi
import prompts
from learnanything.ai.providers import GenOptions
from learnanything.ai.fake.provider import FakeProvider


#a larger model served by the local ollama
class OllamaTeacher:

    def __init__(self, url, model, temperature, timeout=600):
        self.url = url
        self.model = model
        self.temperature = temperature
        self.timeout = timeout
        self.name = model

    #one reply as text, None when the call failed, schema is a json schema dict or None
    def ask(self, messages, schema, maxTokens):
        dicts = prompts.toDicts(messages)
        result = ollamaApi.chatStream(self.url, self.model, dicts, schema=schema, think=False, numPredict=maxTokens,
                                      temperature=self.temperature, timeout=self.timeout)
        if result["error"]:
            print(f"Teacher call failed: {result['error']}")
            return None
        return result["text"]


#canned replies for the plain text side calls of the fake teacher
passageReply = ("{name} is a core idea of this unit. In plain words, {name} describes how the quantities in the "
                "problem relate to each other. A small example: take the numbers 2, 4 and 6, so the total is 12 and "
                "the average is 4. Working through the example shows each step in turn. {name} is used whenever a "
                "problem asks how one value depends on another, and the same steps apply to larger data.")
learnerReplies = {
    "good": "I think {name} means the main idea of the step. It works because each part follows from the one "
            "before it, so the example with 2, 4 and 6 gives the same result every time.",
    "partly": "I think {name} is about the first part of the step, the example with 2, 4 and 6.",
    "not yet": "I think {name} always means the biggest number wins and it never changes.",
}


#the apps fake model runtime used as a teacher, it answers by schema title and needs no network
class FakeTeacher:

    def __init__(self):
        self.provider = FakeProvider()
        self.name = "fake-teacher"
        self.calls = 0

    #the reply of the fake runtime, side calls get a canned text
    def ask(self, messages, schema, maxTokens):
        self.calls += 1
        user = messages[-1].content
        if schema is None and "QUALITY:" in user:
            quality = user.split("QUALITY:")[1].split("\n")[0].strip()
            title = user.split("Step title:")[1].split("\n")[0].strip()
            return learnerReplies[quality].format(name=title.lower())
        if schema is None and user.startswith("Write a textbook passage"):
            name = user.split(" on ", 1)[1].split(" (")[0]
            return passageReply.format(name=name)
        opts = GenOptions(schema=schema, maxTokens=maxTokens)
        return asyncio.run(self.provider.chat("fake-tutor:8b", messages, opts))


#the teacher of a run, fake when asked for
def makeTeacher(config, fake):
    if fake:
        return FakeTeacher()
    spec = config["teacher"]
    return OllamaTeacher(spec["url"], spec["model"], spec["temperature"], spec.get("timeout", 600))
