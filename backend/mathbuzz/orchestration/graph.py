#the course graph, what each section teaches and uses, so a small agent can see what is done, what is left and
#what the section connects to, without ever reading the pages themselves
import json

maxNodes = 500


class CourseGraph:

    def __init__(self, db, spaceId):
        self.db = db
        self.key = "orch.graph." + spaceId
        raw = db.getMeta(self.key)
        data = {}
        if raw:
            try:
                data = json.loads(raw)
            except ValueError:
                data = {}
        self.nodes = data.get("nodes", {})
        self.edges = data.get("edges", [])

    #write the graph back, old nodes fall away when it grows too large
    def save(self):
        if len(self.nodes) > maxNodes:
            keys = list(self.nodes)
            for k in keys[:len(keys) - maxNodes]:
                del self.nodes[k]
        self.db.setMeta(self.key, json.dumps({"nodes": self.nodes, "edges": self.edges}))

    def addNode(self, nodeId, kind, label, **extra):
        node = {"k": kind, "l": label[:80]}
        node.update(extra)
        self.nodes[nodeId] = node

    def addEdge(self, a, rel, b):
        edge = [a, rel, b]
        if edge not in self.edges:
            self.edges.append(edge)

    #the plan of a unit, every planned section with its asset hints and its concepts
    def plan(self, unitId, sections):
        previous = ""
        for s in sections:
            sid = "s:" + s["id"]
            self.addNode(sid, "section", s["heading"], unit=unitId, state="planned", assets=[])
            self.addEdge(sid, "in", "u:" + unitId)
            if previous:
                self.addEdge(sid, "follows", previous)
            previous = sid
            for c in s.get("concepts", []):
                self.addNode("c:" + c, "concept", c)
                self.addEdge(sid, "teaches", "c:" + c)
        self.save()

    #a written section and the assets it used
    def done(self, sectionId, assets):
        node = self.nodes.get("s:" + sectionId)
        if node is None:
            return
        node["state"] = "done"
        node["assets"] = assets[:8]
        self.save()

    #the assets used by the last few sections of a unit, to keep a course varied
    def recentAssets(self, unitId, most=3):
        found = []
        for nodeId in self.nodes:
            n = self.nodes[nodeId]
            if n["k"] == "section" and n.get("unit") == unitId and n.get("state") == "done":
                found.append(n.get("assets", []))
        out = []
        for assets in found[-most:]:
            out.extend(assets)
        return out

    #sections that teach a concept this section also teaches, earlier ones first
    def related(self, sectionId, most=3):
        mine = []
        for a, rel, b in self.edges:
            if a == "s:" + sectionId and rel == "teaches":
                mine.append(b)
        out = []
        for a, rel, b in self.edges:
            if rel == "teaches" and b in mine and a != "s:" + sectionId and a not in out:
                out.append(a)
        labels = []
        for a in out[:most]:
            labels.append(self.nodes[a]["l"] + " (" + self.nodes[a].get("state", "") + ")")
        return labels

    #a few lines for a prompt, what is done, what is left, what it connects to, at most about 500 characters
    def digest(self, unitId, sectionId):
        done = []
        left = []
        for nodeId in self.nodes:
            n = self.nodes[nodeId]
            if n["k"] != "section" or n.get("unit") != unitId or nodeId == "s:" + sectionId:
                continue
            if n.get("state") == "done":
                done.append(n["l"] + " [" + ", ".join(n.get("assets", [])[:3]) + "]")
            else:
                left.append(n["l"])
        lines = []
        if done:
            lines.append("Done in this unit: " + "; ".join(done[-3:]))
        if left:
            lines.append("Still to come: " + "; ".join(left[:3]))
        rel = self.related(sectionId)
        if rel:
            lines.append("Same ideas appear in: " + "; ".join(rel))
        return "\n".join(lines)[:600]
