#the creator chat, the student asks for a change and the model picks one edit, destructive ones need a confirmation
import json
import secrets
import time

from ..ai.errors import AIUnavailable
from ..ai.module_drafts import editPlanSchema
from ..ai.module_prompts import editMessages
from ..core.ids import newId
from ..core.ids import now
from ..core.text import loadJson
from ..orchestrator.curriculum import cleanField
from .common import ModuleError
from .common import NotFound
from .common import cleanLang
from .common import confirmTtl
from .common import destructive
from .common import levels
from .common import parseDue
from .common import profileOf
from .common import removalWords
from ..assistants.prompting import assistantRules
from ..assistants.prompting import withRules


#the pending confirmations that have not expired
def freshConfirms(pending):
    out = {}
    for k in pending:
        if pending[k]["created"] > time.time() - confirmTtl:
            out[k] = pending[k]
    return out


#a text in pieces for the stream
def tokenEvents(reply):
    events = []
    for i in range(0, len(reply), 24):
        events.append({"type": "token", "text": reply[i:i + 24]})
    return events


#the creator chat of the module service
class CreatorChat:

    #the messages of the creator chat
    def creatorHistory(self, spaceId):
        self.space(spaceId)
        out = []
        for r in self.db.all("SELECT * FROM messages WHERE space_id=? AND kind='creator' ORDER BY created_at",
                             (spaceId,)):
            out.append({"id": r["id"], "role": r["role"], "kind": r["kind"], "content": r["content"],
                        "concept_id": r["concept_id"], "meta": loadJson(r["meta_json"], {}),
                        "created_at": r["created_at"]})
        return out

    #store one creator message
    def saveMsg(self, spaceId, role, content, meta=None):
        mid = newId()
        self.db.execute("INSERT INTO messages(id, space_id, role, kind, content, meta_json, created_at) "
                        "VALUES (?,?,?, 'creator', ?, ?, ?)", (mid, spaceId, role, content, json.dumps(meta or {}),
                                                               now()))
        return mid

    #the module as text for the creator model
    def outlineText(self, spaceId):
        sp = self.space(spaceId)
        prof = profileOf(sp)
        lines = [f"Title: {sp['title']}", f"Level: {prof.get('level', 'unknown')}",
                 f"Code language: {prof.get('prefs', {}).get('code_language') or 'none'}", "Units:"]
        for u in self.units(spaceId):
            lines.append(f"{u['position']}. {u['title']} [{u['status']}] - {u['summary'][:140]}")
            page = loadJson(u["page_json"], None)
            if page:
                parts = []
                for s in page["sections"]:
                    parts.append(f"{s['id']} ({s['nav']})")
                lines.append("   sections: " + "; ".join(parts))
        lines.append("Goals:")
        goals = self.goalsInOrder(spaceId)
        for i in range(len(goals)):
            g = goals[i]
            due = "no date"
            if g["due_at"]:
                due = time.strftime("%Y-%m-%d", time.localtime(g["due_at"]))
            lines.append(f"{i + 1}. {g['title']} ({g['kind']}, {due})")
        return "\n".join(lines)[:6000]

    #one turn of the creator chat as stream events
    async def creator(self, spaceId, text):
        sp = self.space(spaceId)
        self.saveMsg(spaceId, "user", text)
        prof = profileOf(sp)
        if prof.get("build", {}).get("state") == "failed":
            #nothing to edit yet, the build is tried again
            prof["build"] = {"state": "queued", "error": "", "job_id": self.submitBuild(spaceId)}
            self.saveProfile(spaceId, prof)
            reply = "Building the module failed last time, so I'm trying again now."
            yield {"type": "token", "text": reply}
            yield {"type": "action", "action": {"type": "rebuild", "title": ""}}
            mid = self.saveMsg(spaceId, "assistant", reply, {"action": {"type": "rebuild"}})
            yield {"type": "done", "message_id": mid, "content": reply}
            return
        yield {"type": "status", "text": "Working out what to change"}
        try:
            messages = editMessages(self.outlineText(spaceId), text)
            messages = withRules(messages, assistantRules(self.db, spaceId, "creator"))
            plan = await self.ctx.router.askJson("edit", editPlanSchema, messages, maxTokens=1500, temperature=0.2)
        except AIUnavailable as error:
            yield {"type": "error", "text": str(error)}
            return
        yield {"type": "status", "text": ""}
        try:
            if plan["action"] in destructive:
                #nothing changes until the student confirms
                action = self.propose(spaceId, plan, text)
                reply = f"{action['title']} {action['detail']} Confirm to go ahead."
            else:
                action = await self.applyEdit(spaceId, plan, text)
                reply = cleanField(plan["reply"], 1200) or "Done."
        except ModuleError as error:
            action = {"type": "none", "error": error.message}
            reply = f"I couldn't do that: {error.message}"
        for event in tokenEvents(reply):
            yield event
        yield {"type": "action", "action": action}
        mid = self.saveMsg(spaceId, "assistant", reply, {"action": action})
        yield {"type": "done", "message_id": mid, "content": reply}

    #a destructive edit becomes a confirmation with a single use token for ten minutes and this module only
    #removal also needs the own words of the student
    def propose(self, spaceId, plan, request):
        if plan["action"] in ("remove_unit", "remove_goal") and not removalWords.search(request):
            raise ModuleError("I only remove units or goals when you ask me to remove, delete or drop them")
        if plan["action"] == "remove_goal":
            g = self.goalByNumber(spaceId, plan["goal"])
            planned = {"type": "remove_goal", "goal_id": g["id"], "title": g["title"]}
            title = f"Remove goal {plan['goal']} “{g['title']}”?"
            detail = "The goal and its deadline are removed; the units stay."
        else:
            u = self.unitByNumber(spaceId, plan["unit"])
            planned = {"type": plan["action"], "unit_id": u["id"], "title": u["title"]}
            if plan["action"] == "remove_unit":
                title = f"Remove unit {u['position']} “{u['title']}”?"
                detail = "Its page, checks, exercises and your ratings for it are deleted."
            else:
                title = f"Rewrite unit {u['position']} “{u['title']}”?"
                detail = "The current page is replaced by a new one; your earlier answers stay in your history."
        token = secrets.token_urlsafe(18)
        prof = profileOf(self.space(spaceId))
        pending = freshConfirms(prof.get("pending_confirms", {}))
        pending[token] = {"plan": plan, "request": request[:4000], "created": time.time(), "title": title}
        prof["pending_confirms"] = pending
        self.saveProfile(spaceId, prof)
        return {"type": "confirm", "token": token, "title": title, "detail": detail, "planned": planned}

    #take a confirmation token, it can be used once
    def takeToken(self, spaceId, token):
        prof = profileOf(self.space(spaceId))
        pending = prof.get("pending_confirms", {})
        item = None
        if isinstance(token, str):
            item = pending.pop(token, None)
        prof["pending_confirms"] = freshConfirms(pending)
        self.saveProfile(spaceId, prof)
        if not item or item["created"] <= time.time() - confirmTtl:
            raise NotFound("expired")
        return item

    #apply a confirmed edit
    async def confirm(self, spaceId, token):
        item = self.takeToken(spaceId, token)
        action = await self.applyEdit(spaceId, item["plan"], item["request"])
        self.saveMsg(spaceId, "assistant", f"Done: {item['title'].rstrip('?')}.", {"action": action})
        return {"ok": True, "actions": [action]}

    #drop a pending edit
    def cancel(self, spaceId, token):
        try:
            self.takeToken(spaceId, token)
        except NotFound:
            pass
        return {"ok": True}

    #the goals in the order the creator numbers them
    def goalsInOrder(self, spaceId):
        return self.db.all("SELECT * FROM goals WHERE space_id=? ORDER BY created_at, rowid", (spaceId,))

    def goalByNumber(self, spaceId, n):
        goals = self.goalsInOrder(spaceId)
        if not 1 <= n <= len(goals):
            raise ModuleError(f"there is no goal {n} (the module has {len(goals)} goals)")
        return goals[n - 1]

    def unitByNumber(self, spaceId, n):
        units = self.units(spaceId)
        for u in units:
            if u["position"] == n:
                return u
        raise ModuleError(f"there is no unit {n} (the module has {len(units)} units)")

    #apply one edit of the creator
    async def applyEdit(self, spaceId, plan, request):
        self.space(spaceId)
        instructions = plan["instructions"].strip() or request
        a = plan["action"]
        if a == "add_unit":
            return await self.addUnit(spaceId, plan, instructions)
        if a == "remove_unit":
            return self.removeUnit(spaceId, plan)
        if a == "update_unit":
            u = self.unitByNumber(spaceId, plan["unit"])
            title = cleanField(plan["title"], 120) or u["title"]
            short = u["short"]
            if plan["title"].strip():
                short = title[:32]
            self.db.execute("UPDATE units SET title=?, short=?, summary=?, updated_at=? WHERE id=?",
                            (title, short, cleanField(plan["summary"], 400) or u["summary"], now(), u["id"]))
            return {"type": "update_unit", "unit_id": u["id"], "title": title}
        if a in ("update_goal", "remove_goal"):
            return self.editGoal(spaceId, plan)
        if a == "regenerate_unit":
            u = self.unitByNumber(spaceId, plan["unit"])
            await self.regenerate(u["id"], instructions)
            return {"type": "regenerate_unit", "unit_id": u["id"], "title": u["title"]}
        if a == "regenerate_section":
            return await self.regenerateSection(spaceId, plan, instructions)
        if a == "add_goal":
            return self.addGoal(spaceId, plan)
        if a == "set_pref":
            return self.setPref(spaceId, plan)
        if a == "rename_module":
            title = cleanField(plan["title"], 80)
            if not title:
                raise ModuleError("the new title is empty")
            self.db.execute("UPDATE spaces SET title=?, updated_at=? WHERE id=?", (title, now(), spaceId))
            return {"type": "rename_module", "title": title}
        return {"type": "answer", "title": ""}

    #a new unit at the end of the module, planned and written by the queue
    async def addUnit(self, spaceId, plan, instructions):
        title = cleanField(plan["title"], 120)
        if not title:
            raise ModuleError("the new unit needs a title")
        concepts = self.newUnitConcepts(plan, title)
        row = self.db.one("SELECT COALESCE(MAX(position), 0) AS p FROM units WHERE space_id=?", (spaceId,)) or {}
        position = (row["p"] or 0) + 1
        uid = newId()
        goalIds = []
        for g in self.goals(spaceId):
            if g["status"] == "open":
                goalIds.append(g["id"])
        goalIds = goalIds[:1]
        self.db.execute(
            "INSERT INTO units(id, space_id, position, title, short, kind, summary, status, goal_ids_json, "
            "instructions, requested_at, created_at, updated_at) VALUES (?,?,?,?,?, 'lesson', ?, 'planned', ?,?,?,?,?)",
            (uid, spaceId, position, title, title[:32], cleanField(plan["summary"], 400) or f"A unit on {title}.",
             json.dumps(goalIds), cleanField(instructions, 2000), now(), now(), now()))
        for gid in goalIds:
            g = self.db.one("SELECT unit_ids_json FROM goals WHERE id=?", (gid,))
            ids = loadJson(g["unit_ids_json"], [])
            ids.append(uid)
            self.db.execute("UPDATE goals SET unit_ids_json=? WHERE id=?", (json.dumps(ids), gid))
        await self.attachConcepts(spaceId, [(uid, position - 1, concepts)])
        self.kick()
        return {"type": "add_unit", "unit_id": uid, "title": title}

    #remove a unit, the others are numbered again and goals forget it
    def removeUnit(self, spaceId, plan):
        u = self.unitByNumber(spaceId, plan["unit"])
        self.db.execute("DELETE FROM units WHERE id=?", (u["id"],))
        units = self.units(spaceId)
        for i in range(len(units)):
            self.db.execute("UPDATE units SET position=? WHERE id=?", (i + 1, units[i]["id"]))
        for g in self.goalsInOrder(spaceId):
            ids = []
            for x in loadJson(g["unit_ids_json"], []):
                if x != u["id"]:
                    ids.append(x)
            self.db.execute("UPDATE goals SET unit_ids_json=? WHERE id=?", (json.dumps(ids), g["id"]))
        return {"type": "remove_unit", "unit_id": u["id"], "title": u["title"]}

    #change or remove a goal
    def editGoal(self, spaceId, plan):
        g = self.goalByNumber(spaceId, plan["goal"])
        if plan["action"] == "remove_goal":
            self.db.execute("DELETE FROM goals WHERE id=?", (g["id"],))
            for u in self.units(spaceId):
                ids = []
                for x in loadJson(u["goal_ids_json"], []):
                    if x != g["id"]:
                        ids.append(x)
                self.db.execute("UPDATE units SET goal_ids_json=? WHERE id=?", (json.dumps(ids), u["id"]))
            return {"type": "remove_goal", "goal_id": g["id"], "title": g["title"]}
        title = cleanField(plan["title"], 120) or g["title"]
        due = g["due_at"]
        if plan["goal_due"].strip():
            due = parseDue(plan["goal_due"])
        kind = g["kind"]
        if plan["goal_kind"] != "milestone":
            kind = plan["goal_kind"]
        self.db.execute("UPDATE goals SET title=?, due_at=?, kind=?, description=? WHERE id=?",
                        (title, due, kind, cleanField(plan["summary"], 600) or g["description"], g["id"]))
        return {"type": "update_goal", "goal_id": g["id"], "title": title}

    #rewrite one section, found by its id or a word of its label
    async def regenerateSection(self, spaceId, plan, instructions):
        u = self.unitByNumber(spaceId, plan["unit"])
        page = loadJson(u["page_json"], None) or {"sections": []}
        want = plan["section"].strip().lower()
        sec = None
        for s in page["sections"]:
            if s["id"] == want:
                sec = s
                break
        if sec is None and want:
            for s in page["sections"]:
                if want in s["nav"].lower() or want in s["heading"].lower():
                    sec = s
                    break
        if sec is None:
            raise ModuleError(f"unit {plan['unit']} has no section called “{plan['section']}”")
        await self.regenerate(u["id"], instructions, sec["id"])
        return {"type": "regenerate_section", "unit_id": u["id"], "section_id": sec["id"], "title": sec["nav"]}

    #a new goal fed by every unit
    def addGoal(self, spaceId, plan):
        title = cleanField(plan["title"], 120)
        if not title:
            raise ModuleError("the goal needs a title")
        gid = newId()
        unitIds = []
        for u in self.units(spaceId):
            unitIds.append(u["id"])
        self.db.execute("INSERT INTO goals(id, space_id, title, kind, description, due_at, status, unit_ids_json, "
                        "created_at) VALUES (?,?,?,?,?,?, 'open', ?, ?)",
                        (gid, spaceId, title, plan["goal_kind"], cleanField(plan["summary"], 600),
                         parseDue(plan["goal_due"]), json.dumps(unitIds), now()))
        return {"type": "add_goal", "goal_id": gid, "title": title}

    #set the code language or the level
    def setPref(self, spaceId, plan):
        prof = profileOf(self.space(spaceId))
        key = plan["pref_key"]
        if key == "code_language":
            value = cleanLang(plan["pref_value"])
        elif key == "level" and plan["pref_value"].lower() in levels:
            value = plan["pref_value"].lower()
            prof["level"] = value
        else:
            raise ModuleError("I can set the code language or the level")
        if not value:
            raise ModuleError("that value isn't valid")
        prof.setdefault("prefs", {})[key] = value
        self.saveProfile(spaceId, prof)
        return {"type": "set_pref", "key": key, "value": value, "title": f"{key.replace('_', ' ')}: {value}"}
