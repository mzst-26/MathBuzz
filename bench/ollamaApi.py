#small client for a local ollama used by the benchmark, standard library only
import json
import time
import urllib.error
import urllib.request


#get json from a path of the server, None when it fails
def getJson(url, path, timeout=10):
    try:
        with urllib.request.urlopen(url.rstrip("/") + path, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None


#the installed model names
def listTags(url):
    data = getJson(url, "/api/tags")
    names = []
    if not data:
        return names
    for item in data.get("models", []):
        names.append(item.get("name", ""))
    return names


#bytes a model holds in memory now according to ollama ps, 0 when it is not loaded
def loadedSize(url, model):
    data = getJson(url, "/api/ps")
    if not data:
        return 0
    for item in data.get("models", []):
        if item.get("name") == model or item.get("model") == model:
            return int(item.get("size", 0))
    return 0


#build the request body of one chat call
def chatBody(model, messages, schema, think, numPredict, temperature):
    options = {"temperature": temperature, "num_predict": numPredict}
    body = {"model": model, "messages": messages, "stream": True, "options": options}
    if schema:
        body["format"] = schema
    if think is not None:
        body["think"] = think
    return body


#one streamed chat call, returns text, time to first token, total time and tokens per second
def chatStream(url, model, messages, schema=None, think=False, numPredict=700, temperature=0.2, timeout=300):
    result = {"text": "", "ttft": None, "total": 0.0, "evalCount": 0, "tps": 0.0, "error": ""}
    body = chatBody(model, messages, schema, think, numPredict, temperature)
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url.rstrip("/") + "/api/chat", data=data,
                                     headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            readLines(response, result, start)
    except urllib.error.HTTPError as err:
        #a model without thinking support refuses the think flag, retry without it once
        if think is not None and err.code == 400:
            return chatStream(url, model, messages, schema, None, numPredict, temperature, timeout)
        result["error"] = f"http {err.code}"
    except (urllib.error.URLError, OSError, ValueError) as err:
        result["error"] = str(err)
    result["total"] = time.perf_counter() - start
    return result


#read the json lines of one streamed answer into the result dict
def readLines(response, result, start):
    for line in response:
        line = line.strip()
        if not line:
            continue
        chunk = json.loads(line.decode("utf-8"))
        message = chunk.get("message") or {}
        piece = message.get("content", "")
        if piece:
            if result["ttft"] is None:
                result["ttft"] = time.perf_counter() - start
            result["text"] += piece
        if chunk.get("done"):
            count = int(chunk.get("eval_count", 0))
            duration = int(chunk.get("eval_duration", 0))
            result["evalCount"] = count
            if duration > 0:
                result["tps"] = count / (duration / 1e9)
