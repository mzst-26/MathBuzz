#talks to the local Ollama server, lists models and pulls them with progress, never goes anywhere else
import json
import urllib.error
import urllib.request

from .runner import Cancelled


#ollama cannot be reached or refused a request, the message is shown to the learner
class OllamaError(RuntimeError):
    pass


#true when a model tag is in a list of installed names, a missing tag means latest
def hasModel(names, tag):
    want = tag
    if ":" not in tag:
        want = tag + ":latest"
    for name in names:
        if name == tag or name == want:
            return True
    return False


class OllamaClient:

    def __init__(self, baseUrl, opener=None, timeout=10.0):
        self.baseUrl = baseUrl.rstrip("/")
        if opener is None:
            opener = urllib.request.urlopen
        self.opener = opener
        self.timeout = timeout

    #one request, every network failure becomes an OllamaError
    def open(self, path, body=None, timeout=None):
        if timeout is None:
            timeout = self.timeout
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["content-type"] = "application/json"
        request = urllib.request.Request(self.baseUrl + path, data=data, headers=headers)
        try:
            return self.opener(request, timeout=timeout)
        except urllib.error.HTTPError as e:
            raise OllamaError(f"Ollama answered {e.code}.") from e
        except (urllib.error.URLError, OSError) as e:
            raise OllamaError(f"Ollama is not running at {self.baseUrl}.") from e

    #the names of the installed models
    def tags(self):
        response = self.open("/api/tags")
        try:
            data = json.loads(response.read().decode("utf-8"))
        finally:
            response.close()
        names = []
        for item in data.get("models", []):
            names.append(item["name"])
        return names

    #true when the server answers
    def reachable(self):
        try:
            self.tags()
        except (OllamaError, ValueError):
            return False
        return True

    #pull one model, onProgress gets the completed bytes, the total bytes and the status text
    def pull(self, model, onProgress, cancel):
        #pulling again continues where the last pull stopped, Ollama keeps the finished layers
        response = self.open("/api/pull", {"model": model, "stream": True}, timeout=60.0)
        try:
            while True:
                if cancel.is_set():
                    raise Cancelled()
                line = response.readline()
                if not line:
                    break
                try:
                    event = json.loads(line.decode("utf-8"))
                except ValueError:
                    continue
                if event.get("error"):
                    raise OllamaError(str(event["error"])[:300])
                onProgress(event.get("completed", 0), event.get("total", 0), event.get("status", ""))
        finally:
            response.close()

    #load a model into memory so the first answer is quick, a failure is not important
    def warm(self, model):
        try:
            response = self.open("/api/generate", {"model": model, "keep_alive": "10m"}, timeout=120.0)
            response.read()
            response.close()
        except (OllamaError, OSError):
            return False
        return True
