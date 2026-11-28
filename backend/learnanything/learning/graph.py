#concept graph tools, keep prerequisites a dag, drop redundant edges, order the concepts and pick the frontier
import re
import unicodedata


#a stable key for a concept name
def conceptKey(name):
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60] or "concept"


#the weight of an edge, used to sort strongest first
def edgeWeight(edge):
    return -edge[2]


#true when b can be reached from a by following the links
def reaches(links, a, b):
    seen = set()
    stack = [a]
    while stack:
        item = stack.pop()
        if item == b:
            return True
        if item in seen:
            continue
        seen.add(item)
        stack.extend(links.get(item, ()))
    return False


#edges are (prereq, dependent, weight), add them strongest first and skip any that closes a cycle
def breakCycles(nodes, edges):
    links = {}
    kept = []
    nodeSet = set(nodes)
    for edge in sorted(edges, key=edgeWeight):
        src, dst, weight = edge
        if src == dst or src not in nodeSet or dst not in nodeSet:
            continue
        if dst in links.get(src, ()):
            continue
        if reaches(links, dst, src):
            continue
        links.setdefault(src, set()).add(dst)
        kept.append(edge)
    return kept


#true when dst can be reached from src without the direct edge
def reachableWithout(links, src, dst):
    stack = []
    for item in links.get(src, ()):
        if item != dst:
            stack.append(item)
    seen = set()
    while stack:
        item = stack.pop()
        if item == dst:
            return True
        if item in seen:
            continue
        seen.add(item)
        stack.extend(links.get(item, ()))
    return False


#drop A to C when A reaches C through another path, the input must be a dag
def transitiveReduction(edges):
    links = {}
    for src, dst, weight in edges:
        links.setdefault(src, set()).add(dst)
    kept = []
    for src, dst, weight in edges:
        if not reachableWithout(links, src, dst):
            kept.append((src, dst, weight))
    return kept


#kahns algorithm, ties are broken by priority (lower first) and then by input order
def topoOrder(nodes, edges, priority=None):
    if priority is None:
        priority = {}
    indegree = {}
    for node in nodes:
        indegree[node] = 0
    following = {}
    for src, dst in edges:
        if src in indegree and dst in indegree:
            following.setdefault(src, []).append(dst)
            indegree[dst] += 1
    position = {}
    for i in range(len(nodes)):
        position[nodes[i]] = i

    #the sort key of a node
    def tieKey(node):
        return (priority.get(node, 0), position[node])

    waiting = []
    for node in nodes:
        if indegree[node] == 0:
            waiting.append(node)
    waiting.sort(key=tieKey)
    result = []
    while waiting:
        node = waiting.pop(0)
        result.append(node)
        for nxt in following.get(node, []):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                waiting.append(nxt)
        waiting.sort(key=tieKey)
    #a cycle should not exist, but nodes that were left are added so none are lost
    for node in nodes:
        if node not in result:
            result.append(node)
    return result


#how many prerequisite steps lie before each node
def depthLevels(nodes, edges):
    before = {}
    for src, dst in edges:
        before.setdefault(dst, []).append(src)
    level = {}
    for node in topoOrder(nodes, edges):
        deepest = -1
        for prev in before.get(node, []):
            if prev in level:
                deepest = max(deepest, level[prev])
        level[node] = 1 + deepest
    return level


#one concept as the frontier sees it
class Candidate:

    def __init__(self, id, state, pSuccess, importance, position, prereqs):
        self.id = id
        self.state = state
        self.pSuccess = pSuccess
        self.importance = importance
        self.position = position
        self.prereqs = prereqs


#how many prerequisites of a candidate are not mastered
def unmetCount(candidate, mastered):
    count = 0
    for prereq in candidate.prereqs:
        if prereq not in mastered:
            count += 1
    return count


#the sort key of the frontier, started concepts first, then the best fit for the target, then importance
class FrontierKey:

    def __init__(self, targetP):
        self.targetP = targetP

    def __call__(self, candidate):
        gap = abs(candidate.pSuccess - self.targetP)
        started = 1
        if candidate.state in ("learning", "struggling"):
            started = 0
        return (started, round(gap, 1), -candidate.importance, candidate.position)


#unmastered concepts whose prerequisites are mastered, best zone of proximal development fit first
def frontier(candidates, mastered, targetP=0.7):
    unfinished = []
    for item in candidates:
        if item.state != "mastered":
            unfinished.append(item)
    ready = []
    for item in unfinished:
        if unmetCount(item, mastered) == 0:
            ready.append(item)
    #a cold start has nothing ready, so the concepts with the fewest unmet prerequisites are offered
    if not ready and unfinished:
        counts = []
        for item in unfinished:
            counts.append(unmetCount(item, mastered))
        fewest = min(counts)
        for item in unfinished:
            if unmetCount(item, mastered) == fewest:
                ready.append(item)
    return sorted(ready, key=FrontierKey(targetP))
