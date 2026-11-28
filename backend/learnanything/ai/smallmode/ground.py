#the grounding of a micro task, the few source paragraphs and course lines that matter for one step
import re

from ..module_checks import wordset

fenceLine = re.compile(r"^(?:<<<[A-Z_]+-[0-9a-f]+|[A-Z_]+-[0-9a-f]+>>>)$", re.M)
groundBudget = 1200
contextBudget = 450


#source passages without their fence lines
def rawPassages(fenced):
    return fenceLine.sub("", fenced or "").strip()


#the neighbourhood of a section from knowledge.contextFor as plain lines
def contextText(found):
    lines = []
    found = found or {}
    if found.get("previous"):
        lines.append(f"Before this section: {found['previous']}")
    if found.get("next"):
        lines.append(f"After this section: {found['next']}")
    for p in found.get("prerequisites") or []:
        lines.append(f"Prerequisite: {p.get('title', '')} {p.get('summary', '')}".strip())
    for g in found.get("glossary") or []:
        lines.append(f"Term: {g['term']} means {g['meaning']}")
    return "\n".join(lines)


#the text of research sources that carry one, a source with only a title adds nothing to ground on
def sourceText(sources):
    parts = []
    for s in sources or []:
        body = str(s.get("snippet") or s.get("text") or s.get("excerpt") or "").strip()
        if body:
            parts.append(f"[{len(parts) + 1}] {str(s.get('title', ''))[:80]}\n{body[:600]}")
    return "\n\n".join(parts)


#a text cut at the last sentence end inside a limit
def cutAt(text, limit):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if end > limit * 0.5:
        return cut[:end + 1]
    return cut


#the paragraphs of a text that share the most words with a query, best first, within a budget of characters
def bestParts(text, query, budget):
    parts = []
    for p in re.split(r"\n\s*\n", text or ""):
        p = p.strip()
        if p:
            parts.append(p)
    want = wordset(query)
    scored = []
    for i in range(len(parts)):
        scored.append((len(want & wordset(parts[i])), -i, parts[i]))
    scored.sort(reverse=True)
    out = []
    used = 0
    for score, order, p in scored:
        if used >= budget:
            break
        room = budget - used
        out.append(cutAt(p, room))
        used += len(out[-1]) + 2
    return out


#everything one step may rely on: source paragraphs by relevance, then the course lines that fit
def groundFor(passages, context, sources, query):
    parts = bestParts(passages, query, groundBudget)
    extra = bestParts(sourceText(sources), query, 500)
    parts.extend(extra)
    if context:
        parts.append(cutAt(context, contextBudget))
    return "\n\n".join(parts)
