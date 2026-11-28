#the router support the tutor needs, a model per call, sampling options and the stats of a stream
import json
import unittest

import httpx

from learnanything.ai.fake import FakeProvider
from learnanything.ai.providers import ChatMessage
from learnanything.ai.providers import OllamaProvider
from learnanything.ai.router import Router
from learnanything.tutor.models import chatModels


#a fake Ollama that streams two pieces and ends with the token counts
class CountingOllama:

    def __init__(self):
        self.seen = []

    def handle(self, request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [
                {"name": "qwen3.5:9b", "capabilities": ["completion"], "details": {"parameter_size": "9B"}},
                {"name": "gemma3:4b", "capabilities": ["completion", "vision"], "details": {}},
                {"name": "qwen3-embedding:0.6b", "capabilities": ["embedding"], "details": {}}]})
        body = json.loads(request.content)
        self.seen.append(body)
        if not body["stream"]:
            return httpx.Response(200, json={"message": {"content": "Hello"}})
        lines = [json.dumps({"message": {"content": "Hel"}, "done": False}),
                 json.dumps({"message": {"content": "lo"}, "done": False}),
                 json.dumps({"message": {"content": ""}, "done": True, "eval_count": 40,
                             "eval_duration": 2000000000, "prompt_eval_count": 12})]
        return httpx.Response(200, content="\n".join(lines).encode())


#join every piece of a stream
async def collect(stream):
    pieces = []
    async for piece in stream:
        pieces.append(piece)
    return "".join(pieces)


class TestRouterForTutor(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.server = CountingOllama()
        client = httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(self.server.handle))
        self.router = Router(OllamaProvider("http://ollama", client=client), {})
        await self.router.refresh()

    async def testModelOverrideSamplingAndStats(self):
        stats = {}
        sampling = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "repeat_penalty": 1.1, "num_predict": 300}
        messages = [ChatMessage("user", "hi")]
        text = await collect(self.router.streamText("teach", messages, model="gemma3:4b", sampling=sampling,
                                                    stats=stats))
        self.assertEqual(text, "Hello")
        body = self.server.seen[-1]
        self.assertEqual(body["model"], "gemma3:4b")
        self.assertEqual(body["options"]["top_p"], 0.8)
        self.assertEqual(body["options"]["top_k"], 20)
        self.assertEqual(body["options"]["repeat_penalty"], 1.1)
        self.assertEqual(body["options"]["num_predict"], 300)
        self.assertEqual(body["options"]["temperature"], 0.7)
        self.assertEqual(stats["model"], "gemma3:4b")
        self.assertEqual(stats["genTokens"], 40)
        self.assertEqual(stats["tokPerS"], 20.0)
        self.assertEqual(stats["promptCount"], 12)

    async def testUnknownModelAndWildSamplingAreIgnored(self):
        await self.router.askText("teach", [ChatMessage("user", "hi")], model="nope:1b",
                                  sampling={"top_k": 9999, "temperature": "hot", "num_predict": True})
        body = self.server.seen[-1]
        self.assertEqual(body["model"], "qwen3.5:9b")
        self.assertEqual(body["options"]["top_k"], 200)
        self.assertEqual(body["options"]["temperature"], 0.4)
        self.assertEqual(body["options"]["num_predict"], 2048)
        self.assertNotIn("top_p", body["options"])

    async def testChatModelsLeaveOutEmbeddings(self):
        names = []
        for info in chatModels(self.router):
            names.append(info.name)
        self.assertEqual(names, ["qwen3.5:9b", "gemma3:4b"])

    async def testFakeProviderStatsAreEstimated(self):
        router = Router(FakeProvider(), {})
        await router.refresh()
        stats = {}
        await collect(router.streamText("teach", [ChatMessage("user", "explain gradients")], stats=stats))
        self.assertEqual(stats["model"], router.modelFor("tutor"))
        self.assertGreater(stats["genTokens"], 1)
        self.assertGreater(stats["tokPerS"], 0)


if __name__ == "__main__":
    unittest.main()
