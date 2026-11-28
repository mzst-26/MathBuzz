#which installed models smallmode writes with and which larger model takes over the parts that fail
from ..tiers import isTiny
from ..tiers import pickModel


#the tiny model for a role and the larger fallback, either may be None, nothing is chosen when no tiny one is installed
def chooseSmall(role, available, freeBytes, quality="tiny"):
    tiny = pickModel(role, available, freeBytes, quality)
    if tiny is None or not isTiny(tiny):
        return None, None
    fallback = pickModel(role, available, freeBytes, "balanced")
    if fallback is not None and isTiny(fallback):
        fallback = None
    return tiny, fallback
