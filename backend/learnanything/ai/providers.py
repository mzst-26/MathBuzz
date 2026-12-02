#model runtimes behind one small interface, Ollama and any server with the OpenAI api, the fake one is in ai/fake
import base64
import json

import httpx


timeouts = httpx.Timeout(connect=5.0, read=600.0, write=60.0, pool=10.0)
#name parts that mean an OpenAI style model can read images
visionHints = ("vl", "vision", "gemma-3", "gemma3", "gemma4", "llava", "pixtral")


#the model runtime failed, it was unreachable, a model was missing or the reply was broken
#rule 0: providers raise this so the router can try the next model, see docs/CONVERSION_GUIDE.md
class AIError(RuntimeError):
    pass


#one chat message, role is system, user or assistant
class ChatMessage:

    def __init__(self, role, content, images=None):
        self.role = role
        self.content = content
        if images is None:
            images = []
        self.images = images

    def __eq__(self, other):
        if not isinstance(other, ChatMessage):
            return False
        return (self.role, self.content, self.images) == (other.role, other.content, other.images)

    def __repr__(self):
        return f"ChatMessage({self.role!r}, {self.content[:40]!r})"


#one installed model and what it can do (completion, vision, embedding, thinking, tools)
class ModelInfo:

    def __init__(self, name, capabilities, sizeBytes=0, parameterSize="", contextLength=0):
        self.name = name
        self.capabilities = capabilities
        self.sizeBytes = sizeBytes
        self.parameterSize = parameterSize
        self.contextLength = contextLength


#options for one model call, think None means the model default, schema is a json schema for the reply
class GenOptions:

    def __init__(self, temperature=0.3, maxTokens=2048, numCtx=8192, think=None, schema=None, topP=None, topK=None,
                 repeatPenalty=None, stats=None):
        self.temperature = temperature
        self.maxTokens = maxTokens
        self.numCtx = numCtx
        self.think = think
        self.schema = schema
        #extra sampling options, None leaves the model default
        self.topP = topP
        self.topK = topK
        self.repeatPenalty = repeatPenalty
        #a dict the provider fills with token counts and timings when a stream ends, or None
        self.stats = stats


#read the json body of a reply or raise an AIError that says who sent it
def readJson(response, who):
    try:
        return response.json()
    except ValueError as error:
        raise AIError(f"{who} returned something that isn't JSON (is the right server on this port?): "
                      f"{response.text[:120]!r}") from error


#copy the counts of the last Ollama stream chunk into a stats dict, durations are in nanoseconds
def readStats(chunk, stats):
    if not isinstance(stats, dict):
        return None
    evalCount = chunk.get("eval_count")
    if isinstance(evalCount, int):
        stats["evalCount"] = evalCount
    evalDuration = chunk.get("eval_duration")
    if isinstance(evalDuration, int) and evalDuration > 0:
        stats["evalMs"] = evalDuration / 1000000
    promptCount = chunk.get("prompt_eval_count")
    if isinstance(promptCount, int):
        stats["promptCount"] = promptCount
    #the time the model took to load into memory, a slow reload shows here
    loadDuration = chunk.get("load_duration")
    if isinstance(loadDuration, int):
        stats["loadMs"] = loadDuration // 1000000
    totalDuration = chunk.get("total_duration")
    if isinstance(totalDuration, int):
        stats["totalMs"] = totalDuration // 1000000
    return stats


#a chat message in the Ollama format
def ollamaMessage(message):
    item = {"role": message.role, "content": message.content}
    if message.images:
        images = []
        for image in message.images:
            images.append(base64.b64encode(image).decode("ascii"))
        item["images"] = images
    return item


#a chat message in the OpenAI format, images become data urls
def openaiMessage(message):
    if not message.images:
        return {"role": message.role, "content": message.content}
    parts = [{"type": "text", "text": message.content}]
    for image in message.images:
        url = "data:image/png;base64," + base64.b64encode(image).decode("ascii")
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return {"role": message.role, "content": parts}


#how long ollama keeps a model loaded, short for background work so it leaves memory soon
def keepAlive():
    #imported here because the router imports this module
    from .router import backgroundCall
    if backgroundCall.get():
        from ..refine.settings import backgroundKeepAlive
        return backgroundKeepAlive
    return "15m"


#GPU offload and CPU threads from the detected hardware, never fatal: the defaults Ollama itself uses are the fallback
def computeOptions():
    try:
        from ..mathbuzz.guard import modelOptions
        out = modelOptions()
        out.pop("num_ctx", None)
        return out
    except Exception:
        return {}


#the native Ollama api, needed for num_ctx, think and keep_alive
class OllamaProvider:
    name = "ollama"

    def __init__(self, baseUrl, client=None):
        self.baseUrl = baseUrl.rstrip("/")
        if client is None:
            client = httpx.AsyncClient(base_url=self.baseUrl, timeout=timeouts)
        self.client = client
        self.caps = {}

    async def aclose(self):
        await self.client.aclose()

    #the Ollama version text
    async def version(self):
        data = await self.request("GET", "/api/version")
        return data.get("version", "")

    #one request to Ollama, every failure becomes an AIError
    async def request(self, method, path, payload=None):
        try:
            response = await self.client.request(method, path, json=payload)
        except httpx.HTTPError as error:
            raise AIError(f"Cannot reach Ollama at {self.baseUrl}: {error}") from error
        if response.status_code >= 400:
            raise AIError(f"Ollama {path} failed ({response.status_code}): {response.text[:300]}")
        return readJson(response, "Ollama")

    #the installed models with their capabilities
    async def listModels(self):
        data = await self.request("GET", "/api/tags")
        if not isinstance(data, dict) or not isinstance(data.get("models", []), list):
            raise AIError("Ollama returned an unexpected model list")
        models = []
        for item in data.get("models", []):
            caps = set(item.get("capabilities") or [])
            name = item["name"]
            #older Ollama versions only say the capabilities in /api/show
            if not caps:
                caps = await self.showCaps(name)
            self.caps[name] = caps
            details = item.get("details") or {}
            info = ModelInfo(name, caps, sizeBytes=int(item.get("size", 0)),
                             parameterSize=details.get("parameter_size", ""),
                             contextLength=int(details.get("context_length") or 0))
            models.append(info)
        return models

    #ask Ollama what one model can do
    async def showCaps(self, name):
        try:
            data = await self.request("POST", "/api/show", {"model": name})
        except AIError:
            return {"completion"}
        return set(data.get("capabilities") or ["completion"])

    #the body of a chat request
    def payload(self, model, messages, opts, stream):
        items = []
        for message in messages:
            items.append(ollamaMessage(message))
        body = {
            "model": model,
            "messages": items,
            "stream": stream,
            "options": {"temperature": opts.temperature, "num_ctx": opts.numCtx, "num_predict": opts.maxTokens},
            "keep_alive": keepAlive(),
        }
        #every call, tutor included, offloads the model to the GPU when one is found and sizes CPU threads
        body["options"].update(computeOptions())
        #the extra sampling options only when they are set
        if opts.topP is not None:
            body["options"]["top_p"] = opts.topP
        if opts.topK is not None:
            body["options"]["top_k"] = opts.topK
        if opts.repeatPenalty is not None:
            body["options"]["repeat_penalty"] = opts.repeatPenalty
        if opts.schema is not None:
            body["format"] = opts.schema
        #only models that can think get the think flag
        if opts.think is not None and "thinking" in self.caps.get(model, set()):
            body["think"] = opts.think
        return body

    #one chat reply as text
    async def chat(self, model, messages, opts):
        data = await self.request("POST", "/api/chat", self.payload(model, messages, opts, False))
        if not isinstance(data, dict):
            raise AIError("Ollama returned an unexpected chat reply")
        #the token counts and the model load time go to the stats dict of the options when it has one
        readStats(data, getattr(opts, "stats", None))
        message = data.get("message") or {}
        return message.get("content", "") or ""

    #a chat reply piece by piece
    async def stream(self, model, messages, opts):
        body = self.payload(model, messages, opts, True)
        try:
            async with self.client.stream("POST", "/api/chat", json=body) as response:
                if response.status_code >= 400:
                    raw = await response.aread()
                    text = raw.decode("utf-8", "replace")
                    raise AIError(f"Ollama chat failed ({response.status_code}): {text[:300]}")
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except ValueError as error:
                        raise AIError(f"Ollama sent an unreadable stream: {line[:120]}") from error
                    if chunk.get("error"):
                        raise AIError(str(chunk["error"]))
                    message = chunk.get("message") or {}
                    piece = message.get("content", "")
                    if piece:
                        yield piece
                    if chunk.get("done"):
                        #the last chunk carries the token counts and the time the model took
                        readStats(chunk, opts.stats)
                        break
        except httpx.HTTPError as error:
            raise AIError(f"Ollama stream interrupted: {error}") from error

    #embeddings for a list of texts
    async def embed(self, model, texts):
        data = await self.request("POST", "/api/embed", {"model": model, "input": texts, "truncate": True})
        embeddings = None
        if isinstance(data, dict):
            embeddings = data.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise AIError("Ollama returned no embeddings")
        return embeddings



#the OpenAI v1 chat completions api, structured output uses response_format json_schema
class OpenAICompatProvider:
    name = "openai"

    def __init__(self, baseUrl, apiKey="", client=None):
        self.baseUrl = baseUrl.rstrip("/")
        headers = {}
        if apiKey:
            headers["Authorization"] = f"Bearer {apiKey}"
        if client is None:
            client = httpx.AsyncClient(base_url=self.baseUrl, timeout=timeouts, headers=headers)
        self.client = client

    async def aclose(self):
        await self.client.aclose()

    #one post request, every failure becomes an AIError
    async def post(self, path, payload):
        try:
            response = await self.client.post(path, json=payload)
        except httpx.HTTPError as error:
            raise AIError(f"Cannot reach {self.baseUrl}: {error}") from error
        if response.status_code >= 400:
            raise AIError(f"{path} failed ({response.status_code}): {response.text[:300]}")
        return readJson(response, self.baseUrl)

    #the served models, capabilities are guessed from the names
    async def listModels(self):
        try:
            response = await self.client.get("/models")
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise AIError(f"Cannot list models at {self.baseUrl}: {error}") from error
        payload = readJson(response, self.baseUrl)
        items = []
        if isinstance(payload, dict):
            items = payload.get("data", [])
        models = []
        for item in items:
            modelId = item.get("id", "")
            low = modelId.lower()
            caps = {"completion"}
            if "embed" in low:
                caps = {"embedding"}
            for hint in visionHints:
                if hint in low:
                    caps.add("vision")
                    break
            models.append(ModelInfo(modelId, caps))
        return models

    #the body of a chat request
    def payload(self, model, messages, opts, stream):
        items = []
        for message in messages:
            items.append(openaiMessage(message))
        body = {
            "model": model,
            "messages": items,
            "temperature": opts.temperature,
            "max_tokens": opts.maxTokens,
            "stream": stream,
        }
        if opts.topP is not None:
            body["top_p"] = opts.topP
        if opts.schema is not None:
            name = str(opts.schema.get("title", "output"))[:64]
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": name, "schema": opts.schema}}
        return body

    #one chat reply as text
    async def chat(self, model, messages, opts):
        data = await self.post("/chat/completions", self.payload(model, messages, opts, False))
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as error:
            raise AIError(f"Malformed completion: {str(data)[:200]}") from error

    #a chat reply piece by piece from server sent events
    async def stream(self, model, messages, opts):
        body = self.payload(model, messages, opts, True)
        try:
            async with self.client.stream("POST", "/chat/completions", json=body) as response:
                if response.status_code >= 400:
                    raw = await response.aread()
                    text = raw.decode("utf-8", "replace")
                    raise AIError(f"chat failed ({response.status_code}): {text[:300]}")
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError as error:
                        raise AIError(f"unreadable stream from {self.baseUrl}") from error
                    choices = chunk.get("choices") or [{}]
                    delta = choices[0].get("delta") or {}
                    if delta.get("content"):
                        yield delta["content"]
        except httpx.HTTPError as error:
            raise AIError(f"stream interrupted: {error}") from error

    #embeddings for a list of texts, put back in input order
    async def embed(self, model, texts):
        data = await self.post("/embeddings", {"model": model, "input": texts})
        try:
            items = list(data.get("data", []))
            items.sort(key=embeddingIndex)
            vectors = []
            for item in items:
                vectors.append(item["embedding"])
            return vectors
        except (AttributeError, KeyError, TypeError) as error:
            raise AIError("malformed embeddings reply") from error



#sort key for OpenAI embedding items
def embeddingIndex(item):
    return item.get("index", 0)
