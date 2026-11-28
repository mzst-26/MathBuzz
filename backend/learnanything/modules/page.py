#verify and convert drafts into contract page sections, checks and exercises become rows with their keys kept here
import json
import random
import re

from ..experiences.registry import cleanExperience
from ..ai.module_drafts import teachingKinds
from ..ai.page_schema import unitPageSchema
from ..core.ids import newId
from ..core.ids import now
from ..core.schema import errorText
from ..core.schema import validate
from ..core.text import loadJson
from ..core.text import parseNumber
from ..learning.graph import conceptKey
from ..learning.mastery import difficultyScale
from ..orchestrator.curriculum import cleanField
from .codelines import mapCodeLines
from .codelines import remapLines
from .codelines import tidyCode
from .common import clipWords
from .common import cleanLang
from .common import defaultExRubric
from .common import docLabel
from .common import levels
from .common import profileOf
from .common import shortStep
from .common import tagMax
from .common import wordsOf
from .numbers import demoteWorked
from .numbers import hasCalculation
from .numbers import verifyMcqNumeric
from .numbers import verifyNumericCheck
from .numbers import verifyWorked
from .visuals import cleanVisual


#raise when a page does not fit the contract, the browser must never get a page it cannot render
def checkPage(page):
    clean, errors = validate(unitPageSchema, page)
    if errors:
        #rule 0: callers catch a bad page as a ValueError
        raise ValueError(errorText(errors))
    return clean


#code without white space, to spot a visual that repeats a code block
def squeezed(code):
    return re.sub(r"\s+", "", code)


#builds sections from drafts for one unit and writes the question and exercise rows they need
class PageBuilder:

    def __init__(self, ctx, unit, concepts, vlog, stepStart=1):
        self.ctx = ctx
        self.db = ctx.db
        self.unit = unit
        self.spaceId = unit["space_id"]
        self.concepts = concepts
        self.byKey = {}
        for c in concepts:
            self.byKey[c["key"]] = c["id"]
        for r in self.db.all("SELECT id, key FROM concepts WHERE space_id=? AND status='active'", (self.spaceId,)):
            self.byKey.setdefault(r["key"], r["id"])
        self.vlog = vlog
        self.counter = stepStart
        #question and exercise rows this builder inserted, dropped when the section is not used
        self.createdQ = set()
        self.createdX = set()
        self.docs = {}
        for r in loadJson(unit["source_refs_json"], []):
            d = self.db.one("SELECT id, filename, title FROM documents WHERE id=?", (r["document_id"],))
            if d:
                entry = dict(d)
                entry.update(r)
                self.docs[d["id"]] = entry

    #delete the rows this builder inserted, a row the student already used stays
    def dropCreated(self):
        for qid in self.createdQ:
            self.db.execute("DELETE FROM questions WHERE id=? AND NOT EXISTS (SELECT 1 FROM attempts WHERE "
                            "question_id=?)", (qid, qid))
        for xid in self.createdX:
            self.db.execute("DELETE FROM exercises WHERE id=? AND NOT EXISTS (SELECT 1 FROM exercise_attempts WHERE "
                            "exercise_id=?)", (xid, xid))
        self.createdQ.clear()
        self.createdX.clear()

    #the source tag of a section, its document and pages
    def source(self, s):
        if not self.docs:
            return None
        d = next(iter(self.docs.values()))
        a = s.get("page_start") or 0
        b = s.get("page_end") or 0
        if not a:
            a = d.get("page_start") or 0
            b = d.get("page_end") or 0
        pages = ""
        if a and (not b or b == a):
            pages = f" · p. {a}"
        elif a:
            pages = f" · pp. {a}–{b}"
        return {"label": docLabel(d.get("title") or "", d["filename"]) + pages, "document_id": d["id"],
                "page": a or None}

    #the concept id for a key, else the first known fallback, else the first concept of the unit
    def conceptFor(self, key, fallback):
        k = ""
        if key:
            k = conceptKey(key)
        if k in self.byKey:
            return self.byKey[k]
        for f in fallback:
            if f in self.byKey:
                return self.byKey[f]
        if self.concepts:
            return self.concepts[0]["id"]
        return None

    #store a question row with its key and give back the public question, None without a concept
    def question(self, conceptId, purpose, q, sectionId, stepId):
        if conceptId is None:
            return None
        qid = newId()
        options = q["options"]
        correctIndex = None
        if q["type"] == "mcq":
            random.Random(qid).shuffle(options)
            for i in range(len(options)):
                if options[i]["correct"] and correctIndex is None:
                    correctIndex = i
        data = {"type": q["type"], "prompt": q["prompt"], "options": options, "correct_index": correctIndex,
                "answer": q["answer"], "tolerance": q["tolerance"], "rubric": q["rubric"], "hint": q["hint"],
                "explanation": q["explanation"], "why_right": q["why_right"], "bloom": q["bloom"],
                "difficulty": q["difficulty"], "purpose": purpose, "unit_id": self.unit["id"],
                "section_id": sectionId, "step_id": stepId, "sources": []}
        self.db.execute("INSERT INTO questions(id, space_id, concept_id, qtype, prompt, data_json, bloom, difficulty, "
                        "created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (qid, self.spaceId, conceptId, q["type"], q["prompt"], json.dumps(data), q["bloom"],
                         difficultyScale.get(q["difficulty"], 0.0), now()))
        self.createdQ.add(qid)
        texts = []
        for o in options:
            texts.append(o["text"])
        return {"id": qid, "type": q["type"], "prompt": q["prompt"], "options": texts, "bloom": q["bloom"],
                "difficulty": q["difficulty"], "has_hint": bool(q["hint"]), "concept_id": conceptId}

    #a check block, numbers verified first
    def check(self, b, conceptId, sectionId, stepId):
        if b["check_type"] == "numeric":
            verifyNumericCheck(b, self.vlog)
        elif b["check_type"] == "mcq":
            verifyMcqNumeric(b, self.vlog)
        options = []
        tolerance = 0.0
        if b["check_type"] == "mcq":
            for i in range(len(b["options"])):
                feedback = ""
                if i < len(b["option_feedback"]):
                    feedback = b["option_feedback"][i]
                right = i == b["correct"]
                misconception = feedback[:200]
                if right:
                    misconception = ""
                    feedback = ""
                options.append({"text": b["options"][i].strip(), "correct": right, "misconception": misconception,
                                "feedback": feedback})
        elif b["check_type"] == "numeric":
            v = parseNumber(b["answer"]) or 0.0
            tolerance = max(abs(v) * 0.01, 1e-9)
        q = {"type": b["check_type"], "prompt": b["prompt"].strip(), "options": options,
             "answer": b["answer"].strip(), "tolerance": tolerance, "rubric": b["rubric"][:4],
             "hint": b["hint"].strip(),
             "explanation": b["why_right"].strip() or b["text"].strip(), "why_right": b["why_right"].strip(),
             "bloom": b["bloom"], "difficulty": b["difficulty"]}
        public = self.question(conceptId, "check", q, sectionId, stepId)
        if public:
            return {"type": "check", "question": public}
        return None

    #the code language of the module
    def moduleLang(self):
        sp = self.db.one("SELECT profile_json FROM spaces WHERE id=?", (self.spaceId,))
        if not sp:
            return ""
        lang = profileOf(sp).get("prefs", {}).get("code_language", "")
        if lang == "none":
            return ""
        return lang

    #an exercise block, its row holds the solution and the hidden tests
    def exercise(self, b, conceptId):
        lang = cleanLang(b["lang"]) or cleanLang(self.moduleLang()) or "python"
        tests = []
        if lang == "python":
            for t in b["tests"]:
                if t.strip():
                    tests.append(t)
        names = b["test_names"][:len(tests)]
        title = b["title"].strip() or "Write it yourself"
        xid = newId()
        self.db.execute("INSERT INTO exercises(id, space_id, unit_id, concept_id, lang, title, prompt, starter, "
                        "solution, tests, test_names_json, rubric_json, hint, explanation, created_at) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (xid, self.spaceId, self.unit["id"], conceptId, lang, title, b["prompt"].strip(), b["starter"],
                         b["solution"], json.dumps(tests), json.dumps(names),
                         json.dumps(b["rubric"][:5] or defaultExRubric), b["hint"].strip(),
                         (b["text"] or b["why_right"]).strip(), now()))
        self.createdX.add(xid)
        public = {"id": xid, "title": title, "prompt": b["prompt"].strip(), "lang": lang, "starter": b["starter"],
                  "runnable": lang == "python" and bool(tests), "test_names": names,
                  "has_hint": bool(b["hint"].strip()), "concept_id": conceptId or ""}
        return {"type": "exercise", "exercise": public}

    #a code block, the code tidied and its highlight and notes following the lines
    def codeBlock(self, b):
        code, lineMap = tidyCode(b["code"], b["lang"])
        groups = [(remapLines(b["highlight"], lineMap), "")]
        for note in b["notes"]:
            groups.append((remapLines(note["lines"], lineMap), note.get("match", "")))
        mapped = mapCodeLines(code, groups, self.vlog)
        notes = []
        for i in range(len(b["notes"])):
            text = b["notes"][i]["text"].strip()
            if mapped[i + 1] and text:
                notes.append({"lines": mapped[i + 1], "text": text})
        out = {"type": "code", "lang": cleanLang(b["lang"]) or "text", "code": code.rstrip(), "highlight": mapped[0],
               "notes": notes}
        if b["title"].strip():
            out["title"] = b["title"].strip()
        return out

    #one draft block verified and converted, None when it cannot be used
    def block(self, b, conceptId, sectionId, stepId):
        t = b["type"]
        if t in ("md", "note", "warn"):
            return {"type": t, "text": b["text"].strip()}
        if t == "goal":
            return {"type": "goal", "title": b["title"].strip() or "Goal link", "text": b["text"].strip()}
        if t == "equation":
            out = {"type": "equation", "tex": b["tex"].strip().strip("$"), "say": b["say"].strip()}
            terms = []
            for x in b["terms"]:
                if x["term"].strip():
                    terms.append({"term": x["term"], "meaning": x["meaning"]})
            if terms:
                out["terms"] = terms
            return out
        if t == "worked":
            if not hasCalculation(b["text"]) and not hasCalculation(b["say"]):
                #no calculation, a paragraph, and expr rewrites nothing
                return demoteWorked(b, self.vlog)
            verifyWorked(b, self.vlog)
            out = {"type": "worked", "text": b["text"].strip()}
            if b["say"].strip():
                out["say"] = b["say"].strip()
            return out
        if t == "check":
            return self.check(b, conceptId, sectionId, stepId)
        if t == "code":
            return self.codeBlock(b)
        if t == "table":
            return {"type": "table", "columns": b["columns"], "rows": b["rows"][:30]}
        if t == "visual":
            v = cleanVisual(b["visual"], self.vlog)
            if v:
                return {"type": "visual", "visual": v}
            return None
        if t == "exercise":
            return self.exercise(b, conceptId)
        if t == "experience":
            e = cleanExperience(b.get("experience"), self.vlog, getattr(self, "stepText", ""))
            if e:
                return {"type": "experience", "experience": e}
            return None
        return None

    #the blocks of a step without a code visual that repeats a code block of the same step
    def keptBlocks(self, blocks):
        codes = set()
        for b in blocks:
            if b["type"] == "code" and b["code"].strip():
                codes.add(squeezed(b["code"]))
        kept = []
        for b in blocks:
            if b["type"] == "visual" and b["visual"]["kind"] == "code" and squeezed(b["visual"]["code"]) in codes:
                continue
            kept.append(b)
        if len(kept) < len(blocks):
            self.vlog.append("dropped a code visual that repeated its step's code block")
        return kept

    #a teaching section from its outline entry and draft, scenes go after the opening block of their step
    def section(self, s, d, scenes=None):
        steps = []
        for i in range(len(d["steps"])):
            st = d["steps"][i]
            sid = f"s{self.counter}"
            self.counter += 1
            cid = self.conceptFor(st["concept"], s.get("concepts", []))
            blocks = []
            words = []
            for b in st["blocks"]:
                if b.get("type") == "md":
                    words.append(str(b.get("text", "")))
            self.stepText = " ".join(words)
            for b in self.keptBlocks(st["blocks"]):
                x = self.block(b, cid, s["id"], sid)
                if x:
                    blocks.append(x)
            if not blocks:
                continue
            if scenes and scenes.get(i):
                blocks.insert(1, {"type": "visual", "visual": scenes[i]})
            ideas = []
            for k in st["key_ideas"][:5]:
                ideas.append(cleanField(k, 80))
            steps.append({"id": sid, "level": st["level"], "title": cleanField(st["title"], 160), "blocks": blocks,
                          "key_ideas": ideas, "concept_id": cid})
        titles = []
        for st in steps:
            titles.append(shortStep(st["title"]))
        summary = cleanField(d["summary"], 240) or clipWords("; ".join(titles), 240)
        status = "failed"
        if steps:
            status = "ready"
        return {"id": s["id"], "nav": s["nav"], "kind": s["kind"], "heading": s["heading"], "lead": s.get("lead", ""),
                "source": self.source(s), "steps": steps, "panel": cleanVisual(d["panel"], self.vlog),
                "summary": summary, "status": status}

    #a section with nothing written
    def failed(self, s):
        source = None
        if s["kind"] in teachingKinds:
            source = self.source(s)
        sec = {"id": s["id"], "nav": s["nav"], "kind": s["kind"], "heading": s["heading"], "lead": s.get("lead", ""),
               "source": source, "steps": [], "panel": None, "status": "failed"}
        #a supplementary section stays marked so the queue writes it after the core
        if s.get("supplementary"):
            sec["supplementary"] = True
        return sec

    #the cheat sheet section
    def cheatsheet(self, s, d):
        lead = s.get("lead") or "The facts and formulas to remember from this unit."
        return {"id": s["id"], "nav": s["nav"], "kind": "cheatsheet", "heading": s["heading"] or "Cheat sheet",
                "lead": lead, "source": None, "steps": [], "panel": None,
                "table": {"columns": d["columns"], "rows": d["rows"]}, "status": "ready"}

    #the concept a quiz question is about, the one whose name shares most words with it
    def quizConcept(self, q, group, i):
        words = wordsOf(q["prompt"])
        best = None
        bestCount = -1
        for c in group:
            count = len(wordsOf(c["name"]) & words)
            if count > bestCount:
                best = c
                bestCount = count
        if best is not None and bestCount == 0:
            best = group[i % len(group)]
        if best:
            return best["id"]
        if self.concepts:
            return self.concepts[0]["id"]
        return None

    #the quiz section, items are a question and the concepts it was written for
    def quiz(self, s, items):
        qs = []
        for i in range(len(items)):
            q, group = items[i]
            options = []
            for o in q["options"]:
                options.append({"text": o["text"].strip(), "correct": o["correct"],
                                "misconception": o["misconception"].strip(), "feedback": ""})
            draft = {"type": q["type"], "prompt": q["prompt"].strip(), "options": options, "answer": q["answer"],
                     "tolerance": q["tolerance"], "rubric": q["rubric"], "hint": q["hint"],
                     "explanation": q["explanation"], "why_right": "", "bloom": q["bloom"],
                     "difficulty": q["difficulty"]}
            public = self.question(self.quizConcept(q, group, i), "quiz", draft, s["id"], None)
            if public:
                qs.append(public)
        status = "failed"
        if qs:
            status = "ready"
        lead = s.get("lead") or "Questions on this unit, mixed. First answers count."
        return {"id": s["id"], "nav": s["nav"], "kind": "quiz", "heading": s["heading"] or "Check yourself",
                "lead": lead, "source": None, "steps": [], "panel": None, "questions": qs, "status": status}

    #the tags of the page, sources, goals, lab and level
    def tags(self):
        tags = []
        for d in self.docs.values():
            a = d.get("page_start") or 0
            b = d.get("page_end") or 0
            pages = ""
            if a and b and b != a:
                pages = f" · pp. {a}–{b}"
            elif a:
                pages = f" · p. {a}"
            tags.append({"text": docLabel(d.get("title") or "", d["filename"]) + pages, "kind": "source"})
        for g in self.db.all("SELECT title FROM goals WHERE id IN (SELECT value FROM json_each(?))",
                             (self.unit["goal_ids_json"],)):
            tags.append({"text": clipWords(f"Feeds: {g['title']}", tagMax), "kind": "goal"})
        if self.unit["kind"] == "lab":
            tags.append({"text": "Lab", "kind": "lab"})
        sp = self.db.one("SELECT profile_json FROM spaces WHERE id=?", (self.spaceId,))
        level = None
        if sp:
            level = profileOf(sp).get("level")
        if level in levels:
            tags.append({"text": level.capitalize(), "kind": "level"})
        return tags[:6]

    #the page as soon as the outline exists, every section planned with its planned step titles
    def skeleton(self, outline):
        sections = []
        for s in outline["sections"]:
            sec = self.failed(s)
            sec["status"] = "planned"
            planned = []
            for t in (s.get("steps") or [])[:4]:
                planned.append(cleanField(t, 120))
            sec["planned_steps"] = planned
            sections.append(sec)
        page = {"title": cleanField(outline["title"], 160) or self.unit["title"], "lead": outline.get("lead", ""),
                "tags": self.tags(), "sections": sections}
        checkPage(page)
        return page
