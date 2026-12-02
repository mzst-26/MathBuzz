#readable text of a stored section for the improver prompts, and the blind comparison of two versions
import difflib
import json
import re

sectionChars = 7000


#collapse white space and cut a text to n characters
def shortText(text, n):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= n:
        return text
    return text[:n - 1] + "…"


#a text for a list of nodes, bars, series or similar parts of a visual
def joinParts(parts, key, n=30):
    names = []
    for part in parts or []:
        names.append(shortText(part.get(key, ""), n))
    return ", ".join(names)


#the text of cards or process steps
def cardsText(items):
    lines = []
    for item in items:
        lines.append(shortText(f"{item.get('title', '')}: {item.get('text', '')}", 80))
    return "; ".join(lines)


#the text of a code walkthrough visual
def codeVisualText(visual):
    stages = []
    for stage in visual.get("stages") or []:
        stages.append(shortText(f"lines {stage.get('lines')}: {stage.get('text', '')}", 90))
    code = visual.get("code", "")[:1500]
    return f"code walkthrough ({visual.get('lang', '')}):\n{code}\nstages: " + "; ".join(stages)


#a short text of a visual or panel, empty visuals read as none
def visualText(visual):
    if not visual:
        return "(none)"
    kind = visual.get("kind", "")
    head = f"{kind}: {shortText(visual.get('title', ''), 80)}"
    if kind == "scene":
        return f"scene (designed picture, recipe {visual.get('recipe', '')}): {shortText(visual.get('title', ''), 80)}"
    if kind in ("cycle", "flow"):
        return head + " | nodes: " + joinParts(visual.get("nodes"), "label")
    if kind in ("cards", "process"):
        return head + " | " + cardsText(visual.get("cards") or visual.get("steps") or [])
    if kind == "plot":
        text = head + " | series: " + joinParts(visual.get("series"), "expr", 200)
        if visual.get("params"):
            text += " | sliders: " + joinParts(visual.get("params"), "name", 200)
        return text
    if kind == "table":
        return head + " | columns: " + ", ".join(visual.get("columns") or [])
    if kind == "bars":
        bars = []
        for bar in visual.get("bars") or []:
            bars.append(f"{bar.get('label')}={bar.get('value')}")
        return head + " | " + ", ".join(bars)
    if kind == "code":
        return codeVisualText(visual)
    return head


#the text of a check block, with its answer key when the keys are given
def checkText(block, keys):
    question = block.get("question") or {}
    text = f"check ({question.get('type', '')}): {question.get('prompt', '')}"
    if question.get("options"):
        text += " | options: " + " / ".join(question["options"])
    key = (keys or {}).get(question.get("id", ""))
    if key:
        text += f" | correct: {key.get('answer', '')}"
        if key.get("why"):
            text += f" | why: {shortText(key['why'], 160)}"
    return text


#the text of an exercise block
def exerciseText(block):
    exercise = block.get("exercise") or {}
    text = f"exercise: {exercise.get('title', '')}: {exercise.get('prompt', '')}\n"
    text += f"starter:\n{exercise.get('starter', '')[:800]}"
    if exercise.get("test_names"):
        return text + f"\ntests: {', '.join(exercise.get('test_names') or [])}"
    return text + " (checked by reading)"


#the text of one stored block, keys are the answer keys of the checks or None
def blockText(block, keys=None):
    kind = block.get("type", "")
    if kind in ("md", "note", "warn", "worked"):
        return f"{kind}: {block.get('text', '')}"
    if kind == "goal":
        return f"goal: {block.get('title', '')}: {block.get('text', '')}"
    if kind == "equation":
        terms = []
        for term in block.get("terms") or []:
            terms.append(f"{term.get('term')}: {term.get('meaning')}")
        text = f"equation: {block.get('tex', '')} (read: {block.get('say', '')})"
        if terms:
            text += " terms: " + "; ".join(terms)
        return text
    if kind == "table":
        rows = []
        for row in (block.get("rows") or [])[:12]:
            rows.append(" | ".join(row))
        return "table: " + " | ".join(block.get("columns") or []) + "\n" + "\n".join(rows)
    if kind == "code":
        notes = []
        for note in block.get("notes") or []:
            notes.append(f"lines {note.get('lines')}: {note.get('text', '')}")
        return f"code ({block.get('lang', '')}):\n{block.get('code', '')[:2000]}\nnotes: " + "; ".join(notes)
    if kind == "visual":
        return "visual: " + visualText(block.get("visual"))
    if kind == "check":
        return checkText(block, keys)
    if kind == "exercise":
        return exerciseText(block)
    return kind


#the heading, lead and panel of a section
def headLines(section):
    return [f"Heading: {section.get('heading', '')}", f"Lead: {section.get('lead', '')}",
            f"Panel (beside the steps): {visualText(section.get('panel'))}"]


#one step with all its blocks, numbered when the patch refers to the numbers
def stepFull(i, step, numbered=True, keys=None, protected=None):
    if numbered:
        lines = [f"\nStep {i} ({step.get('level', '')}): {step.get('title', '')}"]
    else:
        lines = [f"\n{step.get('title', '')}"]
    marked = (protected or {}).get(step.get("id", ""), set())
    blocks = step.get("blocks") or []
    for j in range(1, len(blocks) + 1):
        mark = ""
        if j in marked:
            mark = "  [answered by the student: keep]"
        body = blockText(blocks[j - 1], keys).replace("\n", "\n     ")
        if numbered:
            lines.append(f"  {j}. {body}{mark}")
        else:
            lines.append(f"  - {body}")
    return "\n".join(lines)


#one step as a single line, its title and block types
def stepBrief(i, step, numbered=True, note="not shown in full"):
    types = []
    for block in step.get("blocks") or []:
        types.append(block.get("type", ""))
    if numbered:
        head = f"Step {i} ({step.get('level', '')}): {step.get('title', '')}"
    else:
        head = step.get("title", "")
    return f"\n{head} — {note} (blocks: {', '.join(types)})"


#a readable section and the step numbers shown in full, steps in must are never cut, the others fit the limit in order
def sectionView(section, numbered=True, keys=None, protected=None, limit=sectionChars, must=None):
    steps = section.get("steps") or []
    full = {}
    for i in range(1, len(steps) + 1):
        full[i] = stepFull(i, steps[i - 1], numbered, keys, protected)
    shown = set()
    for i in must or set():
        if i in full:
            shown.add(i)
    used = len("\n".join(headLines(section)))
    for i in shown:
        used += len(full[i])
    for i in full:
        if i not in shown and used + len(full[i]) <= limit:
            shown.add(i)
            used += len(full[i])
    lines = headLines(section)
    for i in range(1, len(steps) + 1):
        if i in shown:
            lines.append(full[i])
        else:
            lines.append(stepBrief(i, steps[i - 1], numbered))
    return "\n".join(lines), shown


#a readable section, numbered so a patch can refer to steps and blocks
def sectionText(section, numbered=True, keys=None, protected=None, limit=sectionChars):
    return sectionView(section, numbered, keys, protected, limit)[0]


#a stable text of any value
def blob(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


#one version for the judge, every changed step in full, the steps next to a change as context, the rest by title
def renderVersion(steps, head, changed, keys):
    near = set()
    for k in range(len(steps)):
        if steps[k].get("id") in changed:
            near.update({k - 1, k, k + 1})
    lines = headLines(head)
    for k in range(len(steps)):
        if k in near:
            lines.append(stepFull(k + 1, steps[k], False, keys))
        else:
            lines.append(stepBrief(k + 1, steps[k], False, "unchanged, the same in both versions"))
    return "\n".join(lines)


#what the judge compares, both versions with every changed step in full
def diffView(old, new, keys=None):
    oldSteps = old.get("steps") or []
    newSteps = new.get("steps") or []
    oldBy = {}
    for step in oldSteps:
        oldBy[step.get("id")] = step
    newBy = {}
    for step in newSteps:
        newBy[step.get("id")] = step
    changed = set()
    for stepId in set(oldBy) | set(newBy):
        if blob(oldBy.get(stepId)) != blob(newBy.get(stepId)):
            changed.add(stepId)
    return renderVersion(oldSteps, old, changed, keys), renderVersion(newSteps, new, changed, keys)


#the words of a short text in lower case
def normWords(text):
    return re.sub(r"[^a-z0-9\s]", " ", str(text or "").lower()).split()


#similarity of two short texts from 0 to 1, the larger of word set overlap and sequence similarity
def similar(a, b):
    wordsA = normWords(a)
    wordsB = normWords(b)
    if not wordsA or not wordsB:
        return 0.0
    setA = set(wordsA)
    setB = set(wordsB)
    overlap = len(setA & setB) / len(setA | setB)
    sequence = difflib.SequenceMatcher(None, " ".join(wordsA), " ".join(wordsB)).ratio()
    return max(overlap, sequence)
