#checks of the section, cheat sheet and outline drafts, each tidies the draft in place and returns its problems
import re

from ..core.text import parseNumber
from ..learning.graph import conceptKey
from .module_drafts import teachingKinds

#example wording from our own instructions, a title equal to one of these was copied and not written
promptExamples = ("what this step shows as a short sentence", "the claim this section proves",
                  "discounting keeps the total reward finite", "discounting keeps the total finite",
                  "what this step shows", "step n", "rl learns from rewards not from correct answers")
fillerWords = {"a", "an", "the", "in", "of", "to", "for", "and", "or", "it", "this", "that", "is", "are", "does", "do",
               "not", "was", "were", "be", "can", "has", "have", "isn", "aren", "doesn", "don", "t", "s", "never",
               "cannot", "really", "very", "always", "at", "all", "by", "on", "with"}
#words that say how a concept is taught and not what it is, introduction to x or x basics
genericWords = {"introduction", "intro", "basics", "basic", "overview", "using", "use", "uses", "usage",
                "implementation", "implementing", "fundamentals", "applications", "application", "practice",
                "explained", "details", "concepts", "concept", "what", "how", "why", "simple", "example", "examples"}


#the content words of a text, a plural s dropped from longer words
def wordset(t):
    out = set()
    for w in re.findall(r"[a-z0-9]+", (t or "").lower()):
        if w in fillerWords:
            continue
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.add(w)
    return out


#a title without its step number and punctuation
def normTitle(t):
    t = re.sub(r"^\s*step\s*\d+[a-z]?\s*[:.\-]\s*", "", (t or "").lower())
    t = re.sub(r"[<>\"'“”]", "", t)
    return re.sub(r"[^a-z0-9 ]+", "", t).strip()


#true when a title copies an example from the instructions
def copiesExample(title):
    n = normTitle(title)
    if not n:
        return False
    for example in promptExamples:
        if n == normTitle(example):
            return True
    return False


#the problems of a section draft, key ideas and some block fields are tidied in place
def checkSection(d, kind="teach", codeLanguage=""):
    count = len(d["steps"])
    if kind in ("teach", "toolkit") and not 2 <= count <= 4:
        return [f"a {kind} section needs 2 to 4 steps, got {count}"]
    checks = 0
    for i in range(count):
        st = d["steps"][i]
        where = f"steps[{i}]"
        if not st["title"].strip():
            return [f"{where}: title must not be empty"]
        if copiesExample(st["title"]):
            return [f"{where}: the title copies an example from the instructions; write a title that states what this "
                    "step shows about this topic"]
        ideas = []
        for k in st["key_ideas"]:
            if k.strip():
                ideas.append(k.strip())
        st["key_ideas"] = ideas[:5]
        if len(st["key_ideas"]) < 2:
            return [f"{where}: give 2-5 key_ideas (short phrases a correct explanation mentions)"]
        for j in range(len(st["blocks"])):
            b = st["blocks"][j]
            problems = checkBlock(b, f"{where}.blocks[{j}]")
            if problems:
                return problems
            if b["type"] == "check":
                checks += 1
    if kind in ("teach", "toolkit") and checks == 0:
        return ["add at least one block of type 'check' (a check every 1-2 steps)"]
    return []


#the problems of an mcq check, its option feedback is padded to one entry per option
def mcqProblems(b, where):
    options = []
    lowered = set()
    for o in b["options"]:
        options.append(o.strip())
        lowered.add(o.strip().lower())
    if not 3 <= len(options) <= 5 or "" in options or len(lowered) != len(options):
        return [f"{where} (check): mcq needs 3-5 distinct, non-empty options"]
    if not 0 <= b["correct"] < len(options):
        return [f"{where} (check): correct must be an index into options (0-{len(options) - 1})"]
    feedback = []
    for f in b["option_feedback"][:len(options)]:
        feedback.append(f.strip())
    explained = 0
    for i in range(len(feedback)):
        if feedback[i] and i != b["correct"]:
            explained += 1
    if explained < len(options) - 1:
        return [f"{where} (check): option_feedback needs one entry per option, explaining the misconception behind "
                "each wrong option"]
    while len(feedback) < len(options):
        feedback.append("")
    b["option_feedback"] = feedback
    if parseNumber(options[b["correct"]]) is not None and not b["expr"].strip():
        return [f"{where} (check): the options are numbers, so give expr: the arithmetic that computes the correct "
                "option"]
    return []


#the problems of a check block
def checkProblems(b, where):
    if len(b["prompt"].strip()) < 8:
        return [f"{where} (check): prompt too short"]
    if b["check_type"] == "mcq":
        return mcqProblems(b, where)
    if b["check_type"] == "numeric":
        if parseNumber(b["answer"]) is None:
            return [f"{where} (check): numeric answer must be a plain number"]
        if not b["expr"].strip():
            return [f"{where} (check): a numeric check needs expr: the arithmetic that computes answer"]
        return []
    if not b["rubric"] or not b["answer"].strip():
        return [f"{where} (check): a short check needs answer and rubric"]
    return []


#the problems of an exercise block, python tests are tidied and named
def exerciseProblems(b, where):
    if not b["prompt"].strip() or not b["starter"].strip() or not b["solution"].strip():
        return [f"{where} (exercise): needs prompt, starter and solution"]
    if (b["lang"] or "").lower() not in ("python", "py"):
        return []
    tests = []
    for t in b["tests"]:
        if t.strip():
            tests.append(t)
    if not tests:
        return [f"{where} (exercise): a Python exercise needs tests (assert statements)"]
    names = []
    for n in b["test_names"][:len(tests)]:
        names.append(n.strip())
    b["tests"] = tests[:8]
    named = []
    for i in range(len(b["tests"])):
        if i < len(names) and names[i]:
            named.append(names[i])
        else:
            named.append(f"check {i + 1}")
    b["test_names"] = named
    return []


#rows cut or padded to a number of columns
def fitRows(rows, width):
    out = []
    for row in rows:
        cells = list(row[:width])
        while len(cells) < width:
            cells.append("")
        out.append(cells)
    return out


#the problems of one block of a section draft
def checkBlock(b, where):
    t = b["type"]
    if t in ("md", "note", "warn", "goal") and not b["text"].strip():
        return [f"{where} ({t}): text must not be empty"]
    if t == "equation":
        if not b["tex"].strip():
            return [f"{where} (equation): tex must hold the LaTeX"]
        if not b["say"].strip():
            return [f"{where} (equation): say must read the equation aloud in words"]
    elif t == "worked":
        if not b["text"].strip() or not b["expr"].strip() or parseNumber(b["result"]) is None:
            return [f"{where} (worked): needs text, expr (arithmetic) and result (a number)"]
    elif t == "check":
        return checkProblems(b, where)
    elif t == "code":
        if not b["code"].strip():
            return [f"{where} (code): code must not be empty"]
    elif t == "table":
        if not b["columns"] or not b["rows"]:
            return [f"{where} (table): needs columns and rows"]
        b["rows"] = fitRows(b["rows"], len(b["columns"]))
    elif t == "visual" and b["visual"]["kind"] == "none":
        return [f"{where} (visual): visual.kind must be set"]
    elif t == "exercise":
        return exerciseProblems(b, where)
    return []


#the problems of a cheat sheet draft, empty rows are dropped
def checkCheatsheet(d):
    rows = []
    for row in d["rows"]:
        for cell in row:
            if cell.strip():
                rows.append(row)
                break
    d["rows"] = fitRows(rows, len(d["columns"]))
    if len(d["rows"]) < 3:
        return ["give at least 3 non-empty rows"]
    return []


#a section added by the outline repair
def outlineSection(sectionId, nav, kind, heading, lead, focus="", concepts=None):
    return {"id": sectionId, "nav": nav, "kind": kind, "heading": heading, "lead": lead, "focus": focus,
            "concepts": concepts or [], "page_start": 0, "page_end": 0, "visual_hint": "", "steps": []}


#the first section of a kind, None when there is none
def firstOfKind(sections, kind):
    for s in sections:
        if s["kind"] == kind:
            return s
    return None


#repair an outline in place, ids, order and the required sections, returns what could not be fixed
def fixOutline(o, codeLanguage="", conceptKeys=None):
    keys = conceptKeys or []
    teach = []
    for s in o["sections"]:
        if s["kind"] in teachingKinds:
            teach.append(s)
    if not 2 <= len(teach) <= 7:
        return [f"give 2-6 teaching sections (kinds teach, toolkit, code, connections); got {len(teach)}"]
    for s in teach:
        label = s["nav"] or s["id"]
        if not s["heading"].strip():
            return [f"section '{label}': heading must state the point"]
        if copiesExample(s["heading"]):
            return [f"section '{label}': the heading copies an example from the instructions; state this section's "
                    "own point"]
    if codeLanguage and firstOfKind(teach, "code") is None:
        teach.append(outlineSection(
            "code", "Code walkthrough", "code", f"In {codeLanguage.capitalize()}: the key idea as code, line by line",
            "The method from this unit as code you can run, explained line by line.",
            "A short program implementing the unit's main method, with a write-it-yourself exercise.", keys[-1:]))
    teach = teach[:7]
    cheat = firstOfKind(o["sections"], "cheatsheet")
    if cheat is None:
        cheat = outlineSection("cheatsheet", "Cheat sheet", "cheatsheet", "Cheat sheet",
                               "The facts and formulas to remember from this unit.")
    quiz = firstOfKind(o["sections"], "quiz")
    if quiz is None:
        quiz = outlineSection("quiz", "Quiz", "quiz", "Check yourself",
                              "Questions on this unit, mixed. First answers count.")
    o["sections"] = teach + [cheat, quiz]
    fixSections(o["sections"], keys)
    tags = []
    for t in o["tags"]:
        if t.strip():
            tags.append(t.strip()[:60])
    o["tags"] = tags[:4]
    return []


#unique ids, short labels, known concepts and planned step titles for every section
def fixSections(sections, keys):
    seen = set()
    for i in range(len(sections)):
        s = sections[i]
        sid = conceptKey(s["id"] or s["nav"] or f"section-{i + 1}")[:40] or f"section-{i + 1}"
        while sid in seen:
            sid = f"{sid}-{i + 1}"
        seen.add(sid)
        s["id"] = sid
        s["nav"] = (s["nav"] or s["heading"])[:40]
        if keys:
            known = []
            for k in s["concepts"]:
                c = conceptKey(k)
                if c in keys:
                    known.append(c)
            s["concepts"] = known
            if not known and s["kind"] in teachingKinds:
                s["concepts"] = [keys[min(i, len(keys) - 1)]]
        if s["page_end"] < s["page_start"]:
            s["page_end"] = s["page_start"]
        steps = []
        if s["kind"] in teachingKinds:
            for t in s["steps"]:
                if isinstance(t, str) and t.strip():
                    steps.append(re.sub(r"\s+", " ", t).strip()[:120])
        s["steps"] = steps[:4]


#the content words of a concept name, without words about how it is taught
def nameWords(name):
    out = set()
    for w in wordset(re.sub(r"[-_/]", " ", name or "")):
        if w == "q" or (w not in fillerWords and w not in genericWords and len(w) > 1):
            out.add(w)
    return out


#true when a concept name of another unit is one this unit also teaches
def ownName(words, own):
    for ow in own:
        if words <= ow or (ow and ow <= words):
            return True
    return False


#teaching sections whose heading names a concept another unit teaches, as repair notes
def outlineOverlaps(o, others, ownNames):
    own = []
    for n in ownNames:
        own.append(nameWords(n))
    notes = []
    for s in o["sections"]:
        if s["kind"] not in ("teach", "toolkit"):
            continue
        words = nameWords(f"{s['heading']} {s['nav']}")
        best = None
        for u in others:
            for c in u.get("concepts") or []:
                cw = nameWords(c)
                if not cw or not cw <= words or ownName(cw, own):
                    continue
                #the most specific name wins, discount factor over reward
                if best is None or len(cw) > best[0]:
                    best = (len(cw), c, u)
        if best is not None:
            hit = best[1]
            u = best[2]
            title = str(u.get("title") or "")[:60]
            notes.append(f"section '{(s['nav'] or s['heading'])[:40]}' teaches '{hit}', which is taught in unit "
                         f"{u.get('position')} ({title}): only mention it in one sentence inside another section and "
                         "give this section one of this unit's own concepts")
    return notes
