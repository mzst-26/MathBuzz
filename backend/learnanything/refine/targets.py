#choosing what to improve next, struggles first, then weak sections, then course order with a back off
import json
import re
import time

from ..ai.refine_schema import passKinds
from ..db import now
from .bridge import teachingKinds
from .settings import hardCap
from .settings import readJson
from .settings import viewSeconds


#one section and one kind of improvement chosen for the next job
class Target:

    def __init__(self, unitId, spaceId, sectionId, heading, kind, signals=None, struggle=0, chain=""):
        self.unitId = unitId
        self.spaceId = spaceId
        self.sectionId = sectionId
        self.heading = heading
        self.kind = kind
        self.signals = signals or []
        self.struggle = struggle
        self.chain = chain


#the meta key of a learners improvement request for one section
def requestKey(unitId, sectionId):
    return f"improveRequest:{unitId}:{sectionId}"


#the learners request for a section as a signal line, empty when there is none
def requestSignal(db, unitId, sectionId):
    raw = db.getMeta(requestKey(unitId, sectionId))
    if not raw:
        return ""
    try:
        hint = json.loads(raw)
    except ValueError:
        return ""
    line = "the learner asked for this section to be improved"
    if hint.get("note"):
        line += f": {str(hint['note'])[:300]}"
    if hint.get("text"):
        line += f" (about: {str(hint['text'])[:200]})"
    return line


#quality signals visible in a stored section, cheap and deterministic
def sectionWeaknesses(section, lang):
    out = []
    steps = section.get("steps") or []
    panel = section.get("panel")
    kinds = []
    visuals = []
    for step in steps:
        for block in step.get("blocks") or []:
            kinds.append(block.get("type"))
            if block.get("type") == "visual":
                visuals.append(block.get("visual") or {})
    if section.get("kind") in ("teach", "toolkit", "connections"):
        if not panel:
            out.append("no figure beside the steps")
        elif panel.get("kind") in ("cards", "sequence", "table"):
            out.append(f"a plain {panel.get('kind')} panel")
        scenes = []
        for visual in visuals:
            if visual.get("kind") == "scene":
                scenes.append(visual)
        if not scenes:
            out.append("no animated picture")
        else:
            for scene in scenes:
                if scene.get("recipe") == "key-point":
                    out.append("a generic key-point picture")
                    break
        if "equation" in kinds and "worked" not in kinds:
            out.append("an equation without a worked example")
        if kinds.count("check") * 2 < len(steps):
            out.append("few checks")
        bare = 0
        for step in steps:
            useful = False
            for block in step.get("blocks") or []:
                if block.get("type") in ("visual", "worked", "table", "code"):
                    useful = True
            if not useful:
                bare += 1
        if bare > 1:
            out.append("steps that are only text")
    if (lang or "") == "python" and reviewOnlyExercise(steps):
        out.append("a review-only exercise")
    return out


#true when a step holds an exercise that cannot run its tests
def reviewOnlyExercise(steps):
    for step in steps:
        for block in step.get("blocks") or []:
            if block.get("type") == "exercise" and not (block.get("exercise") or {}).get("runnable"):
                return True
    return False


#the improvement kinds that make sense for a section
def applicableKinds(section, lang):
    kind = section.get("kind")
    out = []
    if kind in teachingKinds:
        out.append("explain")
    if kind in ("teach", "toolkit", "connections"):
        out += ["design", "checks"]
    hasCode = kind == "code" or (section.get("panel") or {}).get("kind") == "code"
    for step in section.get("steps") or []:
        for block in step.get("blocks") or []:
            if block.get("type") in ("code", "exercise"):
                hasCode = True
    if lang and hasCode:
        out.append("code")
    return out


#true when the student went back to an earlier version of this chain and has not asked for improvements again
def studentKept(hist, chain):
    lastRestore = 0.0
    lastAllow = 0.0
    for row in hist:
        if row["chain"] != chain:
            continue
        if row["pass_kind"] == "restore":
            lastRestore = max(lastRestore, row["created_at"])
        if row["pass_kind"] == "allow":
            lastAllow = max(lastAllow, row["created_at"])
    return lastRestore > lastAllow


#the accepted passes of one kind in one chain
def acceptedRows(hist, chain, kind):
    rows = []
    for row in hist:
        if row["accepted"] and row["pass_kind"] == kind and row["chain"] == chain and row["rev"] is not None:
            rows.append(row)
    return rows


#the code language of a module profile, an empty text when there is none
def codeLanguageOf(profile):
    lang = str((profile.get("prefs") or {}).get("code_language") or "")
    if lang in ("none", "auto"):
        return ""
    return lang


#mixin of the improver that reads the database and picks the next section
class Picker:

    #every row of the revision table by unit and section, oldest first
    def history(self):
        out = {}
        sql = ("SELECT unit_id, section_id, pass_kind, accepted, reason, created_at, chain, rev, scores_json "
               "FROM section_revisions ORDER BY created_at")
        for row in self.db.all(sql):
            out.setdefault((row["unit_id"], row["section_id"]), []).append(row)
        return out

    #the time after which a pass kind may be tried again on a section
    def nextOk(self, hist, kind):
        rows = []
        for row in hist:
            if row["pass_kind"] == kind:
                rows.append(row)
        if not rows:
            return 0.0
        fails = 0
        nothing = False
        for row in reversed(rows):
            if row["accepted"]:
                break
            fails += 1
            nothing = nothing or row["reason"].startswith("nothing worth")
        if not fails:
            return rows[-1]["created_at"] + self.settleSeconds
        base = self.backoffSeconds
        if nothing:
            base = self.nothingSeconds
        return rows[-1]["created_at"] + min(self.maxBackoffSeconds, base * 2 ** (fails - 1))

    #per section, what the student struggled with, the latest rating Shaky or Lost, explanations not there yet and
    #wrong answers to its checks
    def struggles(self, unit, page):
        where = {}
        for section in page.get("sections") or []:
            for step in section.get("steps") or []:
                where[step["id"]] = section["id"]
        out = {}
        latest = {}
        sql = ("SELECT step_id, kind, value, verdict FROM step_events WHERE unit_id=? AND kind IN "
               "('rating', 'explain') ORDER BY created_at")
        for event in self.db.all(sql, (unit["id"],)):
            if event["kind"] == "rating":
                latest[event["step_id"]] = event["value"]
            elif event["verdict"] == "not_yet" and event["step_id"] in where:
                out.setdefault(where[event["step_id"]], []).append("an explanation that was not there yet")
        for stepId in latest:
            if latest[stepId] in ("shaky", "lost") and stepId in where:
                out.setdefault(where[stepId], []).append(f"a step rated {latest[stepId].capitalize()}")
        sql = ("SELECT q.data_json, a.score FROM attempts a JOIN questions q ON q.id = a.question_id "
               "WHERE q.space_id=? AND json_extract(q.data_json, '$.unit_id')=?")
        for row in self.db.all(sql, (unit["space_id"], unit["id"])):
            data = readJson(row["data_json"], {})
            if row["score"] < 0.5 and data.get("section_id"):
                out.setdefault(data["section_id"], []).append("a check answered wrongly")
        return out

    #per section, how many scenes of its explainer video had to be redone
    def videoRedos(self, unitId):
        sql = ("SELECT v.section_id, COUNT(*) AS n FROM video_scenes s JOIN videos v ON v.id = s.video_id "
               "WHERE v.unit_id=? AND (s.spec_source='fallback' OR s.issues_json LIKE '%redo%') "
               "GROUP BY v.section_id")
        try:
            rows = self.db.all(sql, (unitId,))
        except Exception:
            #a missing table in an old database is no signal
            return {}
        out = {}
        for row in rows:
            out[row["section_id"]] = row["n"]
        return out

    #sections with a worked example the verifier demoted, the latest section_written event carries its verify log
    def verifyNotes(self, spaceId, unitId, page):
        out = {}
        latest = {}
        sql = ("SELECT payload_json FROM events WHERE space_id=? AND kind='section_written' AND "
               "json_extract(payload_json, '$.unit')=? ORDER BY id")
        for event in self.db.all(sql, (spaceId, unitId)):
            payload = readJson(event["payload_json"], {})
            if payload.get("section") and payload.get("ok", True):
                latest[payload["section"]] = payload.get("verify") or []
        for sectionId in latest:
            for line in latest[sectionId]:
                if "shown as a paragraph" in str(line):
                    out.setdefault(sectionId, []).append("a worked example without a calculation")
                    break
        self.verifyNotesOldPages(spaceId, unitId, page, out)
        return out

    #pages written before 21 Nov keep the verify log in the unit_ready event, matched to a section by text
    def verifyNotesOldPages(self, spaceId, unitId, page, out):
        sql = ("SELECT payload_json FROM events WHERE space_id=? AND kind='unit_ready' AND "
               "json_extract(payload_json, '$.unit')=? ORDER BY id DESC LIMIT 1")
        event = self.db.one(sql, (spaceId, unitId))
        payload = {}
        if event:
            payload = readJson(event["payload_json"], {})
        for line in payload.get("verify") or []:
            match = re.search(r"shown as a paragraph: '(.{12,60})", str(line))
            if not match:
                continue
            snippet = match.group(1).rstrip("'")[:40]
            for section in page.get("sections") or []:
                if section["id"] in out:
                    continue
                if self.sectionHasText(section, snippet):
                    out.setdefault(section["id"], []).append("a worked example without a calculation")

    #true when a block of the section holds the text
    def sectionHasText(self, section, snippet):
        for step in section.get("steps") or []:
            for block in step.get("blocks") or []:
                if snippet in (block.get("text") or ""):
                    return True
        return False

    #the section the student is looking at now, the unit page polls send viewing, it is left alone
    def viewing(self):
        scheduler = getattr(self.ctx, "scheduler", None)
        view = None
        if scheduler is not None:
            view = getattr(scheduler, "viewing", None)
        if view and time.time() - float(view.get("at") or 0) < viewSeconds:
            return view
        return None

    #the pass kinds to try first for a section, from the struggles and weaknesses
    def preferredKinds(self, struggles, weak):
        pref = []
        worked = False
        for text in weak:
            if "worked" in text:
                worked = True
        if struggles or worked:
            pref.append("explain")
        for text in weak:
            for word in ("figure", "panel", "picture", "only text"):
                if word in text and "design" not in pref:
                    pref.append("design")
        for text in weak:
            if "exercise" in text and "code" not in pref:
                pref.append("code")
        if "few checks" in weak:
            pref.append("checks")
        return pref + list(passKinds)

    #the kind to try on a section and the key that ranks the section, None when nothing is due
    def sectionCandidate(self, unit, section, index, info, hist, moment):
        chain = section.get("chain", "")
        if studentKept(hist, chain):
            return None
        won = []
        for row in hist:
            if row["accepted"] and row["pass_kind"] in passKinds:
                won.append(row)
        asked = requestSignal(self.db, unit["id"], section["id"])
        if won and moment < won[-1]["created_at"] + self.sectionGap and not asked:
            return None
        ready = []
        for kind in applicableKinds(section, info["lang"]):
            if len(acceptedRows(hist, chain, kind)) < hardCap and moment >= self.nextOk(hist, kind):
                ready.append(kind)
        if not ready:
            return None
        weak = sectionWeaknesses(section, info["lang"])
        if not acceptedRows(hist, chain, "explain"):
            weak = weak + info["notes"].get(section["id"], [])
        if info["redos"].get(section["id"]):
            weak = weak + ["the explainer video's critic asked for a redo"]
        struggles = info["struggles"].get(section["id"], [])
        pref = self.preferredKinds(struggles, weak)
        kind = self.firstKind(ready, pref, hist)
        lastAny = 0.0
        for row in hist:
            lastAny = max(lastAny, row["created_at"])
        if asked:
            struggles = [asked] + struggles
        #a learners request goes before every other section
        first = 1
        if asked:
            first = 0
        key = (first, -min(len(struggles), 9), -len(weak), lastAny, unit["sc"], unit["position"], index)
        target = Target(unit["id"], unit["space_id"], section["id"],
                        section.get("heading") or section.get("nav") or "", kind, (struggles + weak)[:8],
                        len(struggles), chain)
        return key, target

    #the ready kind tried least recently, ties go to the preferred order
    def firstKind(self, ready, pref, hist):
        best = None
        for kind in ready:
            last = 0.0
            for row in hist:
                if row["pass_kind"] == kind:
                    last = max(last, row["created_at"])
            rank = (last, pref.index(kind))
            if best is None or rank < best[0]:
                best = (rank, kind)
        return best[1]

    #the next section to improve, None when nothing is due
    def pickTarget(self):
        history = self.history()
        moment = now()
        view = self.viewing()
        best = None
        sql = ("SELECT u.id, u.space_id, u.position, u.page_json, s.profile_json, s.created_at AS sc "
               "FROM units u JOIN spaces s ON s.id = u.space_id WHERE u.status='ready' "
               "ORDER BY s.created_at, u.position")
        for unit in self.db.all(sql):
            profile = readJson(unit["profile_json"], {})
            page = readJson(unit["page_json"], None)
            if not profile.get("module") or profile.get("builtin") or not page:
                continue
            info = {"lang": codeLanguageOf(profile), "struggles": self.struggles(unit, page),
                    "redos": self.videoRedos(unit["id"]), "notes": self.verifyNotes(unit["space_id"], unit["id"], page)}
            sections = page.get("sections") or []
            for index in range(len(sections)):
                section = sections[index]
                if section.get("kind") not in teachingKinds or section.get("status") != "ready":
                    continue
                if not section.get("steps"):
                    continue
                if view and view.get("unit_id") == unit["id"] and view.get("section_id") == section["id"]:
                    continue
                hist = history.get((unit["id"], section["id"]), [])
                found = self.sectionCandidate(unit, section, index, info, hist, moment)
                if found is not None and (best is None or found[0] < best[0]):
                    best = found
        if best is None:
            return None
        #the request is used once
        picked = best[1]
        key = requestKey(picked.unitId, picked.sectionId)
        if self.db.getMeta(key):
            self.db.setMeta(key, "")
        return picked
