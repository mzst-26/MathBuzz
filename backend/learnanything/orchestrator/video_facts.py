#the facts of an explainer video, the page supplies them, this turns a stored section into units a planner can read
import hashlib
import json
import re

from .video_numbers import Allowed
from .video_numbers import answerHits
from .video_numbers import badNumbers
from .video_numbers import clip
from .video_numbers import closeTo
from .video_numbers import echoesNote
from .video_numbers import fluency
from .video_numbers import noteDirectives
from .video_numbers import normWords
from .video_numbers import numberAllowed
from .video_numbers import numberPattern
from .video_numbers import numberTokens
from .video_numbers import numberValues
from .video_numbers import sharesRun
from .video_numbers import splitSentences
from .video_numbers import symbolPattern
from .video_numbers import symbolsOf

markdownMarks = re.compile(r"\*\*|__|`|\[(p\.|pp\.)[^\]]*\]")
#the kinds of text block that carry the words of a step
textBlocks = ("md", "note", "warn", "goal")


#markdown turned into plain text, maths between dollars stays as written
def plain(s):
    t = markdownMarks.sub("", str(s or ""))
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"^#+\s*", "", t, flags=re.M)
    return re.sub(r"[ \t]+", " ", t).strip()


#the words of a visual, its title, caption and the texts of its parts
def visualText(v):
    if not v:
        return ""
    parts = [v.get("title", ""), v.get("caption", "")]
    for n in v.get("nodes") or []:
        parts.append(f"{n.get('label', '')}")
    for c in (v.get("cards") or []) + (v.get("steps") or []):
        parts.append(f"{c.get('title', '')}: {c.get('text', '')}")
    for it in v.get("items") or []:
        parts.append(it.get("text", ""))
    for b in v.get("bars") or []:
        parts.append(f"{b.get('label', '')} {b.get('value', '')}")
    if v.get("columns"):
        parts.append(" | ".join(v["columns"]))
    for r in v.get("rows") or []:
        parts.append(" | ".join(map(str, r)))
    for s in v.get("series") or []:
        parts.append(s.get("label", ""))
    out = []
    for p in parts:
        if p:
            out.append(plain(p))
    return " ".join(out).strip()


#the unit of a step, its title and the text of its text blocks
def stepUnit(st, sid):
    texts = []
    for b in st.get("blocks", []):
        if b.get("type") in textBlocks:
            t = plain(b.get("text"))
            if t:
                texts.append(t)
    return {"uid": sid, "kind": "step", "title": plain(st.get("title")), "text": " ".join(texts),
            "level": st.get("level", ""), "step": sid, "key_ideas": list(st.get("key_ideas") or [])[:5]}


#the table text, its header row and the first twelve rows
def tableText(b):
    lines = [" | ".join(map(str, b.get("columns") or []))]
    for r in (b.get("rows") or [])[:12]:
        lines.append(" | ".join(map(str, r)))
    return "\n".join(lines)


#the unit of one block of a step, or None when the block has nothing to explain
def blockUnit(b, uid, sid):
    t = b.get("type")
    if t == "equation":
        terms = []
        for x in b.get("terms") or []:
            terms.append({"term": x.get("term", ""), "meaning": x.get("meaning", "")})
        return {"uid": uid, "kind": "eq", "text": str(b.get("tex") or ""), "say": str(b.get("say") or ""),
                "terms": terms, "step": sid}
    if t == "worked":
        return {"uid": uid, "kind": "work", "text": plain(b.get("text")), "say": str(b.get("say") or ""), "step": sid}
    if t == "table":
        rows = []
        for r in (b.get("rows") or [])[:12]:
            row = []
            for c in r:
                row.append(str(c))
            rows.append(row)
        cols = []
        for c in b.get("columns") or []:
            cols.append(str(c))
        return {"uid": uid, "kind": "table", "columns": cols, "rows": rows, "text": tableText(b), "step": sid}
    if t == "code":
        notes = []
        for n in b.get("notes") or []:
            notes.append(plain(n.get("text")))
        text = str(b.get("code") or "")[:1200]
        if " ".join(notes):
            text += "\nNotes: " + " ".join(notes)
        return {"uid": uid, "kind": "code", "text": text, "step": sid}
    if t == "check" and b.get("question"):
        return {"uid": uid, "kind": "check", "text": plain(b["question"].get("prompt")), "step": sid}
    if t == "visual" and b.get("visual"):
        vt = visualText(b["visual"])
        if vt:
            return {"uid": uid, "kind": "figure", "text": vt, "step": sid}
    if t == "exercise" and b.get("exercise"):
        return {"uid": uid, "kind": "check", "text": plain(b["exercise"].get("prompt"))[:400], "step": sid}
    return None


#the section or one step as units, uids are short and stable within the content, such as s3, s3b2 and panel
def contentUnits(section, stepId=None):
    units = []
    for st in section.get("steps") or []:
        if stepId and st.get("id") != stepId:
            continue
        sid = str(st.get("id", ""))
        units.append(stepUnit(st, sid))
        blocks = st.get("blocks", [])
        for i in range(len(blocks)):
            unit = blockUnit(blocks[i], f"{sid}b{i + 1}", sid)
            if unit is not None:
                units.append(unit)
    if not stepId:
        vt = visualText(section.get("panel"))
        if vt:
            units.append({"uid": "panel", "kind": "figure", "text": vt, "step": ""})
    return units


#a short hash of the units, a video is stale when the page changed after it
def contentHash(section, stepId):
    return hashlib.sha256(json.dumps(contentUnits(section, stepId), sort_keys=True).encode()).hexdigest()[:16]


#the line of one unit as the planner reads it, with its id in brackets
def unitLine(u):
    k = u["kind"]
    uid = u["uid"]
    t = u.get("text", "")
    say = ""
    if u.get("say"):
        say = f"  (read aloud: {u['say']})"
    if k == "step":
        line = f"[{uid}] step: {u.get('title', '')}"
        if t:
            line += f"\n{t}"
        return line
    if k == "eq":
        terms = []
        for x in u.get("terms") or []:
            if x.get("term"):
                terms.append(f"{x['term']} = {x['meaning']}")
        extra = ""
        if terms:
            extra = f"  (terms: {'; '.join(terms)})"
        return f"[{uid}] equation: {t}" + say + extra
    if k == "work":
        return f"[{uid}] worked example: {t}" + say
    if k == "table":
        return f"[{uid}] table (columns separated by |):\n{t}"
    if k == "check":
        return (f"[{uid}] question the page asks the student (it exists; never answer it, never ask it again "
                f"and never use its numbers): {t}")
    if k == "code":
        return f"[{uid}] code:\n{t}"
    if k == "figure":
        return f"[{uid}] figure on the page: {t[:400]}"
    if t:
        return f"[{uid}] {t}"
    return ""


#the content as the planner reads it, with the ids it can cite
def sectionText(lead, units, maxChars=7000):
    lines = []
    if lead:
        lines.append(plain(lead))
    for u in units:
        lines.append(unitLine(u))
    kept = []
    for x in lines:
        if x:
            kept.append(x)
    s = "\n".join(kept)
    if len(s) > maxChars:
        s = s[:maxChars].rsplit(" ", 1)[0] + " …"
    return s


#all the text of the content, a number only in a check prompt is the question own data, so it is left out here
def factText(lead, units, title=""):
    kept = []
    for u in units:
        if u.get("kind") != "check":
            kept.append(u)
    return allText(lead, kept, title)


#all the text of some units with the title and the lead
def allText(lead, units, title=""):
    parts = [title, lead]
    for u in units:
        parts.extend([u.get("title", ""), u.get("text", ""), u.get("say", "")])
        for x in u.get("terms") or []:
            parts.append(f"{x.get('term', '')} {x.get('meaning', '')}")
    out = []
    for p in parts:
        if p:
            out.append(p)
    return "\n".join(out)
