#cache keys for tool runs and a small memory cache for model calls
import hashlib
import json
from collections import OrderedDict


#the same data always gives the same text
def canonicalJson(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


#a sha256 of any json value
def hashOf(value):
    text = canonicalJson(value)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#the key of one tool run, a new tool or template version gives a new key so old artefacts are not reused
def cacheKey(toolId, actionId, templateId, params, toolVersion, templateVersion=1, quality="final"):
    body = {
        "tool": toolId,
        "action": actionId,
        "template": templateId,
        "templateVersion": templateVersion,
        "params": params,
        "toolVersion": toolVersion or "",
        "quality": quality,
    }
    return hashOf(body)


#a small memory cache with a size limit, the least recently used entry goes first
class MemoCache:

    def __init__(self, limit=256):
        self.limit = limit
        self.items = OrderedDict()

    #the key for any list of json parts
    def keyFor(self, *parts):
        return hashOf(list(parts))

    #a stored value or None
    def get(self, key):
        if key not in self.items:
            return None
        self.items.move_to_end(key)
        return self.items[key]

    #store a value and drop the oldest when full
    def put(self, key, value):
        self.items[key] = value
        self.items.move_to_end(key)
        while len(self.items) > self.limit:
            self.items.popitem(last=False)
