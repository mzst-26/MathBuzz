#shared pieces for the graphviz templates, colours and small graph builders
fills = ["#dbeafe", "#dcfce7", "#fef3c7", "#fce7f3", "#ede9fe", "#ffedd5"]
strokes = ["#1d4ed8", "#15803d", "#b45309", "#be185d", "#6d28d9", "#c2410c"]
ink = "#334155"


#an empty graph with readable defaults
def newGraph(directed=True, engine="dot", rankdir="TB", title=""):
    graph = {
        "directed": directed,
        "engine": engine,
        "graph": {"rankdir": rankdir, "fontname": "Helvetica", "bgcolor": "white", "pad": "0.25",
                  "nodesep": "0.4", "ranksep": "0.5"},
        "node": {"fontname": "Helvetica", "fontsize": "12", "shape": "box", "style": "rounded,filled",
                 "fillcolor": fills[0], "color": strokes[0], "fontcolor": ink},
        "edge": {"fontname": "Helvetica", "fontsize": "10", "color": "#64748b", "fontcolor": ink},
        "nodes": [],
        "edges": [],
        "clusters": [],
    }
    if engine != "dot":
        graph["graph"]["overlap"] = "false"
        graph["graph"]["splines"] = "true"
        graph["graph"]["sep"] = "+8"
    if title:
        graph["graph"]["label"] = title
        graph["graph"]["labelloc"] = "t"
        graph["graph"]["fontsize"] = "16"
    return graph


#the fill and stroke colour of a group number
def groupColours(group):
    i = int(group) % len(fills)
    return fills[i], strokes[i]


#add one node, attrs are merged over the label
def addNode(graph, nodeId, label, attrs=None):
    merged = {"label": label}
    if attrs:
        for key in attrs:
            merged[key] = attrs[key]
    graph["nodes"].append({"id": str(nodeId), "attrs": merged})


#add one edge
def addEdge(graph, a, b, label="", attrs=None):
    merged = {}
    if label:
        merged["label"] = label
    if attrs:
        for key in attrs:
            merged[key] = attrs[key]
    graph["edges"].append({"from": str(a), "to": str(b), "attrs": merged})


#the ids of a list of items
def idsOf(items, key="id"):
    ids = []
    for item in items:
        ids.append(item[key])
    return ids


#problems for duplicate ids and for references to unknown ids
def refProblems(items, refs, where):
    problems = []
    ids = []
    for item in items:
        if item["id"] in ids:
            problems.append(f"{where} has the id {item['id']} twice")
        ids.append(item["id"])
    for ref in refs:
        if ref not in ids:
            problems.append(f"{ref} is used but not defined in {where}")
    return problems
