#runs micro tasks on tiny models, with votes, and moves only the part that fails its checks to a larger model
import asyncio
import time

from ..errors import AIUnavailable
from ..errors import RuntimeUnavailable

microTokens = 450
taskName = "module"


#what a smallmode run did, kept apart from the draft so the draft has the normal shape
class SmallStats:

    def __init__(self):
        self.calls = 0
        self.fallbackCalls = 0
        self.votes = 0
        self.rejected = 0
        self.dropped = []
        self.fallbacks = []
        self.msTiny = 0
        self.msFallback = 0

    #the numbers as a plain dict for the event log and the bench
    def asDict(self):
        return {"calls": self.calls, "fallbackCalls": self.fallbackCalls, "votes": self.votes,
                "rejected": self.rejected, "dropped": list(self.dropped), "fallbacks": list(self.fallbacks),
                "msTiny": self.msTiny, "msFallback": self.msFallback}


#the winner of a list of values and how often it came, None when the list is empty, ties go to the first seen
def tally(values):
    counts = {}
    order = []
    for v in values:
        if v not in counts:
            counts[v] = 0
            order.append(v)
        counts[v] += 1
    best = None
    top = 0
    for v in order:
        if counts[v] > top:
            top = counts[v]
            best = v
    return best, top


#asks the router for one micro task at a time, the tiny models first and the fallback models for what fails
class MicroRunner:

    def __init__(self, router, tiny, fallback=None, stats=None, maxTokens=microTokens, votes=3):
        self.router = router
        self.tiny = list(tiny)
        self.fallback = list(fallback or [])
        self.stats = stats or SmallStats()
        self.maxTokens = maxTokens
        self.votes = votes
        self.onFallback = False

    #a runner that uses the fallback models as its own, for redoing a failed part with a larger model
    def escalated(self):
        if not self.fallback:
            return None
        other = MicroRunner(self.router, self.fallback, None, self.stats, self.maxTokens, self.votes)
        other.onFallback = True
        return other

    #one call on the models of this runner, the router gives each model one repair round with the problems
    async def call(self, schema, messages, check, temperature):
        started = time.perf_counter()
        try:
            return await self.router.askJson(taskName, schema, messages, check=check, temperature=temperature,
                                             maxTokens=self.maxTokens, think=False, models=self.tiny)
        finally:
            spent = int((time.perf_counter() - started) * 1000)
            if self.onFallback:
                self.stats.msFallback += spent
                self.stats.fallbackCalls += 1
            else:
                self.stats.msTiny += spent
                self.stats.calls += 1

    #a micro task on the tiny models, then once on the fallback models when the tiny ones cannot pass its checks
    async def ask(self, name, schema, messages, check=None, temperature=0.3):
        try:
            return await self.call(schema, messages, check, temperature)
        except RuntimeUnavailable:
            raise
        except AIUnavailable:
            other = self.escalated()
            if other is None:
                raise
            self.stats.fallbacks.append(name)
            return await other.call(schema, messages, check, temperature)

    #n answers to one question that differ by their messages, returns (index, value) pairs of the votes that worked
    async def vote(self, schema, messagesList, check=None, temperature=0.6):
        jobs = []
        for messages in messagesList:
            jobs.append(self.call(schema, messages, check, temperature))
        results = await asyncio.gather(*jobs, return_exceptions=True)
        found = []
        for i in range(len(results)):
            r = results[i]
            if isinstance(r, RuntimeUnavailable):
                raise r
            if isinstance(r, BaseException):
                if isinstance(r, AIUnavailable):
                    continue
                raise r
            found.append((i, r))
        self.stats.votes += len(found)
        return found
