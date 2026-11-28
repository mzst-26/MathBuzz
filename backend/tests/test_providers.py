#wire level tests for the Ollama and OpenAI style adapters against mocked http servers
import asyncio
import json
import unittest
import unittest.mock

import httpx

from learnanything.ai.providers import AIError
from learnanything.ai.providers import ChatMessage
from learnanything.ai.providers import GenOptions
from learnanything.ai.providers import OllamaProvider
from learnanything.ai.providers import OpenAICompatProvider


#a fake Ollama server that records each json body it gets
class OllamaServer:

    def __init__(self):
        self.seen = []

    def handle(self, request):
        path = request.url.path
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [
                {"name": "qwen3.5:9b", "size": 1, "capabilities": ["completion", "vision", "thinking"],
                 "details": {"parameter_size": "9B"}},
                {"name": "qwen2.5:7b", "size": 1, "capabilities": ["completion"],
                 "details": {"parameter_size": "7.6B"}},
                {"name": "nomic-embed-text:latest", "size": 1, "details": {"parameter_size": "137M"}}]})
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["embedding"]})
        body = json.loads(request.content)
        self.seen.append(body)
        if path == "/api/embed":
            vectors = []
            for item in body["input"]:
                vectors.append([0.1, 0.2])
            return httpx.Response(200, json={"embeddings": vectors})
        if path == "/api/chat" and body["stream"]:
            lines = []
            for piece in ["Hel", "lo"]:
                lines.append(json.dumps({"message": {"content": piece}, "done": False}))
            lines.append(json.dumps({"message": {"content": ""}, "done": True}))
            return httpx.Response(200, content="\n".join(lines).encode())
        if path == "/api/chat":
            return httpx.Response(200, json={"message": {"content": '{"ok": true}'}})
        return httpx.Response(404, text="not found")


#a fake OpenAI style server
class OpenAIServer:

    def __init__(self):
        self.seen = []

    def handle(self, request):
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "qwen2.5-vl-7b"}, {"id": "text-embedding-nomic"}]})
        body = json.loads(request.content)
        self.seen.append(body)
        if request.url.path.endswith("/embeddings"):
            data = [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]
            return httpx.Response(200, json={"data": data})
        if body.get("stream"):
            events = ""
            for piece in ["a", "b"]:
                events += f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n\n"
            return httpx.Response(200, content=(events + "data: [DONE]\n\n").encode())
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})


#a transport that always fails to connect
def refuse(request):
    raise httpx.ConnectError("refused")


#a transport that answers html instead of json
def htmlPage(request):
    return httpx.Response(200, text="<html>hi</html>")


#join every piece of a stream
async def collect(stream):
    pieces = []
    async for piece in stream:
        pieces.append(piece)
    return "".join(pieces)


class TestOllama(unittest.IsolatedAsyncioTestCase):

    #the schema, context size and think flag are sent, think only to models that can think
    #hardware options (GPU offload, threads) depend on this machine, so they are switched off here
    @unittest.mock.patch("learnanything.ai.providers.computeOptions", return_value={})
    async def testSendsSchemaContextAndThinkOnlyWhenSupported(self, _hw):
        server = OllamaServer()
        client = httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(server.handle))
        provider = OllamaProvider("http://ollama", client=client)
        models = {}
        for model in await provider.listModels():
            models[model.name] = model
        self.assertIn("embedding", models["nomic-embed-text:latest"].capabilities)
        self.assertEqual(models["qwen2.5:7b"].parameterSize, "7.6B")
        self.assertEqual(models["qwen2.5:7b"].parameterSize, "7.6B")
        schema = {"title": "X", "type": "object"}
        options = GenOptions(schema=schema, numCtx=8192, maxTokens=99, think=False)
        out = await provider.chat("qwen3.5:9b", [ChatMessage("user", "hi", images=[b"\x89PNG"])], options)
        self.assertEqual(out, '{"ok": true}')
        body = server.seen[-1]
        self.assertEqual(body["format"], schema)
        self.assertIs(body["think"], False)
        self.assertEqual(body["options"], {"temperature": 0.3, "num_ctx": 8192, "num_predict": 99})
        self.assertEqual(body["messages"][0]["images"], ["iVBORw=="])
        await provider.chat("qwen2.5:7b", [ChatMessage("user", "hi")], GenOptions(think=False))
        self.assertNotIn("think", server.seen[-1])
        text = await collect(provider.stream("qwen2.5:7b", [ChatMessage("user", "hi")], GenOptions()))
        self.assertEqual(text, "Hello")
        self.assertEqual(await provider.embed("nomic-embed-text:latest", ["a", "b"]), [[0.1, 0.2], [0.1, 0.2]])

    #an unreachable runtime is an AIError that says so
    async def testReportsUnreachableRuntime(self):
        client = httpx.AsyncClient(base_url="http://ollama", transport=httpx.MockTransport(refuse))
        provider = OllamaProvider("http://ollama", client=client)
        with self.assertRaisesRegex(AIError, "Cannot reach Ollama"):
            await provider.listModels()


class TestOpenAI(unittest.IsolatedAsyncioTestCase):

    #structured output uses response_format and streams are read from server sent events
    async def testUsesResponseFormatAndParsesSse(self):
        server = OpenAIServer()
        client = httpx.AsyncClient(base_url="http://lms/v1", transport=httpx.MockTransport(server.handle))
        provider = OpenAICompatProvider("http://lms/v1", client=client)
        caps = {}
        for model in await provider.listModels():
            caps[model.name] = model.capabilities
        self.assertIn("vision", caps["qwen2.5-vl-7b"])
        self.assertIn("embedding", caps["text-embedding-nomic"])
        await provider.chat("m", [ChatMessage("user", "x")], GenOptions(schema={"title": "Grade", "type": "object"}))
        self.assertEqual(server.seen[-1]["response_format"]["type"], "json_schema")
        text = await collect(provider.stream("m", [ChatMessage("user", "x")], GenOptions()))
        self.assertEqual(text, "ab")
        self.assertEqual(await provider.embed("e", ["x", "y"]), [[1.0], [2.0]])


class TestGarbage(unittest.TestCase):

    #a model list that is not json is an AIError
    def testModelListGarbageIsAnAIError(self):
        client = httpx.AsyncClient(base_url="http://o", transport=httpx.MockTransport(htmlPage))
        provider = OllamaProvider("http://o", client=client)
        with self.assertRaises(AIError):
            asyncio.run(provider.listModels())


if __name__ == "__main__":
    unittest.main()
